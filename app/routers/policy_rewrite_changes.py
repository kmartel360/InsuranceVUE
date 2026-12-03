"""FastAPI router for Policy Rewrite Sequential Changes."""

from __future__ import annotations

from datetime import UTC, datetime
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
    PolicyRewriteChangeCommandRequest,
    PolicyRewriteChangeFinalizeRequest,
    PolicyRewriteChangeIssueRequest,
    PolicyRewriteChangeReverseRequest,
    PolicyRewriteChangeStartRequest,
    PolicyRewriteChangeUpdateRequest,
    RewriteFinalizeChangeEnvelope,
)
from app.services.auth.permissions import user_can_manage_owned, user_has_permission
from app.services.policy import rewrite_cancellation_service as cancellation_service
from app.services.policy import rewrite_change_service as service
from app.services.policy.rewrite_auto_quote_service import (
    PolicyRewriteQuoteError,
    financial_summary,
)
from app.services.policy.rewrite_documents import auto_generation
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
    prefix="/api/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}/changes",
    tags=["policy-rewrite-changes"],
)


def _serialize_change(
    session: Session,
    change: Any,
    quote: Any,
    *,
    active_cancellation: Any | None = None,
    invalidated_ids: set[int] | None = None,
    reviewed_change_ids: set[int] | None = None,
    transactions_by_change: dict[int, list[Any]] | None = None,
) -> dict[str, Any]:
    if invalidated_ids is None:
        cancellations = list(
            session.execute(
                sa.select(models.PolicyRewriteCancellation).where(
                    models.PolicyRewriteCancellation.quote_id == quote.id
                )
            )
            .scalars()
            .all()
        )
        invalidated_ids = {
            cid for row in cancellations for cid in (row.invalidated_draft_ids or [])
        }
        active_cancellation = cancellation_service.active_cancellation(quote)

    if reviewed_change_ids is None:
        review = session.execute(
            sa.select(models.PolicyRewriteRevision).where(
                models.PolicyRewriteRevision.quote_id == quote.id,
                models.PolicyRewriteRevision.change_id == change.id,
                models.PolicyRewriteRevision.quote_version == quote.version,
                models.PolicyRewriteRevision.revision_type == "change_review",
            )
        ).scalar_one_or_none()
        is_reviewed = review is not None
    else:
        is_reviewed = change.id in reviewed_change_ids

    if transactions_by_change is None:
        tx_rows = list(
            session.execute(
                sa.select(models.PolicyRewriteTransaction)
                .where(
                    models.PolicyRewriteTransaction.quote_id == quote.id,
                    models.PolicyRewriteTransaction.change_id == change.id,
                )
                .order_by(models.PolicyRewriteTransaction.id)
            )
            .scalars()
            .all()
        )
    else:
        tx_rows = transactions_by_change.get(change.id, [])

    return {
        "id": change.id,
        "status": change.status,
        "source_change_id": change.source_change_id,
        "effective_at": service.local_time(change.effective_at),
        "premium": float(change.premium) if change.premium is not None else None,
        "notes": change.notes,
        "contract_snapshot": change.contract_snapshot,
        "created_at": change.created_at.isoformat(),
        "issued_at": change.issued_at.isoformat() if change.issued_at else None,
        "bound_at": service.local_time(change.bound_at),
        "reversed_at": change.reversed_at.isoformat() if change.reversed_at else None,
        "reviewed": is_reviewed,
        "invalidated_by_cancellation": change.id in invalidated_ids,
        "superseded_by_cancellation_id": (
            active_cancellation.id
            if active_cancellation and change.id in (active_cancellation.affected_change_ids or [])
            else None
        ),
        "transactions": [
            {**(serialize_transaction(row) or {}), "reversal_of_id": row.reversal_of_id}
            for row in tx_rows
        ],
    }


def _execute_change_command(
    session: Session,
    *,
    actor: models.User,
    customer_code: str,
    quote_id: int,
    operation: str,
    data: dict[str, Any],
    change_id: int | None = None,
) -> Any:
    account = get_scoped_account(session, user=actor, customer_code=customer_code)
    if account is None:
        return _error_response("Account not found.", 404)
    if operation in ("start", "update", "review", "issue") and not account.active:
        return _error_response("Cannot modify policy changes on a deactivated account.", 409)
    if (
        operation in ("issue", "reverse")
        and data.get("financials") is not None
        and not user_can_manage_owned(actor, "policies.confirm_financials", account)
    ):
        return _error_response(
            "You do not have permission to confirm change financials. Leave financials pending instead.",
            403,
        )
    quote = get_locked_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id, account=account
    )
    if quote is None:
        session.rollback()
        return _error_response("Policy not found.", 404)

    try:
        check_version(quote, data["version"])
        change = (
            session.execute(
                sa.select(models.PolicyRewriteChange).where(
                    models.PolicyRewriteChange.id == change_id,
                    models.PolicyRewriteChange.quote_id == quote.id,
                )
            ).scalar_one_or_none()
            if change_id is not None
            else None
        )
        if change_id is not None and change is None:
            session.rollback()
            return _error_response("Policy change not found.", 404)

        transaction = None
        if operation == "start":
            change = service.start_change(quote, data["effective_at"], actor)
        elif operation == "update":
            service.update_change(quote, change, data, account, actor)
        elif operation == "review":
            service.review_change(quote, change, account, actor)
        elif operation == "issue":
            transaction = service.issue_change(quote, change, data, actor)
        elif operation == "withdraw":
            service.withdraw_change(quote, change)
        else:
            transaction = service.reverse_change(quote, change, data, actor)

        assert change is not None
        session.flush()
        create_audit_log(
            db,
            operation="update",
            entity_type="policy_rewrite_change",
            entity_id=change.id,
            changes={
                "action": operation,
                "quote_id": quote.id,
                "previous_version": data["version"],
                "version": quote.version,
                "effective_at": service.local_time(change.effective_at),
                "source_change_id": change.source_change_id,
                "status": change.status,
                "transaction": serialize_transaction(transaction),
            },
            note=f"Policy-rewrite change {operation}.",
        )
        session.commit()
        logger.info(
            "rewrite.change.command",
            operation=operation,
            quote_id=quote.id,
            change_id=change.id,
            actor_id=actor.id,
        )
        result_payload: dict[str, Any] = {
            "version": quote.version,
            "change": _serialize_change(session, change, quote),
        }
        # The change is committed, so letters are generated afterwards and can never undo it.
        if (
            operation == "issue"
            and data.get("generate_change_letter", True)
            and user_has_permission(actor, "documents.generate")
        ):
            result_payload["documents"] = auto_generation.generate_change_letters(quote, change)
        return JSONResponse(
            status_code=201 if operation == "start" else 200,
            content={"success": True, "data": result_payload},
        )
    except VersionMismatchError:
        session.rollback()
        raise
    except StaleDataError:
        session.rollback()
        raise
    except PolicyRewriteQuoteError as err:
        session.rollback()
        return _error_response(str(err), err.status_code)
    except IntegrityError:
        session.rollback()
        logger.exception("rewrite.change.conflict", operation=operation, quote_id=quote_id)
        return _error_response(
            "The policy change could not be saved because of a data conflict.", 409
        )
    except Exception:
        session.rollback()
        logger.exception("rewrite.change.failed", operation=operation, quote_id=quote_id)
        return _error_response("The policy change failed. No business changes were saved.", 500)


@router.get("", response_model=RewriteEnvelope)
def list_changes_route(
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
    if quote.status != "issued":
        return _error_response("Issue this policy before starting policy changes.", 409)

    changes = list(
        session.execute(
            sa.select(models.PolicyRewriteChange)
            .where(models.PolicyRewriteChange.quote_id == quote.id)
            .order_by(
                models.PolicyRewriteChange.effective_at.desc(),
                models.PolicyRewriteChange.id.desc(),
            )
        )
        .scalars()
        .all()
    )
    try:
        tip = service.active_tip(quote)
        now = datetime.now(UTC)
        applicable = (
            session.execute(
                service.active_changes(quote).where(
                    models.PolicyRewriteChange.effective_at <= now
                )
            )
            .scalars()
            .first()
        )
        snapshot_cache: dict[int | None, dict[str, Any]] = {}

        def _get_snapshot(target_change: Any | None) -> dict[str, Any]:
            key = target_change.id if target_change else None
            if key not in snapshot_cache:
                snapshot_cache[key] = service.issued_snapshot(quote, target_change)
            return snapshot_cache[key]

        latest = _get_snapshot(tip)
        current = _get_snapshot(applicable)
        opening = _get_snapshot(None)
    except PolicyRewriteQuoteError as err:
        return _error_response(str(err), err.status_code)

    all_policy_tx = list(
        session.execute(
            sa.select(models.PolicyRewriteTransaction)
            .where(models.PolicyRewriteTransaction.quote_id == quote.id)
            .order_by(models.PolicyRewriteTransaction.id)
        )
        .scalars()
        .all()
    )
    cancellations = list(
        session.execute(
            sa.select(models.PolicyRewriteCancellation).where(
                models.PolicyRewriteCancellation.quote_id == quote.id
            )
        )
        .scalars()
        .all()
    )
    invalidated_ids = {cid for row in cancellations for cid in (row.invalidated_draft_ids or [])}
    active_cancellation = cancellation_service.active_cancellation(quote)
    reviewed_change_ids = set(
        session.execute(
            sa.select(models.PolicyRewriteRevision.change_id).where(
                models.PolicyRewriteRevision.quote_id == quote.id,
                models.PolicyRewriteRevision.quote_version == quote.version,
                models.PolicyRewriteRevision.revision_type == "change_review",
                models.PolicyRewriteRevision.change_id.is_not(None),
            )
        )
        .scalars()
        .all()
    )
    tx_by_change: dict[int, list[Any]] = {}
    for row in all_policy_tx:
        if row.change_id is not None:
            tx_by_change.setdefault(row.change_id, []).append(row)

    summary = financial_summary(
        all_policy_tx + cancellation_service.transactions(quote),
        opening_premium_unrecorded=quote.opening_premium_unrecorded,
    )
    return {
        "success": True,
        "data": {
            "quote_id": quote.id,
            "version": quote.version,
            "latest_change_id": tip.id if tip else None,
            "latest_contract": latest,
            "applicable_contract": current,
            "opening_contract": opening,
            "as_of": now.isoformat(),
            **cancellation_service.coverage_state(quote, now),
            **summary,
            "changes": [
                _serialize_change(
                    session,
                    row,
                    quote,
                    active_cancellation=active_cancellation,
                    invalidated_ids=invalidated_ids,
                    reviewed_change_ids=reviewed_change_ids,
                    transactions_by_change=tx_by_change,
                )
                for row in changes
            ],
        },
    }


@router.post("", response_model=RewriteEnvelope, status_code=status.HTTP_201_CREATED)
def start_change_route(
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
    payload: PolicyRewriteChangeStartRequest,
    actor: models.User = Depends(require_permission("policies.write")),
    session: Session = Depends(get_db),
) -> Any:
    return _execute_change_command(
        session,
        actor=actor,
        customer_code=customer_code,
        quote_id=quote_id,
        operation="start",
        data=payload.model_dump(),
    )


@router.put("/{change_id}", response_model=RewriteEnvelope)
def update_change_route(
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
    change_id: IntIdPath,
    payload: PolicyRewriteChangeUpdateRequest,
    actor: models.User = Depends(require_permission("policies.write")),
    session: Session = Depends(get_db),
) -> Any:
    return _execute_change_command(
        session,
        actor=actor,
        customer_code=customer_code,
        quote_id=quote_id,
        operation="update",
        data=payload.model_dump(),
        change_id=change_id,
    )


@router.post("/{change_id}/review", response_model=RewriteEnvelope)
def review_change_route(
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
    change_id: IntIdPath,
    payload: PolicyRewriteChangeCommandRequest,
    actor: models.User = Depends(require_permission("policies.write")),
    session: Session = Depends(get_db),
) -> Any:
    return _execute_change_command(
        session,
        actor=actor,
        customer_code=customer_code,
        quote_id=quote_id,
        operation="review",
        data=payload.model_dump(),
        change_id=change_id,
    )


@router.post("/{change_id}/withdraw", response_model=RewriteEnvelope)
def withdraw_change_route(
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
    change_id: IntIdPath,
    payload: PolicyRewriteChangeCommandRequest,
    actor: models.User = Depends(require_permission("policies.write")),
    session: Session = Depends(get_db),
) -> Any:
    return _execute_change_command(
        session,
        actor=actor,
        customer_code=customer_code,
        quote_id=quote_id,
        operation="withdraw",
        data=payload.model_dump(),
        change_id=change_id,
    )


@router.post("/{change_id}/issue", response_model=RewriteEnvelope)
def issue_change_route(
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
    change_id: IntIdPath,
    payload: PolicyRewriteChangeIssueRequest,
    actor: models.User = Depends(require_permission("policies.issue")),
    session: Session = Depends(get_db),
) -> Any:
    return _execute_change_command(
        session,
        actor=actor,
        customer_code=customer_code,
        quote_id=quote_id,
        operation="issue",
        data=payload.model_dump(),
        change_id=change_id,
    )


@router.post("/{change_id}/reverse", response_model=RewriteEnvelope)
def reverse_change_route(
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
    change_id: IntIdPath,
    payload: PolicyRewriteChangeReverseRequest,
    actor: models.User = Depends(require_permission("policies.issue")),
    session: Session = Depends(get_db),
) -> Any:
    return _execute_change_command(
        session,
        actor=actor,
        customer_code=customer_code,
        quote_id=quote_id,
        operation="reverse",
        data=payload.model_dump(),
        change_id=change_id,
    )


@router.post("/transactions/{transaction_id}/finalize", response_model=RewriteFinalizeChangeEnvelope)
def finalize_change_financials_route(
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
    transaction_id: IntIdPath,
    payload: PolicyRewriteChangeFinalizeRequest,
    actor: models.User = Depends(require_permission("policies.confirm_financials")),
    session: Session = Depends(get_db),
) -> Any:
    account = get_scoped_account(session, user=actor, customer_code=customer_code)
    if account is None:
        return _error_response("Account not found.", 404)
    quote = get_locked_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id, account=account
    )
    if quote is None:
        session.rollback()
        return _error_response("Policy not found.", 404)

    transaction = session.execute(
        sa.select(models.PolicyRewriteTransaction).where(
            models.PolicyRewriteTransaction.id == transaction_id,
            models.PolicyRewriteTransaction.quote_id == quote.id,
            models.PolicyRewriteTransaction.transaction_type.in_(["PCH", "PCH_REV"]),
        )
    ).scalar_one_or_none()
    if transaction is None:
        return _error_response("Change transaction not found.", 404)

    data = payload.model_dump()
    try:
        check_version(quote, data["version"])
        before = serialize_transaction(transaction)
        service.finalize_change_transaction(quote, transaction, data)
        create_audit_log(
            db,
            operation="update",
            entity_type="policy_rewrite_transaction",
            entity_id=transaction.id,
            changes={
                "quote_id": quote.id,
                "previous_version": data["version"],
                "version": quote.version,
                "before": before,
                "after": serialize_transaction(transaction),
                "agreement_snapshot": transaction.agreement_snapshot,
            },
            note="Policy-rewrite change financials finalized.",
        )
        session.commit()
        logger.info(
            "rewrite.change.financials_finalized",
            quote_id=quote.id,
            transaction_id=transaction.id,
            actor_id=actor.id,
        )
        return {
            "success": True,
            "data": {
                "version": quote.version,
                "transaction": serialize_transaction(transaction),
            },
        }
    except VersionMismatchError:
        session.rollback()
        raise
    except StaleDataError:
        session.rollback()
        raise
    except PolicyRewriteQuoteError as err:
        session.rollback()
        return _error_response(str(err), err.status_code)
    except IntegrityError:
        session.rollback()
        logger.exception("rewrite.change.finalize_conflict", quote_id=quote_id)
        return _error_response(
            "The financials could not be finalized because of a data conflict.", 409
        )
    except Exception:
        session.rollback()
        logger.exception("rewrite.change.finalize_failed", quote_id=quote_id)
        return _error_response("The policy change failed. No business changes were saved.", 500)
