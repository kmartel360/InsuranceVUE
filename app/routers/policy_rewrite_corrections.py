"""FastAPI router for Policy Rewrite Administrative Corrections."""

from __future__ import annotations

from typing import Annotated, Any

import sqlalchemy as sa
import structlog
from fastapi import Depends, Path
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

import models
from app.fastapi_deps import get_db, require_permission
from app.routers.base import create_router
from app.schemas.policy_rewrite import RewriteEnvelope
from app.schemas.policy_rewrite_lifecycle import (
    PolicyRewritePolicyNumberEditRequest,
    PolicyRewriteTransactionEditRequest,
)
from app.services.auth.permissions import user_has_permission
from app.services.policy import rewrite_correction_service as service
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_quote_api_service import (
    error_response as _error_response,
    get_locked_account_quote,
    get_scoped_account,
)
from app.utils.core.optimistic_locking import VersionMismatchError, check_version

logger = structlog.get_logger(__name__)

CustomerCodePath = Annotated[str, Path(min_length=1, max_length=32)]
IntIdPath = Annotated[int, Path(ge=1, le=2_147_483_647)]

router = create_router(
    prefix="/api/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}",
    tags=["policy-rewrite-corrections"],
)


@router.get("/corrections", response_model=RewriteEnvelope)
def get_correction_context_route(
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
    actor: models.User = Depends(require_permission("policies.read")),
    session: Session = Depends(get_db),
) -> Any:
    if not (
        user_has_permission(actor, "policies.edit_policy_number")
        or user_has_permission(actor, "policies.edit_transactions")
    ):
        return _error_response("You do not have permission to view policy corrections.", 403)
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
        service.require_issued(quote)
        rows = service.financial_rows(quote)
        transactions = []
        for row in rows:
            source = service.source_key(row)
            state = service.transaction_state(row)
            assert isinstance(state, dict)
            transactions.append(
                {
                    **state,
                    "source": {"ledger": source[0], "id": source[1]} if source else None,
                }
            )
        return {
            "success": True,
            "data": {
                "version": quote.version,
                "policy_number": quote.policy_number,
                "transactions": transactions,
                "draft_renewals": [
                    {
                        "id": row.id,
                        "version": row.version,
                        "policy_number": row.policy_number,
                        "start_date": row.start_date.isoformat(),
                    }
                    for row in service.draft_renewals(quote)
                ],
                "insurer_agreements": service.insurer_agreements(quote),
            },
        }
    except PolicyRewriteQuoteError as error:
        return _error_response(str(error), error.status_code)


@router.patch("/transactions/{ledger}/{transaction_id}", response_model=RewriteEnvelope)
def edit_transaction_route(
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
    ledger: str,
    transaction_id: IntIdPath,
    payload: PolicyRewriteTransactionEditRequest,
    actor: models.User = Depends(require_permission("policies.edit_transactions")),
    session: Session = Depends(get_db),
) -> Any:
    if ledger not in service.LEDGERS:
        return _error_response("Transaction ledger not found.", 404)
    account = get_scoped_account(session, user=actor, customer_code=customer_code)
    if account is None:
        return _error_response("Account not found.", 404)
    quote = get_locked_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id, account=account
    )
    if quote is None:
        session.rollback()
        return _error_response("Policy not found.", 404)

    data = payload.model_dump()
    try:
        check_version(quote, data["version"])
        rows = service.edit_transaction(quote, ledger, transaction_id, data)
        session.commit()
        logger.info(
            "rewrite.correction.transaction_edited",
            quote_id=quote.id,
            ledger=ledger,
            transaction_id=transaction_id,
            actor_id=actor.id,
        )
        return {
            "success": True,
            "data": {
                "version": quote.version,
                "transactions": [service.transaction_state(row) for row in rows],
            },
        }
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
        logger.exception("rewrite.correction.conflict", quote_id=quote_id)
        return _error_response(
            "The correction conflicts with stored data. Reload before retrying.", 409
        )
    except Exception:
        session.rollback()
        logger.exception("rewrite.correction.failed", quote_id=quote_id)
        return _error_response("The correction failed. No changes were saved.", 500)


@router.patch("/policy-number", response_model=RewriteEnvelope)
def edit_policy_number_route(
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
    payload: PolicyRewritePolicyNumberEditRequest,
    actor: models.User = Depends(require_permission("policies.edit_policy_number")),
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

    data = payload.model_dump()
    try:
        check_version(quote, data["version"])
        rows, previous_numbers = service.edit_policy_number_with_previous(quote, data)
        session.commit()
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
        logger.exception("rewrite.correction.policy_number_conflict", quote_id=quote_id)
        return _error_response(
            "The correction conflicts with stored data. Reload before retrying.", 409
        )
    except Exception:
        session.rollback()
        logger.exception("rewrite.correction.policy_number_failed", quote_id=quote_id)
        return _error_response("The correction failed. No changes were saved.", 500)

    # Policy number change is already committed; rename storage folders in a separate
    # best-effort step so filesystem errors never masquerade as a rolled-back DB 500.
    try:
        from app.utils.documents.document_service import DocumentService

        for row in rows:
            DocumentService.rename_policy_folder(
                customer_code,
                account.name or customer_code,
                previous_numbers.get(row.id),
                row.policy_number,
                quote_id=row.id,
                session=session,
            )
        session.commit()
    except Exception:
        session.rollback()
        logger.warning(
            "rewrite.correction.policy_folder_rename_failed",
            quote_id=quote.id,
            actor_id=actor.id,
            exc_info=True,
        )

    logger.info(
        "rewrite.correction.policy_number_edited",
        quote_id=quote.id,
        actor_id=actor.id,
    )
    return {
        "success": True,
        "data": {
            "version": quote.version,
            "policy_number": quote.policy_number,
            "updated_terms": [{"id": row.id, "version": row.version} for row in rows],
        },
    }
