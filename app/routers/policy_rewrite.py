"""FastAPI router for Policy Rewrite Quotes, Options, Intake, Auto & Home Catalogues.

Replaces the legacy Flask ``app/api/policy_rewrite.py`` and ``app/api/policy_rewrite_home.py``
routes (Track B Slice B2).
"""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, date, datetime
from typing import Annotated, Any

import sqlalchemy as sa
from fastapi import Body, Depends, File, Path, Query, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

import models
from app.extensions import db
from app.fastapi_deps import get_current_user, get_db, require_permission
from app.observability import get_logger
from app.routers.base import create_router
from app.schemas.policy_rewrite import (
    PolicyRewriteAssetCorrectionRequest,
    PolicyRewriteConvertContractTypeRequest,
    PolicyRewriteFinancialFinalizeRequest,
    PolicyRewriteQuoteCreateRequest,
    PolicyRewriteQuoteIssueRequest,
    PolicyRewriteQuoteUpdateRequest,
    PolicyRewriteQuoteVersionCommand,
    RewriteAutoCoverageCatalogueQuery,
    RewriteAutoDriverHistoryQuery,
    RewriteDriverHistoryEnvelope,
    RewriteEnvelope,
    RewriteFinalizeFinancialsEnvelope,
    RewriteHomeCoverageCatalogueQuery,
    RewriteProspectQuoteOptionsQuery,
    RewriteQuoteListQuery,
    RewriteQuoteOptionsEnvelope,
    RewriteReviewResultEnvelope,
)
from app.services import coverage_builder_rewrite_forms
from app.services.auth.permissions import user_can_manage_owned
from app.services.auth.rbac import account_in_scope, member_in_scope, user_is_admin
from app.services.policy import rewrite_lines
from app.services.policy.rewrite_auto_quote_service import (
    PolicyRewriteQuoteError,
    contract_snapshot,
    finalize_financials,
    issue_reviewed_quote,
    json_safe,
    opening_transaction_type,
    prepare_quote_data,
)
from app.services.policy.rewrite_quote_api_service import (
    assets_ready_for_review,
    build_quote_options,
    get_driver_history,
    get_locked_account_quote,
    get_scoped_account,
    list_account_quotes,
    parse_uploaded_quote_pdf,
    serialize_policy_form_for_account,
    serialize_quote,
    serialize_transaction,
)
from app.utils.core.audit import create_audit_log
from app.utils.core.optimistic_locking import VersionMismatchError, check_version, increment_version
from app.validation import DomainValidationError

logger = get_logger(__name__)

router = create_router(prefix="/api", tags=["Policy Rewrite"])

_AccountModel: Any = models.Account
_QuoteModel: Any = models.PolicyRewriteQuote
_RevisionModel: Any = models.PolicyRewriteRevision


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


def _dump_quote_payload(payload: PolicyRewriteQuoteCreateRequest) -> dict[str, Any]:
    data = payload.model_dump(exclude_unset=True)
    # Apply defaults expected by prepare_quote_data while omitting contract_type unless explicitly set
    data.setdefault("policy_number", None)
    data.setdefault("premium", None)
    data.setdefault("statement_month", None)
    data.setdefault("notes", None)
    if payload.policy_information is not None:
        data["policy_information"] = payload.policy_information.model_dump()
    elif "policy_information" in data and data["policy_information"] is None:
        data.pop("policy_information", None)
    if "contract_type" in data and data["contract_type"] is None:
        data.pop("contract_type", None)
    return data


# ---------------------------------------------------------------------------
# Prospect Quote Intake & Options
# ---------------------------------------------------------------------------


@router.post(
    "/policy-rewrite/prospects/import-quote",
    response_model=RewriteEnvelope,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("clients.write"))],
)
def import_policy_rewrite_prospect_quote_route(
    payload: dict[str, Any] = Body(...),
    actor: models.User = Depends(require_permission("policies.write")),
    session: Session = Depends(get_db),
) -> Any:
    from app.schemas.crm_internal import validate_rewrite_prospect_quote_intake
    from app.services import member_service
    from app.services.policy.rewrite_prospect_intake import import_prospect_quote

    folder_changes: dict = {}
    try:
        data = validate_rewrite_prospect_quote_intake(payload or {})
        account, quote = import_prospect_quote(
            data,
            actor,
            account_in_scope=account_in_scope,
            member_in_scope=member_in_scope,
            folder_changes=folder_changes,
        )
        session.commit()
    except DomainValidationError as exc:
        session.rollback()
        return _error_response(
            "Review the account, member and quote details.",
            422,
            details=exc.details,
        )
    except PolicyRewriteQuoteError as exc:
        session.rollback()
        return _error_response(str(exc), exc.status_code)
    except VersionMismatchError:
        session.rollback()
        raise
    except (IntegrityError, StaleDataError):
        session.rollback()
        logger.exception("rewrite.prospect_intake.conflict")
        return _error_response(
            "The import conflicted with stored data. Reload before retrying.", 409
        )
    except SQLAlchemyError:
        session.rollback()
        logger.exception("rewrite.prospect_intake.failed")
        return _error_response(
            "The import could not be saved. No records were created.", 500
        )

    from app.utils.documents.document_service import DocumentService

    try:
        member_service.sync_account_directories(session, folder_changes)
    except member_service.AccountDirectorySyncError as exc:
        return _error_response(str(exc), 500, label="Folder synchronization failed")
    DocumentService.ensure_account_directories(account.customer_code, account.name)
    DocumentService.ensure_policy_directory(
        account.customer_code,
        account.name,
        policy_number=quote.policy_number,
        quote_id=quote.id,
    )
    logger.info(
        "rewrite.prospect_intake.imported",
        customer_code=account.customer_code,
        quote_id=quote.id,
        actor_id=actor.id,
    )
    return {
        "success": True,
        "data": {
            "customer_code": account.customer_code,
            "account_name": account.name,
            "quote": serialize_quote(session, quote),
        },
    }


@router.get(
    "/policy-rewrite/prospects/quote-options",
    response_model=RewriteQuoteOptionsEnvelope,
)
def get_prospect_quote_options_route(
    query: Annotated[RewriteProspectQuoteOptionsQuery, Query()],
    user: models.User = Depends(require_permission("policies.read")),
    session: Session = Depends(get_db),
) -> Any:
    from app.services.account_service import assign_creation_ownership

    if query.existing_customer_code is not None:
        account = get_scoped_account(
            session, user=user, customer_code=query.existing_customer_code
        )
        if account is None:
            return _error_response("Account not found.", 404)
    else:
        account = _AccountModel()
        try:
            assign_creation_ownership(account, user)
        except DomainValidationError as exc:
            return _error_response(
                "Review the quote options and account ownership.",
                422,
                details=exc.details,
            )

    return {
        "success": True,
        "data": build_quote_options(
            session,
            account=account,
            coverage_type=query.coverage_type,
            start_date=query.start_date,
        ),
    }


# ---------------------------------------------------------------------------
# Auto & Home Catalogues, Quote PDF Parsers & Driver History
# ---------------------------------------------------------------------------


@router.get("/policy-rewrite/auto/coverage-catalogue", response_model=RewriteEnvelope)
def auto_coverage_catalogue_route(
    query: Annotated[RewriteAutoCoverageCatalogueQuery, Query()],
    _user: models.User = Depends(require_permission("policies.read")),
    _session: Session = Depends(get_db),
) -> Any:
    from app.services.policy.rewrite_auto.coverage_catalogue import get_coverage_catalogue

    return {
        "success": True,
        "data": get_coverage_catalogue(
            date.fromisoformat(query.effective_date),
            query.ownership,
            commercial=query.commercial,
        ),
    }


@router.post("/policy-rewrite/auto/parse-quote", response_model=RewriteEnvelope)
def parse_auto_quote_route(
    file: UploadFile | None = File(default=None),
    _actor: models.User = Depends(require_permission("policies.write")),
    _session: Session = Depends(get_db),
) -> Any:
    if file is None:
        return _error_response("No file uploaded.", 400)
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        return _error_response("File must be a PDF.", 400)

    from app.services.policy.rewrite_auto.quote_preview import parse_auto_quote_preview

    try:
        result = parse_uploaded_quote_pdf(
            file.file, prefix="rewrite-auto-quote-", parser=parse_auto_quote_preview
        )
    except ValueError as exc:
        return _error_response(str(exc), 400)
    return {"success": True, "data": result}


@router.get(
    "/policy-rewrite/auto/members/{member_id}/driver-history",
    response_model=RewriteDriverHistoryEnvelope,
)
def auto_driver_history_route(
    member_id: int = Path(..., ge=1),
    query: Annotated[RewriteAutoDriverHistoryQuery, Query()] = ...,
    user: models.User = Depends(require_permission("policies.read")),
    session: Session = Depends(get_db),
) -> Any:
    member = session.get(models.AccountMember, member_id)
    if member is None or not member_in_scope(user, member):
        return _error_response("Member not found.", 404)
    return get_driver_history(
        session, user=user, member_id=member_id, exclude_id=query.exclude_id
    )


@router.get("/policy-rewrite/home/coverage-catalogue", response_model=RewriteEnvelope)
def home_coverage_catalogue_route(
    query: Annotated[RewriteHomeCoverageCatalogueQuery, Query()],
    _user: models.User = Depends(require_permission("policies.read")),
    _session: Session = Depends(get_db),
) -> Any:
    from app.services.policy.rewrite_home.coverage_catalogue import get_home_coverage_catalogue

    try:
        data = get_home_coverage_catalogue(query.policy_type)
    except ValueError as exc:
        return _error_response(str(exc), 422, label="Validation failed")
    return {"success": True, "data": data}


@router.post("/policy-rewrite/home/parse-quote", response_model=RewriteEnvelope)
def parse_home_quote_route(
    file: UploadFile | None = File(default=None),
    _actor: models.User = Depends(require_permission("policies.write")),
    _session: Session = Depends(get_db),
) -> Any:
    if file is None:
        return _error_response("No file uploaded.", 400)
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        return _error_response("File must be a PDF.", 400)

    from app.services.policy.rewrite_home.quote_preview import parse_home_quote_preview

    try:
        preview = parse_uploaded_quote_pdf(
            file.file, prefix="rewrite-home-quote-", parser=parse_home_quote_preview
        )
    except ValueError as exc:
        return _error_response(str(exc), 400)
    return {"success": True, "data": preview}


# ---------------------------------------------------------------------------
# Account Quote Options & Coverage Forms
# ---------------------------------------------------------------------------


@router.get(
    "/accounts/{customer_code}/policy-rewrite/quote-options",
    response_model=RewriteQuoteOptionsEnvelope,
)
def get_account_quote_options_route(
    customer_code: str,
    coverage_type: str = Query(default=""),
    start_date: str = Query(default=""),
    user: models.User = Depends(require_permission("policies.read")),
    session: Session = Depends(get_db),
) -> Any:
    account = get_scoped_account(session, user=user, customer_code=customer_code)
    if account is None:
        return _error_response("Account not found.", 404)

    normalized_type = coverage_type.strip()
    if normalized_type not in rewrite_lines.registered_keys():
        return _error_response(
            "A supported coverage_type is required.", 422, label="Validation failed"
        )
    try:
        parsed_start = date.fromisoformat(start_date)
    except ValueError:
        return _error_response("A valid start_date in YYYY-MM-DD format is required.", 422)

    return {
        "success": True,
        "data": build_quote_options(
            session, account=account, coverage_type=normalized_type, start_date=parsed_start
        ),
    }


@router.get(
    "/accounts/{customer_code}/policy-rewrite/lines/{line_id}/coverage-form",
    response_model=RewriteEnvelope,
)
def get_line_coverage_form_route(
    customer_code: str,
    line_id: int = Path(..., ge=1),
    user: models.User = Depends(require_permission("policies.read")),
    session: Session = Depends(get_db),
) -> Any:
    account = get_scoped_account(session, user=user, customer_code=customer_code)
    if account is None:
        return _error_response("Account not found.", 404)

    line = session.execute(
        sa.select(models.LineOfBusiness).where(
            models.LineOfBusiness.id == line_id,
            models.LineOfBusiness.is_active.is_(True),
        )
    ).scalar_one_or_none()
    form = line.coverage_builder_rewrite_form if line is not None else None
    if form is None or form.published_version < 1:
        return _error_response(
            "A published Coverage Builder Rewrite form is not assigned to this line.", 404
        )
    version = coverage_builder_rewrite_forms.get_published_version(form.id, form.published_version)
    if version is None:
        return _error_response(
            "The assigned Coverage Builder Rewrite form version is missing.", 409
        )
    try:
        data = serialize_policy_form_for_account(account, form.id, version.number)
    except coverage_builder_rewrite_forms.CoverageBuilderRewriteError as error:
        return _error_response(str(error), error.status_code)
    except PolicyRewriteQuoteError as error:
        return _error_response(str(error), error.status_code)

    data.update({"contract_data": None, "quote_version": None, "quote_status": None})
    return {"success": True, "data": data}


@router.get("/policy-rewrite/quotes/{quote_id}/coverage-form", response_model=RewriteEnvelope)
def get_quote_coverage_form_route(
    quote_id: int = Path(..., ge=1),
    user: models.User = Depends(require_permission("policies.read")),
    session: Session = Depends(get_db),
) -> Any:
    quote = session.get(models.PolicyRewriteQuote, quote_id)
    account = (
        session.get(models.Account, quote.client_customer_code)
        if quote is not None
        else None
    )
    if quote is None or account is None or not account_in_scope(user, account):
        return _error_response("Policy not found.", 404)

    line = session.get(models.LineOfBusiness, quote.line_of_business_id)
    if rewrite_lines.contract_type(line, quote.contract_data) != "form":
        return _error_response(
            "This policy does not use a Coverage Builder Rewrite form.", 409
        )

    try:
        contract_data = quote.contract_data
        if quote.status == "issued":
            from app.services.policy import rewrite_change_service as changes

            current = changes.issued_snapshot(quote, changes.active_tip(quote))
            contract_data = current["contract_data"]
        if not isinstance(contract_data, dict):
            return _error_response("The saved Coverage Builder Rewrite contract is invalid.", 409)
        data = serialize_policy_form_for_account(
            account,
            contract_data.get("form_id"),
            contract_data.get("form_version"),
        )
    except coverage_builder_rewrite_forms.CoverageBuilderRewriteError as error:
        return _error_response(str(error), error.status_code)
    except PolicyRewriteQuoteError as error:
        return _error_response(str(error), error.status_code)

    data.update(
        {
            "contract_data": contract_data,
            "quote_version": quote.version,
            "quote_status": quote.status,
        }
    )
    return {"success": True, "data": data}


# ---------------------------------------------------------------------------
# Account Quotes CRUD, Revisions, Review, Issue, Withdraw, Assets & Financials
# ---------------------------------------------------------------------------


@router.get("/accounts/{customer_code}/policy-rewrite/quotes", response_model=RewriteEnvelope)
def list_account_quotes_route(
    customer_code: str,
    query: Annotated[RewriteQuoteListQuery, Query()],
    user: models.User = Depends(require_permission("policies.read")),
    session: Session = Depends(get_db),
) -> Any:
    if get_scoped_account(session, user=user, customer_code=customer_code) is None:
        return _error_response("Account not found.", 404)
    return {
        "success": True,
        "data": list_account_quotes(
            session, customer_code=customer_code, coverage_type=query.coverage_type
        ),
    }


@router.post(
    "/accounts/{customer_code}/policy-rewrite/quotes",
    response_model=RewriteEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def create_account_quote_route(
    customer_code: str,
    payload: PolicyRewriteQuoteCreateRequest,
    actor: models.User = Depends(require_permission("policies.write")),
    session: Session = Depends(get_db),
) -> Any:
    account = get_scoped_account(session, user=actor, customer_code=customer_code)
    if account is None:
        return _error_response("Account not found.", 404)

    data = _dump_quote_payload(payload)
    try:
        quote_data = prepare_quote_data(account, data, actor.id)
        quote = _QuoteModel(
            client_customer_code=customer_code,
            status="quote",
            **quote_data,
        )
        session.add(quote)
        session.flush()
        create_audit_log(
            db,
            operation="create",
            entity_type="policy_rewrite_quote",
            entity_id=quote.id,
            changes={"status": "quote", "transaction_type": "NBS"},
            note="Policy-rewrite quote created.",
        )
        session.commit()
    except PolicyRewriteQuoteError as err:
        session.rollback()
        return _error_response(str(err), err.status_code)
    except IntegrityError:
        session.rollback()
        logger.exception("rewrite.quote.create_conflict", customer_code=customer_code)
        return _error_response(
            "The quote could not be saved because of a data conflict.", 409
        )

    from app.utils.documents.document_service import DocumentService

    DocumentService.ensure_policy_directory(
        customer_code,
        account.name,
        policy_number=quote.policy_number,
        quote_id=quote.id,
    )
    logger.info(
        "rewrite.quote.created",
        customer_code=customer_code,
        quote_id=quote.id,
        actor_id=actor.id,
    )
    return {"success": True, "data": serialize_quote(session, quote)}


@router.get(
    "/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}",
    response_model=RewriteEnvelope,
)
def get_account_quote_route(
    customer_code: str,
    quote_id: int = Path(..., ge=1),
    user: models.User = Depends(require_permission("policies.read")),
    session: Session = Depends(get_db),
) -> Any:
    if get_scoped_account(session, user=user, customer_code=customer_code) is None:
        return _error_response("Account not found.", 404)
    quote = session.execute(
        sa.select(models.PolicyRewriteQuote).where(
            models.PolicyRewriteQuote.id == quote_id,
            models.PolicyRewriteQuote.client_customer_code == customer_code,
        )
    ).scalar_one_or_none()
    if quote is None:
        return _error_response("Policy-rewrite quote not found.", 404)

    transactions = list(
        session.execute(
            sa.select(models.PolicyRewriteTransaction).where(
                models.PolicyRewriteTransaction.quote_id == quote.id
            )
        )
        .scalars()
        .all()
    )
    transaction = next((row for row in transactions if row.transaction_type in ("NBS", "RWL")), None)
    return {"success": True, "data": serialize_quote(session, quote, transaction, transactions)}


@router.put(
    "/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}",
    response_model=RewriteEnvelope,
)
def update_account_quote_route(
    customer_code: str,
    payload: PolicyRewriteQuoteUpdateRequest,
    quote_id: int = Path(..., ge=1),
    actor: models.User = Depends(require_permission("policies.write")),
    session: Session = Depends(get_db),
) -> Any:
    account = get_scoped_account(session, user=actor, customer_code=customer_code)
    if account is None:
        return _error_response("Account not found.", 404)
    quote = get_locked_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if quote is None:
        return _error_response("Policy-rewrite quote not found.", 404)

    data = _dump_quote_payload(payload)
    expected_version = data.pop("version")
    previous_policy_number = quote.policy_number

    try:
        check_version(quote, expected_version)
        if quote.status == "withdrawn":
            session.rollback()
            return _error_response("A withdrawn policy quote cannot be edited.", 409)
        if quote.status != "quote":
            session.rollback()
            return _error_response("An issued policy quote cannot be edited.", 409)
        line = session.get(models.LineOfBusiness, quote.line_of_business_id)
        stored_type = rewrite_lines.contract_type(line, quote.contract_data)
        submitted_line = session.get(models.LineOfBusiness, data.get("line_of_business_id"))
        if stored_type == "commercial":
            data["contract_type"] = "commercial"
        elif data.get("contract_type") == "commercial":
            raise PolicyRewriteQuoteError(
                "Existing quotes cannot be converted to the coded commercial contract.", 409
            )
        elif stored_type == "form":
            if data.get("line_of_business_id") != quote.line_of_business_id:
                raise PolicyRewriteQuoteError(
                    "Existing Coverage Builder Rewrite quotes cannot switch lines of business.", 409
                )
            data["contract_type"] = "form"
            if isinstance(quote.contract_data, dict) and isinstance(data.get("contract_data"), dict):
                data["contract_data"] = {
                    **data["contract_data"],
                    "form_id": quote.contract_data.get("form_id"),
                    "form_version": quote.contract_data.get("form_version"),
                }
        else:
            target_type = rewrite_lines.contract_type(submitted_line, None)
            if submitted_line is not None and target_type != stored_type:
                raise PolicyRewriteQuoteError(
                    "Existing quotes cannot be converted to a different contract type here.", 409
                )
        if quote.renewal_of_id:
            from app.services.policy.rewrite_renewal_service import validate_draft

            validate_draft(quote, account, data)
        quote_data = prepare_quote_data(
            account,
            data,
            actor.id,
            renewal=quote if quote.renewal_of_id else None,
        )
        quote_data.pop("created_by_user_id")
        if quote.assets_unrecorded:
            quote_data["assets_unrecorded"] = not assets_ready_for_review(
                session, account, quote_data
            )
        changed_fields = [
            key for key, value in quote_data.items() if getattr(quote, key) != value
        ]
        if not changed_fields:
            session.rollback()
            return {"success": True, "data": serialize_quote(session, quote)}
        for key, value in quote_data.items():
            setattr(quote, key, value)
        create_audit_log(
            db,
            operation="update",
            entity_type="policy_rewrite_quote",
            entity_id=quote.id,
            changes={
                "previous_version": quote.version,
                "changed_fields": changed_fields,
            },
            note="Policy-rewrite quote updated.",
        )
        session.commit()
    except (VersionMismatchError, StaleDataError):
        session.rollback()
        raise
    except PolicyRewriteQuoteError as err:
        session.rollback()
        return _error_response(str(err), err.status_code)
    except IntegrityError:
        session.rollback()
        logger.exception("rewrite.quote.update_conflict", quote_id=quote_id)
        return _error_response(
            "The quote could not be saved because of a data conflict.", 409
        )

    if quote.policy_number != previous_policy_number:
        from app.utils.documents.document_service import DocumentService

        DocumentService.rename_policy_folder(
            customer_code,
            account.name or customer_code,
            previous_policy_number,
            quote.policy_number,
            quote_id=quote.id,
            session=session,
        )
        session.commit()

    logger.info("rewrite.quote.updated", quote_id=quote.id, actor_id=actor.id)
    return {"success": True, "data": serialize_quote(session, quote)}


@router.put(
    "/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}/assets",
    response_model=RewriteEnvelope,
)
def correct_quote_assets_route(
    customer_code: str,
    payload: PolicyRewriteAssetCorrectionRequest,
    quote_id: int = Path(..., ge=1),
    actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    if not user_is_admin(actor):
        return _error_response(
            "Administrator access is required to correct issued policy assets.", 403
        )
    account = get_scoped_account(session, user=actor, customer_code=customer_code)
    if account is None:
        return _error_response("Account not found.", 404)
    quote = get_locked_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if quote is None:
        return _error_response("Policy-rewrite quote not found.", 404)

    try:
        check_version(quote, payload.version)
        if quote.status != "issued" or quote.issued_at is None:
            session.rollback()
            return _error_response(
                "Only issued rewrite policies can have assets corrected.", 409
            )
        if quote.is_historical_stub:
            session.rollback()
            return _error_response(
                "Historical stub terms are read-only and cannot have assets edited.", 409
            )

        from app.services.policy import rewrite_change_service as changes

        line = session.get(models.LineOfBusiness, quote.line_of_business_id)
        tip = changes.active_tip(quote)
        current_snapshot = changes.issued_snapshot(quote, tip)
        current_contract = current_snapshot["contract_data"]
        current_policy_info = current_snapshot.get("policy_information") or {}
        current_resolved = current_snapshot.get("resolved_addresses")
        adapter = rewrite_lines.adapter_for(
            line,
            require_active=False,
            contract=current_contract,
        )
        loader = adapter.load_asset_correction or adapter.load_contract
        corrected = loader(payload.contract_data)
        if adapter.key == "form" and (
            corrected.get("form_id") != current_contract.get("form_id")
            or corrected.get("form_version") != current_contract.get("form_version")
        ):
            raise PolicyRewriteQuoteError(
                "Asset correction must keep the policy's pinned form version.", 409
            )
        if adapter.validate_asset_correction is not None:
            adapter.validate_asset_correction(
                account, quote.named_insureds, corrected, current_contract
            )
        else:
            adapter.validate_contract(account, quote.named_insureds, corrected, False)
        corrected = adapter.snapshot_contract(account, corrected)

        next_policy_info = None
        next_resolved = current_resolved
        addresses_changed = False
        if payload.policy_information is not None:
            candidate_info = payload.policy_information.model_dump()
            existing_info = {
                key: current_policy_info.get(
                    key,
                    True if key in ("mailing_same_as_account", "risk_same_as_mailing") else None,
                )
                for key in candidate_info
            }
            if (
                candidate_info != existing_info
                or payload.refresh_account_address
                or not current_resolved
            ):
                resolved = changes.resolve_policy_addresses(account, candidate_info)
                if candidate_info != existing_info or resolved != current_resolved:
                    next_policy_info = candidate_info
                    next_resolved = resolved
                    addresses_changed = True
        elif payload.refresh_account_address:
            from app.schemas.policy_rewrite import RewritePolicyInformationInput

            candidate_info = {
                key: current_policy_info.get(
                    key,
                    True if key in ("mailing_same_as_account", "risk_same_as_mailing") else None,
                )
                for key in RewritePolicyInformationInput.model_fields
            }
            resolved = changes.resolve_policy_addresses(account, candidate_info)
            if resolved != current_resolved:
                next_policy_info = candidate_info
                next_resolved = resolved
                addresses_changed = True

        if adapter.key == "commercial":
            if (
                addresses_changed
                and isinstance(next_resolved, dict)
                and isinstance(next_resolved.get("mailing"), dict)
            ):
                corrected["postal_address"] = deepcopy(next_resolved["mailing"])
            elif isinstance(current_contract.get("postal_address"), dict):
                corrected["postal_address"] = deepcopy(current_contract["postal_address"])
        corrected = rewrite_lines.freeze_locked_values(account, line, corrected)

        assets_were_unrecorded = quote.assets_unrecorded
        next_contract = json_safe(corrected)
        if adapter.key in ("home", "garage_auto"):
            next_assets_unrecorded = not bool(corrected.get("locations"))
        elif adapter.key == "auto":
            next_assets_unrecorded = False if (corrected.get("vehicles") or corrected.get("drivers")) else quote.assets_unrecorded
        elif adapter.key in ("commercial", "form"):
            next_assets_unrecorded = False
        else:
            next_assets_unrecorded = quote.assets_unrecorded
        if (
            next_contract == current_contract
            and next_assets_unrecorded == quote.assets_unrecorded
            and not addresses_changed
        ):
            session.rollback()
            return {
                "success": True,
                "data": {
                    "quote": serialize_quote(session, quote),
                    "revision_type": None,
                },
            }

        current_snapshot["contract_data"] = next_contract
        if addresses_changed and next_policy_info is not None:
            current_snapshot["policy_information"] = next_policy_info
            current_snapshot["resolved_addresses"] = next_resolved
        if tip is None:
            quote.contract_data = next_contract
            if addresses_changed and next_policy_info is not None:
                quote.policy_information = next_policy_info
        if quote.assets_unrecorded != next_assets_unrecorded:
            quote.assets_unrecorded = next_assets_unrecorded
        if not sa.inspect(quote).modified:
            increment_version(quote)
        session.flush()

        change_id = tip.id if tip else None
        has_prior_asset_revision = (
            session.execute(
                sa.select(models.PolicyRewriteRevision.id)
                .where(
                    models.PolicyRewriteRevision.quote_id == quote.id,
                    models.PolicyRewriteRevision.change_id == change_id,
                    models.PolicyRewriteRevision.revision_type.in_(
                        ("asset_baseline", "asset_edit")
                    ),
                )
                .limit(1)
            ).scalar_one_or_none()
            is not None
        )
        revision_type = "asset_edit" if has_prior_asset_revision else "asset_baseline"
        revision = _RevisionModel(
            quote_id=quote.id,
            quote_version=quote.version,
            change_id=change_id,
            revision_type=revision_type,
            contract_snapshot=deepcopy(current_snapshot),
            created_by_user_id=actor.id,
        )
        session.add(revision)
        create_audit_log(
            db,
            operation="update",
            entity_type="policy_rewrite_quote",
            entity_id=quote.id,
            changes={
                "previous_version": payload.version,
                "revision_type": revision_type,
                "changed_fields": [
                    *(["contract_data"] if next_contract != current_contract else []),
                    *(
                        ["policy_information", "resolved_addresses"]
                        if addresses_changed
                        else []
                    ),
                    *(
                        ["assets_unrecorded"]
                        if assets_were_unrecorded != quote.assets_unrecorded
                        else []
                    ),
                ],
                "change_id": change_id,
            },
            note="Issued rewrite policy assets corrected without creating a policy transaction.",
        )
        session.commit()
    except (VersionMismatchError, StaleDataError):
        session.rollback()
        raise
    except PolicyRewriteQuoteError as err:
        session.rollback()
        return _error_response(str(err), err.status_code)
    except IntegrityError:
        session.rollback()
        logger.exception("rewrite.quote.assets_conflict", quote_id=quote_id)
        return _error_response(
            "The policy assets could not be corrected because of a data conflict.", 409
        )
    except SQLAlchemyError:
        session.rollback()
        logger.exception("rewrite.quote.assets_failed", quote_id=quote_id)
        return _error_response(
            "The policy assets could not be corrected. No changes were saved.", 500
        )

    logger.info(
        "rewrite.quote.assets_corrected",
        quote_id=quote.id,
        revision_type=revision_type,
        actor_id=actor.id,
    )
    return {
        "success": True,
        "data": {
            "quote": serialize_quote(session, quote),
            "revision_type": revision_type,
        },
    }


@router.post(
    "/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}/convert-contract-type",
    response_model=RewriteEnvelope,
)
def convert_policy_rewrite_contract_type_route(
    customer_code: str,
    payload: PolicyRewriteConvertContractTypeRequest,
    quote_id: int = Path(..., ge=1),
    actor: models.User = Depends(require_permission("policies.write")),
    session: Session = Depends(get_db),
) -> Any:
    """Convert an existing policy/quote to its Line of Business's configured coded form."""
    from app.services.policy import rewrite_cancellation_service as cancellations
    from app.services.policy import rewrite_change_service as changes
    from app.services.policy.rewrite_lines import garage_auto as garage_auto_line

    account = get_scoped_account(session, user=actor, customer_code=customer_code)
    if account is None:
        return _error_response("Account not found.", 404)

    quote = get_locked_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if quote is None:
        return _error_response("Policy-rewrite quote not found.", 404)

    if quote.status == "issued" and not user_is_admin(actor):
        session.rollback()
        return _error_response(
            "Administrator access is required to switch the coverage form of an issued policy.",
            403,
        )
    if quote.status not in ("quote", "issued"):
        session.rollback()
        return _error_response(
            "Only draft quotes or issued policies can switch coverage forms.", 409
        )
    if quote.is_historical_stub:
        session.rollback()
        return _error_response(
            "Historical stub terms are read-only and cannot switch coverage forms.", 409
        )
    if quote.status == "issued" and cancellations.active_cancellation(quote) is not None:
        session.rollback()
        return _error_response(
            "A cancelled policy cannot switch coverage forms.", 409
        )

    try:
        check_version(quote, payload.version)
        line = session.get(models.LineOfBusiness, quote.line_of_business_id)
        if line is None or line.coverage_type != payload.target_contract_type:
            session.rollback()
            return _error_response(
                "This policy's line of business is not configured for the requested coverage form.",
                422,
            )

        current_type = rewrite_lines.contract_type(line, quote.contract_data)
        if current_type == payload.target_contract_type:
            session.rollback()
            return {
                "success": True,
                "data": {"quote": serialize_quote(session, quote)},
            }

        tip = changes.active_tip(quote) if quote.status == "issued" else None
        if tip is not None:
            session.rollback()
            return _error_response(
                "Reverse active mid-term changes before converting this policy's coverage form.",
                409,
            )

        source_contract = (
            changes.issued_snapshot(quote, None)["contract_data"]
            if quote.status == "issued"
            else quote.contract_data
        )
        converted = garage_auto_line.default_contract_from_commercial(source_contract)
        quote.contract_data = json_safe(converted)
        session.flush()

        revision_id = None
        if quote.status == "issued":
            change_id = None
            current_snapshot = changes.issued_snapshot(quote, None)
            current_snapshot["contract_data"] = json_safe(converted)
            has_prior_asset_revision = (
                session.execute(
                    sa.select(models.PolicyRewriteRevision.id)
                    .where(
                        models.PolicyRewriteRevision.quote_id == quote.id,
                        models.PolicyRewriteRevision.change_id == change_id,
                        models.PolicyRewriteRevision.revision_type.in_(
                            ("asset_baseline", "asset_edit")
                        ),
                    )
                    .limit(1)
                ).scalar_one_or_none()
                is not None
            )
            revision_type = "asset_edit" if has_prior_asset_revision else "asset_baseline"
            revision = _RevisionModel(
                quote_id=quote.id,
                quote_version=quote.version,
                change_id=change_id,
                revision_type=revision_type,
                contract_snapshot=deepcopy(current_snapshot),
                created_by_user_id=actor.id,
            )
            session.add(revision)
            session.flush()
            revision_id = revision.id

        create_audit_log(
            db,
            operation="update",
            entity_type="policy_rewrite_quote",
            entity_id=quote.id,
            changes={
                "previous_version": payload.version,
                "previous_contract_type": current_type,
                "contract_type": payload.target_contract_type,
                "revision_id": revision_id,
            },
            note=f"Converted policy contract form from {current_type} to {payload.target_contract_type}.",
        )
        session.commit()
    except (VersionMismatchError, StaleDataError):
        session.rollback()
        raise
    except PolicyRewriteQuoteError as err:
        session.rollback()
        return _error_response(str(err), err.status_code)
    except SQLAlchemyError:
        session.rollback()
        logger.exception("rewrite.quote.convert_contract_type_failed", quote_id=quote_id)
        return _error_response(
            "Could not convert the policy coverage form. No records were changed.", 500
        )

    logger.info(
        "rewrite.quote.contract_type_converted",
        customer_code=customer_code,
        quote_id=quote.id,
        previous_contract_type=current_type,
        contract_type=payload.target_contract_type,
        actor_id=actor.id,
    )
    return {
        "success": True,
        "data": {
            "quote": serialize_quote(session, quote),
            "revision_id": revision_id,
        },
    }


@router.post(
    "/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}/withdraw",
    response_model=RewriteEnvelope,
)
def withdraw_quote_route(
    customer_code: str,
    payload: PolicyRewriteQuoteVersionCommand,
    quote_id: int = Path(..., ge=1),
    actor: models.User = Depends(require_permission("policies.write")),
    session: Session = Depends(get_db),
) -> Any:
    if get_scoped_account(session, user=actor, customer_code=customer_code) is None:
        return _error_response("Account not found.", 404)
    quote = get_locked_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if quote is None:
        return _error_response("Policy-rewrite quote not found.", 404)

    try:
        check_version(quote, payload.version)
        if quote.status != "quote" or quote.issued_at is not None:
            session.rollback()
            return _error_response(
                "Only an unissued rewrite quote or renewal draft can be withdrawn.", 409
            )
        has_tx = (
            session.execute(
                sa.select(models.PolicyRewriteTransaction.id)
                .where(models.PolicyRewriteTransaction.quote_id == quote.id)
                .limit(1)
            ).scalar_one_or_none()
            is not None
        )
        if has_tx:
            session.rollback()
            return _error_response(
                "A rewrite quote with a recorded transaction cannot be withdrawn.", 409
            )

        previous_status = quote.status
        quote.status = "withdrawn"
        create_audit_log(
            db,
            operation="update",
            entity_type="policy_rewrite_quote",
            entity_id=quote.id,
            changes={
                "previous_version": payload.version,
                "previous_status": previous_status,
                "status": quote.status,
                "renewal_of_id": quote.renewal_of_id,
            },
            note="Unissued policy-rewrite quote withdrawn; saved revisions retained.",
        )
        session.flush()
        serialized = serialize_quote(session, quote)
        session.commit()
    except (VersionMismatchError, StaleDataError):
        session.rollback()
        raise
    except IntegrityError:
        session.rollback()
        logger.exception("rewrite.quote.withdraw_conflict", quote_id=quote_id)
        return _error_response(
            "The quote could not be withdrawn because of a data conflict.", 409
        )
    except Exception:
        session.rollback()
        logger.exception("rewrite.quote.withdraw_failed", quote_id=quote_id)
        return _error_response(
            "The quote could not be withdrawn. No changes were saved.", 500
        )

    logger.info("rewrite.quote.withdrawn", quote_id=quote_id, actor_id=actor.id)
    return {"success": True, "data": {"quote": serialized}}


@router.get(
    "/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}/revisions",
    response_model=RewriteEnvelope,
)
def get_quote_revisions_route(
    customer_code: str,
    quote_id: int = Path(..., ge=1),
    user: models.User = Depends(require_permission("policies.read")),
    session: Session = Depends(get_db),
) -> Any:
    from app.services.policy import rewrite_cancellation_service as cancellations

    if get_scoped_account(session, user=user, customer_code=customer_code) is None:
        return _error_response("Account not found.", 404)
    quote = session.execute(
        sa.select(models.PolicyRewriteQuote).where(
            models.PolicyRewriteQuote.id == quote_id,
            models.PolicyRewriteQuote.client_customer_code == customer_code,
        )
    ).scalar_one_or_none()
    if quote is None:
        return _error_response("Policy-rewrite quote not found.", 404)

    revisions = list(
        session.execute(
            sa.select(models.PolicyRewriteRevision)
            .where(models.PolicyRewriteRevision.quote_id == quote.id)
            .order_by(
                models.PolicyRewriteRevision.created_at.desc(),
                models.PolicyRewriteRevision.id.desc(),
            )
        )
        .scalars()
        .all()
    )
    change_states = {
        row.id: row.status
        for row in session.execute(
            sa.select(models.PolicyRewriteChange).where(
                models.PolicyRewriteChange.quote_id == quote.id
            )
        )
        .scalars()
        .all()
    }
    transaction = session.execute(
        sa.select(models.PolicyRewriteTransaction).where(
            models.PolicyRewriteTransaction.quote_id == quote.id,
            models.PolicyRewriteTransaction.transaction_type == opening_transaction_type(quote),
        )
    ).scalar_one_or_none()

    return {
        "success": True,
        "data": {
            "quote_id": quote.id,
            "version": quote.version,
            "policy_number": quote.policy_number,
            "status": quote.status,
            "is_historical_stub": quote.is_historical_stub,
            "opening_premium_unrecorded": quote.opening_premium_unrecorded,
            **cancellations.coverage_state(quote),
            "issued_at": quote.issued_at.isoformat() if quote.issued_at else None,
            "transaction": serialize_transaction(transaction),
            "revisions": [
                {
                    "id": rev.id,
                    "quote_version": rev.quote_version,
                    "revision_type": rev.revision_type,
                    "change_id": rev.change_id,
                    "change_status": change_states.get(rev.change_id),
                    "created_at": rev.created_at.isoformat(),
                    "created_by_user_id": rev.created_by_user_id,
                    "contract_snapshot": rev.contract_snapshot,
                }
                for rev in revisions
            ],
        },
    }


@router.post(
    "/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}/review",
    response_model=RewriteReviewResultEnvelope,
)
def review_quote_route(
    customer_code: str,
    payload: PolicyRewriteQuoteVersionCommand,
    quote_id: int = Path(..., ge=1),
    actor: models.User = Depends(require_permission("policies.write")),
    session: Session = Depends(get_db),
) -> Any:
    account = get_scoped_account(session, user=actor, customer_code=customer_code)
    if account is None:
        return _error_response("Account not found.", 404)
    quote = get_locked_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if quote is None:
        return _error_response("Policy-rewrite quote not found.", 404)

    try:
        check_version(quote, payload.version)
        if quote.status != "quote":
            session.rollback()
            return _error_response("Only a quote can be reviewed.", 409)
        if quote.assets_unrecorded and not quote.renewal_of_id:
            session.rollback()
            return _error_response(
                "Record and save the policy assets before reviewing this policy.", 422
            )
        if quote.renewal_of_id:
            from app.services.policy.rewrite_renewal_service import validate_draft

            validate_draft(quote, account)
        line = session.get(models.LineOfBusiness, quote.line_of_business_id)
        source_data = (
            quote.renewal_source_snapshot.get("contract_data")
            if quote.renewal_of_id and isinstance(quote.renewal_source_snapshot, dict)
            else None
        )
        reviewed_contract = rewrite_lines.prepare_contract(
            account,
            line,
            quote.named_insureds,
            quote.contract_data,
            for_review=not bool(quote.renewal_of_id),
            validated=True,
            source_contract=source_data,
        )
        reviewed_contract = rewrite_lines.freeze_locked_values(
            account, line, reviewed_contract
        )
        revision = session.execute(
            sa.select(models.PolicyRewriteRevision).where(
                models.PolicyRewriteRevision.quote_id == quote.id,
                models.PolicyRewriteRevision.quote_version == quote.version,
                models.PolicyRewriteRevision.revision_type == "review",
            )
        ).scalar_one_or_none()
        if revision is None:
            snapshot = contract_snapshot(quote)
            snapshot["contract_data"] = json_safe(reviewed_contract)
            revision = _RevisionModel(
                quote_id=quote.id,
                quote_version=quote.version,
                revision_type="review",
                contract_snapshot=snapshot,
                created_by_user_id=actor.id,
            )
            session.add(revision)
            create_audit_log(
                db,
                operation="update",
                entity_type="policy_rewrite_quote",
                entity_id=quote.id,
                changes={"reviewed_version": quote.version},
                note="Policy-rewrite quote reviewed.",
            )
            session.commit()
    except (VersionMismatchError, StaleDataError):
        session.rollback()
        raise
    except PolicyRewriteQuoteError as err:
        session.rollback()
        return _error_response(str(err), err.status_code)

    logger.info("rewrite.quote.reviewed", quote_id=quote.id, revision_id=revision.id, actor_id=actor.id)
    return {
        "success": True,
        "data": {
            "quote_id": quote.id,
            "quote_version": revision.quote_version,
            "revision_id": revision.id,
            "reviewed_at": revision.created_at.isoformat(),
        },
    }


@router.post(
    "/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}/issue",
    response_model=RewriteEnvelope,
)
def issue_quote_route(
    customer_code: str,
    payload: PolicyRewriteQuoteIssueRequest,
    quote_id: int = Path(..., ge=1),
    actor: models.User = Depends(require_permission("policies.issue")),
    session: Session = Depends(get_db),
) -> Any:
    account = get_scoped_account(session, user=actor, customer_code=customer_code)
    if account is None:
        return _error_response("Account not found.", 404)
    if not account.active:
        return _error_response("Cannot issue a policy on a deactivated account.", 409)
    quote = get_locked_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if quote is None:
        return _error_response("Policy-rewrite quote not found.", 404)

    financials_provided = "financials" in payload.model_fields_set
    try:
        check_version(quote, payload.version)
        if quote.status == "withdrawn":
            session.rollback()
            return _error_response("A withdrawn quote cannot be issued.", 409)
        if quote.status != "quote":
            session.rollback()
            return _error_response("This quote has already been issued.", 409)
        if quote.assets_unrecorded and not quote.renewal_of_id:
            session.rollback()
            return _error_response(
                "Record and save the policy assets before issuing this policy.", 422
            )
        line = session.get(models.LineOfBusiness, quote.line_of_business_id)
        if rewrite_lines.is_supported(line):
            rewrite_lines.validate_term(
                line, quote.contract_data, quote.start_date, quote.expiry_date
            )
        if quote.renewal_of_id:
            from app.services.policy.rewrite_renewal_service import validate_draft

            validate_draft(quote, account, for_issue=True)
        if not quote.policy_number or not quote.policy_number.strip():
            session.rollback()
            return _error_response("A policy number is required before issue.", 422)
        normalized_policy_number = quote.policy_number.strip()
        if quote.premium is None:
            session.rollback()
            return _error_response(
                "A known premium, including $0, is required before issue.", 422
            )

        if not quote.renewal_of_id:
            duplicate = session.execute(
                sa.select(models.PolicyRewriteQuote.id)
                .where(
                    models.PolicyRewriteQuote.id != quote.id,
                    models.PolicyRewriteQuote.insurance_company_id == quote.insurance_company_id,
                    models.PolicyRewriteQuote.policy_number == normalized_policy_number,
                    models.PolicyRewriteQuote.renewal_of_id.is_(None),
                    models.PolicyRewriteQuote.status == "issued",
                )
                .limit(1)
            ).scalar_one_or_none()
            if duplicate is not None:
                session.rollback()
                return _error_response(
                    "That policy number is already in use for this insurer in the rewrite workflow.",
                    409,
                )

        review = session.execute(
            sa.select(models.PolicyRewriteRevision).where(
                models.PolicyRewriteRevision.quote_id == quote.id,
                models.PolicyRewriteRevision.quote_version == quote.version,
                models.PolicyRewriteRevision.revision_type == "review",
            )
        ).scalar_one_or_none()
        if review is None:
            session.rollback()
            return _error_response("Review the current quote version before issuing it.", 409)

        statement_month = quote.statement_month
        if financials_provided:
            statement_month = (
                payload.financials.statement_month if payload.financials is not None else None
            )

        if statement_month is not None and not user_can_manage_owned(
            actor, "policies.confirm_financials", quote
        ):
            session.rollback()
            return _error_response(
                "You do not have permission to confirm policy financials. Issue with financials pending instead.",
                403,
            )

        issue_snapshot = deepcopy(review.contract_snapshot)
        if quote.policy_number != normalized_policy_number:
            quote.policy_number = normalized_policy_number
        issue_snapshot["policy_number"] = normalized_policy_number

        issued_now = datetime.now(UTC).replace(tzinfo=None)
        transaction = issue_reviewed_quote(
            quote, issue_snapshot, actor, statement_month, issued_now
        )
        create_audit_log(
            db,
            operation="create",
            entity_type="policy_rewrite_transaction",
            entity_id=transaction.id,
            changes={
                "quote_id": quote.id,
                "transaction_type": transaction.transaction_type,
                "premium": str(quote.premium),
                "previous_version": payload.version,
                "version": quote.version,
                "statement_month": transaction.statement_month,
                "status": transaction.status,
                "insurer_issued_at": (
                    quote.insurer_issued_at.isoformat() if quote.insurer_issued_at else None
                ),
                "financial_choice": (
                    ("pending" if payload.financials is None else "finalize")
                    if financials_provided
                    else "quote_statement_month"
                ),
                "agreement_snapshot": transaction.agreement_snapshot,
                **{
                    field: (
                        str(getattr(transaction, field))
                        if getattr(transaction, field) is not None
                        else None
                    )
                    for field in (
                        "gross_commission",
                        "brokerage_amount",
                        "branch_amount",
                        "agent_amount",
                    )
                },
            },
            note="Policy-rewrite policy issued.",
        )
        session.commit()
    except (VersionMismatchError, StaleDataError):
        session.rollback()
        raise
    except PolicyRewriteQuoteError as err:
        session.rollback()
        return _error_response(str(err), err.status_code)
    except IntegrityError:
        session.rollback()
        logger.exception("rewrite.quote.issue_conflict", quote_id=quote_id)
        return _error_response(
            "The policy could not be issued because of a data conflict.", 409
        )

    from app.utils.documents.document_service import DocumentService

    DocumentService.ensure_policy_directory(
        customer_code,
        account.name,
        policy_number=quote.policy_number,
        quote_id=quote.id,
    )
    logger.info(
        "rewrite.quote.issued",
        quote_id=quote.id,
        transaction_id=transaction.id,
        actor_id=actor.id,
    )
    return {"success": True, "data": serialize_quote(session, quote, transaction)}


@router.post(
    "/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}/finalize-financials",
    response_model=RewriteFinalizeFinancialsEnvelope,
)
def finalize_quote_financials_route(
    customer_code: str,
    payload: PolicyRewriteFinancialFinalizeRequest,
    quote_id: int = Path(..., ge=1),
    actor: models.User = Depends(require_permission("policies.read")),
    session: Session = Depends(get_db),
) -> Any:
    if get_scoped_account(session, user=actor, customer_code=customer_code) is None:
        return _error_response("Account not found.", 404)
    quote = get_locked_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if quote is None:
        return _error_response("Policy-rewrite quote not found.", 404)

    if not user_can_manage_owned(actor, "policies.confirm_financials", quote):
        session.rollback()
        return _error_response("You do not have permission to confirm policy financials.", 403)

    try:
        check_version(quote, payload.version)
        transaction = finalize_financials(quote, payload.statement_month)
        create_audit_log(
            db,
            operation="update",
            entity_type="policy_rewrite_transaction",
            entity_id=transaction.id,
            changes={
                "quote_id": quote.id,
                "previous_version": payload.version,
                "version": quote.version,
                "status": {"old": "pending", "new": "confirmed"},
                "statement_month": {"old": None, "new": transaction.statement_month},
                "premium": str(transaction.premium),
                "agreement_snapshot": transaction.agreement_snapshot,
                **{
                    field: str(getattr(transaction, field))
                    for field in (
                        "gross_commission",
                        "brokerage_amount",
                        "branch_amount",
                        "agent_amount",
                    )
                },
            },
            note=(
                f"Policy-rewrite {transaction.transaction_type} financials finalized "
                "using the issued premium and saved agreements."
            ),
        )
        session.commit()
    except (VersionMismatchError, StaleDataError):
        session.rollback()
        raise
    except PolicyRewriteQuoteError as err:
        session.rollback()
        return _error_response(str(err), err.status_code)
    except IntegrityError:
        session.rollback()
        logger.exception("rewrite.quote.finalize_conflict", quote_id=quote_id)
        return _error_response(
            "Financials could not be finalized because of a data conflict.", 409
        )

    logger.info(
        "rewrite.quote.financials_finalized",
        quote_id=quote.id,
        transaction_id=transaction.id,
        actor_id=actor.id,
    )
    return {
        "success": True,
        "data": {
            "quote_id": quote.id,
            "version": quote.version,
            "transaction": serialize_transaction(transaction),
        },
    }

