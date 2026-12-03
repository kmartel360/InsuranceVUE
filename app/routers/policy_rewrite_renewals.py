"""FastAPI router for Policy Rewrite Renewals & Renewal Pipeline."""

from __future__ import annotations

from typing import Annotated, Any

import sqlalchemy as sa
import structlog
from fastapi import Depends, Path, Query, Request, status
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
    PolicyRewriteRenewalCreateRequest,
    PolicyRewriteRenewalIssueRequest,
    PolicyRewriteRenewalOptionsQuery,
    RewriteRenewalPipelineStatusEnvelope,
)
from app.schemas.policy_rewrite_renewal_pipeline import (
    RewriteRenewalPipelineQuerySchema,
    RewriteRenewalPipelineStatusSchema,
)
from app.services.auth.permissions import user_can_manage_owned
from app.services.auth.rbac import account_in_scope
from app.services.policy import rewrite_renewal_pipeline_service as pipeline
from app.services.policy import rewrite_renewal_service as service
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_quote_api_service import (
    error_response as _error_response,
    get_locked_account_quote,
    get_scoped_account,
    serialize_quote,
    serialize_transaction,
)
from app.utils.core.audit import create_audit_log
from app.utils.core.optimistic_locking import VersionMismatchError, check_version
from app.validation import DomainValidationError, validate_payload

logger = structlog.get_logger(__name__)

CustomerCodePath = Annotated[str, Path(min_length=1, max_length=32)]
IntIdPath = Annotated[int, Path(ge=1, le=2_147_483_647)]

router = create_router(prefix="/api", tags=["policy-rewrite-renewals"])


@router.get(
    "/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}/renewals/options",
    response_model=RewriteEnvelope,
)
def get_renewal_options_route(
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
    request: Request,
    insurer_issued_at: str | None = Query(default=None),
    actor: models.User = Depends(require_permission("policies.read")),
    session: Session = Depends(get_db),
) -> Any:
    _ = insurer_issued_at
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
        validate_payload(PolicyRewriteRenewalOptionsQuery, dict(request.query_params))
        service.require_predecessor(quote)
        agreements, selected_agreement_id = service.agreement_options(quote, account)
        available_from = service.issuance_available_from(quote.expiry_date)
        return {
            "success": True,
            "data": {
                "start_date": quote.expiry_date.isoformat(),
                "policy_number": quote.policy_number,
                "version": quote.version,
                "insurer_agreement_date": quote.expiry_date.isoformat(),
                "agreements": agreements,
                "selected_agreement_id": selected_agreement_id,
                "issuance_available_from": available_from.isoformat(),
                "can_issue": service.datetime.now(service.changes.TORONTO).date() >= available_from,
            },
        }
    except DomainValidationError as error:
        return _error_response("Renewal options validation failed.", 422, details=error.details)
    except PolicyRewriteQuoteError as error:
        return _error_response(str(error), error.status_code)


@router.get(
    "/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}/renewals",
    response_model=RewriteEnvelope,
)
def list_renewals_route(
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

    rows = list(
        session.execute(
            sa.select(models.PolicyRewriteQuote)
            .where(
                models.PolicyRewriteQuote.renewal_of_id == quote.id,
                models.PolicyRewriteQuote.client_customer_code == customer_code,
            )
            .order_by(models.PolicyRewriteQuote.id)
        )
        .scalars()
        .all()
    )
    source_snapshot = (
        service.source_contract(quote) if any(row.status == "quote" for row in rows) else None
    )
    # Batch-load LineOfBusiness and active cancellations to avoid N+1 per renewal row.
    lob_ids = {row.line_of_business_id for row in rows if row.line_of_business_id is not None}
    lines_by_id = (
        {
            line.id: line
            for line in session.execute(
                sa.select(models.LineOfBusiness).where(models.LineOfBusiness.id.in_(lob_ids))
            ).scalars().all()
        }
        if lob_ids
        else {}
    )
    row_ids = [row.id for row in rows]
    active_cancellations = (
        {
            c.quote_id: c
            for c in session.execute(
                sa.select(models.PolicyRewriteCancellation).where(
                    models.PolicyRewriteCancellation.quote_id.in_(row_ids),
                    models.PolicyRewriteCancellation.restored_at.is_(None),
                )
            ).scalars().all()
        }
        if row_ids
        else {}
    )
    from app.services.policy import rewrite_cancellation_service as cancellations

    return {
        "success": True,
        "data": {
            "version": quote.version,
            "renewals": [
                {
                    **serialize_quote(
                        session,
                        row,
                        line=lines_by_id.get(row.line_of_business_id),
                        coverage_state=cancellations.coverage_state(
                            row, cancellation=active_cancellations.get(row.id)
                        ),
                    ),
                    "source_stale": (
                        row.status == "quote" and row.renewal_source_snapshot != source_snapshot
                    ),
                }
                for row in rows
            ],
        },
    }


def _create_renewal_impl(
    session: Session,
    *,
    actor: models.User,
    customer_code: str,
    quote_id: int,
    data: dict[str, Any],
    direct_issue: bool,
) -> Any:
    account = get_scoped_account(session, user=actor, customer_code=customer_code)
    if account is None:
        return _error_response("Account not found.", 404)
    if (
        direct_issue
        and data.get("financials") is not None
        and not user_can_manage_owned(actor, "policies.confirm_financials", account)
    ):
        return _error_response(
            "You do not have permission to confirm renewal financials. Leave financials pending instead.",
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
        if direct_issue:
            renewal, transaction = service.renew_and_issue(quote, account, data, actor)
        else:
            renewal = service.create(quote, account, data, actor)
            transaction = None
        create_audit_log(
            db,
            operation="create",
            entity_type="policy_rewrite_renewal",
            entity_id=renewal.id,
            changes={
                "renewal_of_id": quote.id,
                "previous_version": data["version"],
                "version": quote.version,
                "insurer_issued_at": (
                    renewal.insurer_issued_at.isoformat() if renewal.insurer_issued_at else None
                ),
                "start_date": renewal.start_date.isoformat(),
                "commission_basis": renewal.commission_basis,
                "status": renewal.status,
                "transaction": serialize_transaction(transaction),
            },
            note=(
                "Policy renewed and issued atomically; predecessor coverage unchanged."
                if direct_issue
                else "Insurer-issued renewal draft recorded; predecessor coverage unchanged."
            ),
        )
        payload = {
            "version": quote.version,
            "renewal": serialize_quote(session, renewal, transaction),
        }
        renewal_id = renewal.id
        renewal_policy_number = renewal.policy_number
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
        logger.exception("rewrite.renewal.conflict", quote_id=quote_id)
        return _error_response("The renewal conflicts with saved policy history.", 409)
    except Exception:
        session.rollback()
        logger.exception("rewrite.renewal.failed", quote_id=quote_id)
        return _error_response("Renewal preparation failed. No business changes were saved.", 500)

    # Renewal is already committed; create storage folder best-effort outside DB transaction.
    try:
        from app.utils.documents.document_service import DocumentService

        DocumentService.ensure_policy_directory(
            customer_code,
            account.name,
            policy_number=renewal_policy_number,
            quote_id=renewal_id,
        )
    except Exception:
        logger.warning(
            "rewrite.renewal.policy_directory_failed",
            quote_id=quote_id,
            renewal_id=renewal_id,
            exc_info=True,
        )

    logger.info(
        "rewrite.renewal.created",
        quote_id=quote_id,
        renewal_id=renewal_id,
        direct_issue=direct_issue,
        actor_id=actor.id,
    )
    return JSONResponse(status_code=201, content={"success": True, "data": payload})


@router.post(
    "/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}/renewals",
    response_model=RewriteEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def create_renewal_route(
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
    payload: PolicyRewriteRenewalCreateRequest,
    actor: models.User = Depends(require_permission("policies.write")),
    session: Session = Depends(get_db),
) -> Any:
    return _create_renewal_impl(
        session,
        actor=actor,
        customer_code=customer_code,
        quote_id=quote_id,
        data=payload.model_dump(),
        direct_issue=False,
    )


@router.post(
    "/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}/renewals/issue",
    response_model=RewriteEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def issue_renewal_route(
    customer_code: CustomerCodePath,
    quote_id: IntIdPath,
    payload: PolicyRewriteRenewalIssueRequest,
    actor: models.User = Depends(require_permission("policies.issue")),
    session: Session = Depends(get_db),
) -> Any:
    return _create_renewal_impl(
        session,
        actor=actor,
        customer_code=customer_code,
        quote_id=quote_id,
        data=payload.model_dump(),
        direct_issue=True,
    )


@router.get("/policy-rewrite/renewals", response_model=RewriteEnvelope)
def list_pipeline_renewals_route(
    request: Request,
    month: str | None = Query(default=None),
    window: str | None = Query(default=None),
    actor: models.User = Depends(require_permission("policies.read")),
    _session: Session = Depends(get_db),
) -> Any:
    _ = (month, window)
    try:
        data = validate_payload(RewriteRenewalPipelineQuerySchema, dict(request.query_params))
    except DomainValidationError as error:
        return _error_response(
            "Renewal pipeline query validation failed.", 422, details=error.details
        )
    result = pipeline.list_expiring_terms(
        actor.id,
        month=data.month,
        window=data.window,
        user=actor,
    )
    return {"success": True, "data": result}


@router.patch(
    "/policy-rewrite/renewals/{quote_id}/status",
    response_model=RewriteRenewalPipelineStatusEnvelope,
)
def update_pipeline_status_route(
    quote_id: IntIdPath,
    payload: RewriteRenewalPipelineStatusSchema,
    actor: models.User = Depends(require_permission("policies.write")),
    session: Session = Depends(get_db),
) -> Any:
    row = session.execute(
        sa.select(models.PolicyRewriteQuote, models.Account)
        .join(
            models.Account,
            models.PolicyRewriteQuote.client_customer_code == models.Account.customer_code,
        )
        .where(
            models.PolicyRewriteQuote.id == quote_id,
            models.PolicyRewriteQuote.status == "issued",
        )
        .with_for_update(of=models.PolicyRewriteQuote)
        .execution_options(populate_existing=True)
    ).one_or_none()
    if row is None:
        session.rollback()
        return _error_response("Rewrite policy not found.", 404)
    quote, account = row
    if not account_in_scope(actor, account):
        session.rollback()
        return _error_response("Rewrite policy not found.", 404)

    try:
        check_version(quote, payload.version)
        previous_status = quote.renewal_status
        changed = pipeline.set_pipeline_status(quote, payload.renewal_status)
        if changed:
            create_audit_log(
                db,
                operation="update",
                entity_type="policy_rewrite_renewal_status",
                entity_id=quote.id,
                changes={
                    "previous_renewal_status": previous_status,
                    "renewal_status": quote.renewal_status,
                    "version": quote.version,
                },
                note="Updated rewrite renewal pipeline status; coverage and transactions unchanged.",
            )
        session.commit()
        logger.info(
            "rewrite.renewal_pipeline.status_updated",
            quote_id=quote.id,
            renewal_status=quote.renewal_status,
            changed=changed,
            actor_id=actor.id,
        )
        return {
            "success": True,
            "data": {
                "id": quote.id,
                "version": quote.version,
                "renewal_status": quote.renewal_status,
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
        session.rollback()
        raise
    except Exception:
        session.rollback()
        logger.exception("rewrite.renewal_pipeline.status_failed", quote_id=quote_id)
        return _error_response("Renewal pipeline status could not be saved.", 500)
