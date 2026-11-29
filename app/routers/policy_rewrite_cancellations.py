"""FastAPI router for Policy Rewrite Cancellations, Restorations & Adjustments (Track B, Slice B3).

Replaces ``app/api/policy_rewrite_cancellations.py`` with native FastAPI routes,
Pydantic v2 validation, IAM permissions, optimistic locking, structlog, and AuditLog.
"""

from __future__ import annotations

from typing import Any

import sqlalchemy as sa
import structlog
from fastapi import Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

import models
from app.extensions import db
from app.fastapi_deps import get_current_user, get_db, require_permission
from app.routers.base import create_router
from app.schemas.policy_rewrite import RewriteEnvelope
from app.schemas.policy_rewrite_lifecycle import (
    PolicyRewriteAdjustmentRequest,
    PolicyRewriteCancellationCreateRequest,
    PolicyRewriteCancellationPreviewRequest,
    PolicyRewriteChangeCommandRequest,
    PolicyRewriteChangeFinalizeRequest,
    PolicyRewriteRenewalCancellationRequest,
    PolicyRewriteRestorationRequest,
)
from app.services.auth.permissions import user_can_manage_owned
from app.services.policy import rewrite_cancellation_service as service
from app.services.policy.rewrite_documents.certificate_service import (
    list_active_certificates_for_quote,
    mark_quote_certificates_cancelled,
    restore_quote_certificates,
)
from app.services.policy.rewrite_auto_quote_service import (
    PolicyRewriteQuoteError,
    financial_summary,
)
from app.services.policy.rewrite_quote_api_service import (
    get_locked_account_quote,
    get_scoped_account,
    serialize_transaction,
)
from app.utils.core.audit import create_audit_log
from app.utils.core.optimistic_locking import VersionMismatchError, check_version

logger = structlog.get_logger(__name__)

router = create_router(
    prefix="/api/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}",
    tags=["policy-rewrite-cancellations"],
)


def _error_response(
    message: str,
    status_code: int,
    *,
    label: str = "Policy rewrite request failed",
    details: dict[str, Any] | None = None,
) -> JSONResponse:
    content: dict[str, Any] = {"success": False, "error": label, "message": message}
    if details is not None:
        content["details"] = details
    return JSONResponse(status_code=status_code, content=content)


def _serialize_lifecycle_transaction(row: Any) -> dict[str, Any]:
    return {
        **(serialize_transaction(row) or {}),
        "ledger": "lifecycle",
        "cancellation_id": row.cancellation_id,
        "original_change_transaction_id": row.original_change_transaction_id,
        "renewal_transaction_id": row.renewal_transaction_id,
        "inverse_of_id": row.inverse_of_id,
        "adjustment_of_id": row.adjustment_of_id,
        "reason": row.reason,
    }


def _serialize_cancellation(cancellation: Any) -> dict[str, Any]:
    return {
        "id": cancellation.id,
        "effective_at": service.changes.local_time(cancellation.effective_at),
        "cancellation_type": cancellation.cancellation_type,
        "bound_at": service.changes.local_time(cancellation.bound_at),
        "created_at": cancellation.created_at.isoformat(),
        "created_by_user_id": cancellation.created_by_user_id,
        "reason": cancellation.reason,
        "contract_snapshot": cancellation.contract_snapshot,
        "affected_change_ids": cancellation.affected_change_ids,
        "invalidated_draft_ids": cancellation.invalidated_draft_ids,
        "restored_at": cancellation.restored_at.isoformat() if cancellation.restored_at else None,
        "restoration_type": cancellation.restoration_type,
        "restored_by_user_id": cancellation.restored_by_user_id,
    }


def _cancellation_history_payload(session: Session, quote: Any) -> dict[str, Any]:
    rows = list(
        session.execute(
            sa.select(models.PolicyRewriteCancellation)
            .where(models.PolicyRewriteCancellation.quote_id == quote.id)
            .order_by(models.PolicyRewriteCancellation.id)
        )
        .scalars()
        .all()
    )
    ledger = service.transactions(quote)
    policy_txs = list(
        session.execute(
            sa.select(models.PolicyRewriteTransaction).where(
                models.PolicyRewriteTransaction.quote_id == quote.id
            )
        )
        .scalars()
        .all()
    )
    return {
        "quote_id": quote.id,
        "version": quote.version,
        "active_certificates": list_active_certificates_for_quote(session, quote.id),
        **service.coverage_state(quote),
        **financial_summary(
            policy_txs + ledger,
            opening_premium_unrecorded=quote.opening_premium_unrecorded,
        ),
        "cancellations": [_serialize_cancellation(row) for row in rows],
        "transactions": [_serialize_lifecycle_transaction(row) for row in ledger],
    }


def _run_preview(
    session: Session,
    *,
    actor: models.User,
    customer_code: str,
    quote_id: int,
    data: dict[str, Any],
    renewal: bool,
) -> Any:
    account = get_scoped_account(session, user=actor, customer_code=customer_code)
    if account is None:
        return _error_response("Account not found.", 404)
    quote = session.execute(
        sa.select(models.PolicyRewriteQuote).where(
            models.PolicyRewriteQuote.id == quote_id,
            models.PolicyRewriteQuote.client_customer_code == customer_code,
        )
    ).scalar_one_or_none()
    if quote is None:
        return _error_response("Policy not found.", 404)
    try:
        check_version(quote, data["version"])
        if renewal:
            effective, affected, snapshot, opening = service.renewal_preview(quote, actor)
        else:
            effective, affected, snapshot = service.preview(quote, data, actor)
            opening = None
        impacts = [
            {
                "change_id": row.id,
                "transaction": serialize_transaction(
                    session.execute(
                        sa.select(models.PolicyRewriteTransaction).where(
                            models.PolicyRewriteTransaction.quote_id == quote.id,
                            models.PolicyRewriteTransaction.change_id == row.id,
                            models.PolicyRewriteTransaction.transaction_type == "PCH",
                        )
                    ).scalar_one()
                ),
            }
            for row in affected
        ]
        response_data: dict[str, Any] = {
            "version": quote.version,
            "effective_at": service.changes.local_time(effective),
            "affected_change_ids": [row.id for row in affected],
            "contract_snapshot": snapshot,
            "financial_impacts": impacts,
        }
        if renewal and opening is not None:
            response_data["opening_transaction"] = serialize_transaction(opening)
            response_data["premium"] = float(-opening.premium)
        response_data["active_certificates"] = list_active_certificates_for_quote(session, quote.id)
        return {"success": True, "data": response_data}
    except VersionMismatchError:
        session.rollback()
        raise
    except PolicyRewriteQuoteError as error:
        session.rollback()
        return _error_response(str(error), error.status_code)


def _run_mutation(
    session: Session,
    *,
    actor: models.User,
    customer_code: str,
    quote_id: int,
    operation: str,
    data: dict[str, Any],
    renewal: bool = False,
    cancellation_id: int | None = None,
    transaction_id: int | None = None,
) -> Any:
    account = get_scoped_account(session, user=actor, customer_code=customer_code)
    if account is None:
        return _error_response("Account not found.", 404)
    quote = get_locked_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if quote is None:
        return _error_response("Policy not found.", 404)

    if operation == "finalize" and not user_can_manage_owned(
        actor, "policies.confirm_financials", quote
    ):
        return _error_response("You do not have permission to confirm cancellation financials.", 403)
    if (
        operation in ("cancel", "restore")
        and data.get("financials") is not None
        and not user_can_manage_owned(actor, "policies.confirm_financials", quote)
    ):
        return _error_response(
            "You do not have permission to confirm cancellation financials. Leave financials pending instead.",
            403,
        )
    if operation == "adjust" and not user_can_manage_owned(
        actor, "policies.edit_transactions", quote
    ):
        return _error_response("You do not have permission to adjust cancellation transactions.", 403)

    try:
        check_version(quote, data["version"])
        before = _cancellation_history_payload(session, quote)
        if operation == "cancel":
            service.cancel(quote, data, actor, renewal=renewal)
            mark_quote_certificates_cancelled(session, quote.id)
        elif operation == "restore":
            cancellation = session.execute(
                sa.select(models.PolicyRewriteCancellation).where(
                    models.PolicyRewriteCancellation.id == cancellation_id,
                    models.PolicyRewriteCancellation.quote_id == quote.id,
                )
            ).scalar_one_or_none()
            if cancellation is None:
                raise PolicyRewriteQuoteError("Cancellation not found.", 404)
            service.restore(quote, cancellation, data, actor)
            restore_quote_certificates(session, quote.id)
        else:
            row = session.execute(
                sa.select(models.PolicyRewriteLifecycleTransaction).where(
                    models.PolicyRewriteLifecycleTransaction.id == transaction_id,
                    models.PolicyRewriteLifecycleTransaction.quote_id == quote.id,
                )
            ).scalar_one_or_none()
            if row is None:
                raise PolicyRewriteQuoteError("Lifecycle financial transaction not found.", 404)
            if operation == "finalize":
                service.finalize(quote, row, data)
            else:
                service.adjust(quote, row, data)

        after = _cancellation_history_payload(session, quote)
        create_audit_log(
            db,
            operation="update",
            entity_type="policy_rewrite_cancellation",
            entity_id=quote.id,
            changes={
                "action": operation,
                "previous_version": data["version"],
                "version": quote.version,
                "cancellation_type": "renewal" if renewal else "ordinary",
                "before": before,
                "after": after,
            },
            note=f"Policy-rewrite cancellation {operation}.",
        )
        session.commit()
        logger.info(
            "rewrite.cancellation.command",
            operation=operation,
            renewal=renewal,
            quote_id=quote.id,
            actor_id=actor.id,
        )
        return JSONResponse(
            status_code=201 if operation in ("cancel", "adjust") else 200,
            content={"success": True, "data": after},
        )
    except VersionMismatchError:
        session.rollback()
        raise
    except StaleDataError:
        session.rollback()
        raise
    except PolicyRewriteQuoteError as error:
        session.rollback()
        return _error_response(str(error), error.status_code)
    except IntegrityError:
        session.rollback()
        logger.exception("rewrite.cancellation.conflict", operation=operation, quote_id=quote_id)
        return _error_response("The command conflicts with saved lifecycle history.", 409)
    except Exception:
        session.rollback()
        logger.exception("rewrite.cancellation.failed", operation=operation, quote_id=quote_id)
        return _error_response(
            "The cancellation command failed. No business changes were saved.", 500
        )


@router.get("/cancellations", response_model=RewriteEnvelope)
def list_cancellations_route(
    customer_code: str,
    quote_id: int,
    actor: models.User = Depends(require_permission("policies.read")),
    session: Session = Depends(get_db),
) -> Any:
    account = get_scoped_account(session, user=actor, customer_code=customer_code)
    if account is None:
        return _error_response("Account not found.", 404)
    quote = session.execute(
        sa.select(models.PolicyRewriteQuote).where(
            models.PolicyRewriteQuote.id == quote_id,
            models.PolicyRewriteQuote.client_customer_code == customer_code,
        )
    ).scalar_one_or_none()
    if quote is None:
        return _error_response("Policy not found.", 404)
    return {"success": True, "data": _cancellation_history_payload(session, quote)}


@router.post("/cancellations/preview", response_model=RewriteEnvelope)
def preview_cancellation_route(
    customer_code: str,
    quote_id: int,
    payload: PolicyRewriteCancellationPreviewRequest,
    actor: models.User = Depends(require_permission("policies.cancel")),
    session: Session = Depends(get_db),
) -> Any:
    return _run_preview(
        session,
        actor=actor,
        customer_code=customer_code,
        quote_id=quote_id,
        data=payload.model_dump(),
        renewal=False,
    )


@router.post("/cancellations", response_model=RewriteEnvelope, status_code=status.HTTP_201_CREATED)
def create_cancellation_route(
    customer_code: str,
    quote_id: int,
    payload: PolicyRewriteCancellationCreateRequest,
    actor: models.User = Depends(require_permission("policies.cancel")),
    session: Session = Depends(get_db),
) -> Any:
    return _run_mutation(
        session,
        actor=actor,
        customer_code=customer_code,
        quote_id=quote_id,
        operation="cancel",
        data=payload.model_dump(),
        renewal=False,
    )


@router.post("/renewal-cancellation/preview", response_model=RewriteEnvelope)
def preview_renewal_cancellation_route(
    customer_code: str,
    quote_id: int,
    payload: PolicyRewriteChangeCommandRequest,
    actor: models.User = Depends(require_permission("policies.cancel")),
    session: Session = Depends(get_db),
) -> Any:
    return _run_preview(
        session,
        actor=actor,
        customer_code=customer_code,
        quote_id=quote_id,
        data=payload.model_dump(),
        renewal=True,
    )


@router.post(
    "/renewal-cancellation", response_model=RewriteEnvelope, status_code=status.HTTP_201_CREATED
)
def create_renewal_cancellation_route(
    customer_code: str,
    quote_id: int,
    payload: PolicyRewriteRenewalCancellationRequest,
    actor: models.User = Depends(require_permission("policies.cancel")),
    session: Session = Depends(get_db),
) -> Any:
    return _run_mutation(
        session,
        actor=actor,
        customer_code=customer_code,
        quote_id=quote_id,
        operation="cancel",
        data=payload.model_dump(),
        renewal=True,
    )


@router.post("/cancellations/{cancellation_id}/restore", response_model=RewriteEnvelope)
def restore_cancellation_route(
    customer_code: str,
    quote_id: int,
    cancellation_id: int,
    payload: PolicyRewriteRestorationRequest,
    actor: models.User = Depends(require_permission("policies.cancel")),
    session: Session = Depends(get_db),
) -> Any:
    return _run_mutation(
        session,
        actor=actor,
        customer_code=customer_code,
        quote_id=quote_id,
        operation="restore",
        data=payload.model_dump(),
        cancellation_id=cancellation_id,
    )


@router.post(
    "/cancellations/transactions/{transaction_id}/finalize",
    response_model=RewriteEnvelope,
)
def finalize_cancellation_transaction_route(
    customer_code: str,
    quote_id: int,
    transaction_id: int,
    payload: PolicyRewriteChangeFinalizeRequest,
    actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    return _run_mutation(
        session,
        actor=actor,
        customer_code=customer_code,
        quote_id=quote_id,
        operation="finalize",
        data=payload.model_dump(),
        transaction_id=transaction_id,
    )


@router.post(
    "/cancellations/transactions/{transaction_id}/adjust",
    response_model=RewriteEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def adjust_cancellation_transaction_route(
    customer_code: str,
    quote_id: int,
    transaction_id: int,
    payload: PolicyRewriteAdjustmentRequest,
    actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    return _run_mutation(
        session,
        actor=actor,
        customer_code=customer_code,
        quote_id=quote_id,
        operation="adjust",
        data=payload.model_dump(),
        transaction_id=transaction_id,
    )
