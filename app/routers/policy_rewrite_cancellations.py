"""FastAPI router for Policy Rewrite Cancellations, Restorations & Adjustments."""

from __future__ import annotations

from typing import Annotated, Any

import sqlalchemy as sa
import structlog
from fastapi import Depends, Path, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

import models
from app.extensions import db
from app.fastapi_deps import get_db, require_permission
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
    error_response as _error_response,
    get_locked_account_quote,
    get_scoped_account,
    serialize_transaction,
)
from app.utils.core.audit import create_audit_log
from app.utils.core.optimistic_locking import VersionMismatchError, check_version

logger = structlog.get_logger(__name__)

CustomerCodePath = Annotated[str, Path(min_length=1, max_length=32)]
IntIdPath = Annotated[int, Path(ge=1, le=2_147_483_647)]

router = create_router(
    prefix="/api/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}",
    tags=["policy-rewrite-cancellations"],
)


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
        affected_ids = [row.id for row in affected]
        pch_by_change: dict[int, Any] = {}
        if affected_ids:
            pch_rows = session.execute(
                sa.select(models.PolicyRewriteTransaction).where(
                    models.PolicyRewriteTransaction.quote_id == quote.id,
                    models.PolicyRewriteTransaction.change_id.in_(affected_ids),
                    models.PolicyRewriteTransaction.transaction_type == "PCH",
                )
            ).scalars().all()
            pch_by_change = {row.change_id: row for row in pch_rows}
        impacts = []
        for row in affected:
            pch_tx = pch_by_change.get(row.id)
            if pch_tx is None:
                raise PolicyRewriteQuoteError(
                    "A superseded change is missing its original financial transaction.", 409
                )
            impacts.append(
                {
                    "change_id": row.id,
                    "transaction": serialize_transaction(pch_tx),
                }
            )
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
    if operation == "restore" and not account.active:
        return _error_response("Cannot restore a cancellation on a deactivated account.", 409)
    if operation == "finalize" and not user_can_manage_owned(
        actor, "policies.confirm_financials", account
    ):
        return _error_response("You do not have permission to confirm cancellation financials.", 403)
    if (
        operation in ("cancel", "restore")
        and data.get("financials") is not None
        and not user_can_manage_owned(actor, "policies.confirm_financials", account)
    ):
        return _error_response(
            "You do not have permission to confirm cancellation financials. Leave financials pending instead.",
            403,
        )
    if operation == "adjust" and not user_can_manage_owned(
        actor, "policies.edit_transactions", account
    ):
        return _error_response("You do not have permission to adjust cancellation transactions.", 403)

    quote = get_locked_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id, account=account
    )
    if quote is None:
        session.rollback()
        return _error_response("Policy not found.", 404)

    try:
        check_version(quote, data["version"])
        before_state = service.coverage_state(quote)
        mutated_cancellation_id: int | None = cancellation_id
        mutated_transaction_id: int | None = transaction_id
        affected_certificates = 0
        if operation == "cancel":
            created_cancellation = service.cancel(quote, data, actor, renewal=renewal)
            mutated_cancellation_id = created_cancellation.id
            affected_certificates = mark_quote_certificates_cancelled(session, quote.id)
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
            affected_certificates = restore_quote_certificates(session, quote.id)
        else:
            row = session.execute(
                sa.select(models.PolicyRewriteLifecycleTransaction).where(
                    models.PolicyRewriteLifecycleTransaction.id == transaction_id,
                    models.PolicyRewriteLifecycleTransaction.quote_id == quote.id,
                )
            ).scalar_one_or_none()
            if row is None:
                raise PolicyRewriteQuoteError("Lifecycle financial transaction not found.", 404)
            mutated_cancellation_id = row.cancellation_id
            if operation == "finalize":
                service.finalize(quote, row, data)
            else:
                created_adj = service.adjust(quote, row, data)
                mutated_transaction_id = created_adj.id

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
                "cancellation_id": mutated_cancellation_id,
                "transaction_id": mutated_transaction_id,
                "affected_certificates": affected_certificates,
                "before_status": before_state.get("recorded_status"),
                "after_status": after.get("recorded_status"),
                "pending_transactions": after.get("pending_transactions"),
                "net_term_premium": after.get("net_term_premium"),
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
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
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
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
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
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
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
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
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
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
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
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
    cancellation_id: IntIdPath,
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
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
    transaction_id: IntIdPath,
    payload: PolicyRewriteChangeFinalizeRequest,
    actor: models.User = Depends(require_permission("policies.confirm_financials")),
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
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
    transaction_id: IntIdPath,
    payload: PolicyRewriteAdjustmentRequest,
    actor: models.User = Depends(require_permission("policies.edit_transactions")),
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
