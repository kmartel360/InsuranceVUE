"""API for quotes stored in the isolated policy-rewrite workflow."""

import logging
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from flask import jsonify, request
from marshmallow import ValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm.exc import StaleDataError

import models
from app.auth import get_current_user
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import (
    PolicyRewriteQuoteError,
    finalize_financials,
    financial_summary,
    opening_transaction_type,
    require_new_quote_rollout,
    resolve_commission_basis,
    saved_financial_amounts,
    snapshot_named_insureds,
    prepare_quote_data as _prepare_quote_data,
    json_safe as _json_safe,
)
from app.services.policy import rewrite_lines
from app.services import coverage_builder_rewrite_forms
from app.utils.core.audit import create_audit_log
from app.utils.optimistic_locking import (
    VersionMismatchError,
    check_version,
    database_version_conflict,
    version_conflict_response,
)
from . import api_bp
from .policy_rewrite_schemas import (
    PolicyRewriteAssetCorrectionSchema,
    PolicyRewriteAutoIssueSchema,
    PolicyRewriteAutoQuoteWithdrawSchema,
    PolicyRewriteQuoteInputSchema,
    PolicyRewriteQuoteUpdateSchema,
    PolicyRewriteQuoteListSchema,
    PolicyRewriteFinancialFinalizeSchema,
    RewriteAutoCoverageCatalogueQuerySchema,
    RewriteAutoDriverHistoryQuerySchema,
)
from .utils import account_in_scope, member_in_scope, user_is_admin


logger = logging.getLogger(__name__)
_create_schema = PolicyRewriteQuoteInputSchema()
_update_schema = PolicyRewriteQuoteUpdateSchema()


def _error(message, status, *, label="Policy rewrite request failed", details=None):
    payload = {"success": False, "error": label, "message": message}
    if details is not None:
        payload["details"] = details
    return jsonify(payload), status


@api_bp.route("/policy-rewrite/prospects/import-quote", methods=["POST"])
def import_policy_rewrite_prospect_quote():
    from .policy_rewrite_intake_schemas import RewriteProspectQuoteIntakeSchema
    from app.services.policy.rewrite_prospect_intake import import_prospect_quote

    user = get_current_user()
    if user is None:
        return _error("Authentication required.", 401, label="Unauthorized")
    try:
        data = RewriteProspectQuoteIntakeSchema().load(request.get_json(silent=True) or {})
        account, quote = import_prospect_quote(
            data, user, account_in_scope=account_in_scope, member_in_scope=member_in_scope,
        )
        db.session.commit()
    except ValidationError as exc:
        db.session.rollback()
        return _error("Review the account, member and quote details.", 422, details=exc.messages)
    except PolicyRewriteQuoteError as exc:
        db.session.rollback()
        return _error(str(exc), exc.status_code)
    except VersionMismatchError as exc:
        db.session.rollback()
        return version_conflict_response(exc)
    except (IntegrityError, StaleDataError):
        db.session.rollback()
        logger.exception("Rewrite prospect PDF intake conflicted with stored data")
        return _error("The import conflicted with stored data. Reload before retrying.", 409)
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Rewrite prospect PDF intake failed")
        return _error("The import could not be saved. No records were created.", 500)
    return jsonify({"success": True, "data": {
        "customer_code": account.customer_code, "account_name": account.name,
        "quote": _serialize_quote(quote),
    }}), 201


@api_bp.route("/policy-rewrite/auto/coverage-catalogue", methods=["GET"])
def policy_rewrite_auto_coverage_catalogue():
    if get_current_user() is None:
        return _error("Authentication required.", 401, label="Unauthorized")
    try:
        query = RewriteAutoCoverageCatalogueQuerySchema().load(request.args.to_dict())
    except ValidationError as exc:
        return _error(
            "Invalid coverage catalogue query.", 422,
            label="Validation failed", details=exc.messages,
        )
    from app.services.policy.rewrite_auto.coverage_catalogue import get_coverage_catalogue

    return jsonify({
        "success": True,
        "data": get_coverage_catalogue(query["effective_date"], query["ownership"]),
    })


@api_bp.route("/policy-rewrite/auto/parse-quote", methods=["POST"])
def parse_policy_rewrite_auto_quote():
    if get_current_user() is None:
        return _error("Authentication required.", 401, label="Unauthorized")
    file = request.files.get("file")
    if file is None:
        return _error("No file uploaded.", 400)
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        return _error("File must be a PDF.", 400)
    from app.services.policy.rewrite_auto.quote_preview import parse_auto_quote_preview

    try:
        with TemporaryDirectory(prefix="rewrite-auto-quote-") as directory:
            path = Path(directory) / "quote.pdf"
            file.save(path)
            result = parse_auto_quote_preview(str(path))
    except ValueError as exc:
        return _error(str(exc), 400)
    return jsonify({"success": True, "data": result})


@api_bp.route("/policy-rewrite/auto/members/<int:member_id>/driver-history", methods=["GET"])
def policy_rewrite_auto_driver_history(member_id):
    user = get_current_user()
    if user is None:
        return _error("Authentication required.", 401, label="Unauthorized")
    member = models.AccountMember.query.filter_by(id=member_id).one_or_none()
    if member is None or not member_in_scope(user, member):
        return _error("Member not found.", 404)
    try:
        options = RewriteAutoDriverHistoryQuerySchema().load(request.args.to_dict())
    except ValidationError as exc:
        return _error(
            "Invalid driver history query.", 422,
            label="Validation failed", details=exc.messages,
        )
    from app.services.policy.rewrite_auto.driver_history import (
        DRIVER_FIELD_LABELS, serialize_source_driver,
    )

    query = models.AutoDriver.query.filter_by(member_id=member_id)
    exclude_id = options.get("exclude_id")
    if exclude_id:
        query = query.filter(models.AutoDriver.id != exclude_id)
    candidates = query.order_by(models.AutoDriver.updated_at.desc(), models.AutoDriver.id.desc()).all()
    if not candidates:
        return jsonify({"success": True, "data": None})
    top = candidates[0]
    disagrees = any(
        (getattr(candidate, field) or None) != (getattr(top, field) or None)
        for candidate in candidates[1:]
        for field in DRIVER_FIELD_LABELS
    )
    return jsonify({
        "success": True,
        "data": None if disagrees else serialize_source_driver(top),
        **({"candidates": [serialize_source_driver(row) for row in candidates]} if disagrees else {}),
    })


def _serialize_transaction(transaction):
    if transaction is None:
        return None
    result = {
        "id": transaction.id,
        "transaction_type": transaction.transaction_type,
        "effective_date": transaction.effective_date.isoformat(),
        "premium": float(transaction.premium) if transaction.premium is not None else None,
        "statement_month": transaction.statement_month,
        "status": transaction.status,
        "insurer_rate": transaction.agreement_snapshot["company"]["rate"],
        "reconciled": transaction.reconciled,
        **{
            field: float(getattr(transaction, field))
            if getattr(transaction, field) is not None else None
            for field in ("gross_commission", "brokerage_amount", "branch_amount", "agent_amount")
        },
    }
    return result


def _serialize_quote(quote, transaction=None, transactions=None):
    from app.services.policy import rewrite_cancellation_service as cancellations
    line = db.session.get(models.LineOfBusiness, quote.line_of_business_id)

    result = {
        "id": quote.id,
        "version": quote.version,
        "client_customer_code": quote.client_customer_code,
        "status": quote.status,
        "opening_type": opening_transaction_type(quote),
        "renewal_of_id": quote.renewal_of_id,
        "insurer_issued_at": quote.insurer_issued_at.isoformat() if quote.insurer_issued_at else None,
        "import_source": quote.import_source,
        "opening_premium_unrecorded": quote.opening_premium_unrecorded,
        "assets_unrecorded": quote.assets_unrecorded,
        "is_historical_stub": quote.is_historical_stub,
        **cancellations.coverage_state(quote),
        "policy_number": quote.policy_number,
        "insurance_company_id": quote.insurance_company_id,
        "insurance_company_name": quote.commission_basis["company"]["name"],
        "line_of_business_id": quote.line_of_business_id,
        "line_of_business_name": quote.commission_basis["line_of_business"]["name"],
        "coverage_type": line.coverage_type if line else None,
        "contract_type": rewrite_lines.contract_type(line, quote.contract_data),
        "contract_warnings": rewrite_lines.contract_warnings(line, quote.contract_data),
        "line_of_business_segment": line.business_segment if line else None,
        "commission_agreement_id": quote.commission_agreement_id,
        "brokerage_branch_agreement_id": quote.brokerage_branch_agreement_id,
        "user_commission_agreement_id": quote.user_commission_agreement_id,
        "brokerage_id": quote.brokerage_id,
        "branch_id": quote.branch_id,
        "writing_user_id": quote.writing_user_id,
        "start_date": quote.start_date.isoformat(),
        "expiry_date": quote.expiry_date.isoformat(),
        "premium": float(quote.premium) if quote.premium is not None else None,
        "statement_month": quote.statement_month,
        "named_insureds": quote.named_insureds,
        "contract_data": quote.contract_data,
        "policy_information": quote.policy_information,
        **({
            "broker_information": rewrite_lines.commercial.broker_information(
                quote.branch_id, quote.writing_user_id,
            ),
        } if "commercial_schema_version" in quote.contract_data else {}),
        "commission_basis": quote.commission_basis,
        "notes": quote.notes,
        "issued_at": quote.issued_at.isoformat() if quote.issued_at else None,
        "created_at": quote.created_at.isoformat() if quote.created_at else None,
        "updated_at": quote.updated_at.isoformat() if quote.updated_at else None,
        "transaction": _serialize_transaction(transaction),
        **({
            "financial_summary": financial_summary(
                transactions + cancellations.transactions(quote),
                opening_premium_unrecorded=quote.opening_premium_unrecorded,
            )
        } if transactions is not None else {}),
    }
    return result


def _account_for_user(customer_code):
    user = get_current_user()
    account = models.Account.query.filter_by(customer_code=customer_code).one_or_none()
    if not account or not account_in_scope(user, account):
        return None, None
    return account, user


def _quote_for_account(customer_code, quote_id, user):
    quote = models.PolicyRewriteQuote.query.filter_by(
        id=quote_id, client_customer_code=customer_code
    ).with_for_update().one_or_none()
    if not quote:
        return None
    account = models.Account.query.filter_by(customer_code=customer_code).one_or_none()
    if not account or not account_in_scope(user, account):
        return None
    return quote


def _load_payload(schema, payload):
    try:
        return schema.load(payload)
    except ValidationError as err:
        return None, err.messages


def _assets_ready_for_review(account, quote_data):
    line = db.session.get(models.LineOfBusiness, quote_data["line_of_business_id"])
    try:
        rewrite_lines.prepare_contract(
            account,
            line,
            quote_data["named_insureds"],
            quote_data["contract_data"],
            for_review=True,
            validated=True,
        )
    except PolicyRewriteQuoteError as error:
        if error.status_code == 422:
            return False
        raise
    return True


def _contract_snapshot(quote):
    from app.services.policy.rewrite_auto_quote_service import contract_snapshot
    return contract_snapshot(quote)


@api_bp.route(
    "/accounts/<customer_code>/policy-rewrite/quote-options",
    methods=["GET"],
)
def get_policy_rewrite_quote_options(customer_code):
    account, _user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    coverage_type = request.args.get("coverage_type", "").strip()
    if coverage_type not in rewrite_lines.registered_keys():
        return _error(
            "A supported coverage_type is required.",
            422,
            label="Validation failed",
        )
    try:
        start_date = date.fromisoformat(request.args.get("start_date", ""))
    except ValueError:
        return _error("A valid start_date in YYYY-MM-DD format is required.", 422)

    return _quote_options_response(account, coverage_type, start_date)


@api_bp.route("/policy-rewrite/prospects/quote-options", methods=["GET"])
def get_policy_rewrite_prospect_quote_options():
    from .policy_rewrite_intake_schemas import RewriteProspectQuoteOptionsSchema
    from app.services.account_service import assign_creation_ownership

    user = get_current_user()
    if user is None:
        return _error("Authentication required.", 401, label="Unauthorized")
    try:
        query = RewriteProspectQuoteOptionsSchema().load(request.args.to_dict())
        if "existing_customer_code" in query:
            account, _ = _account_for_user(query["existing_customer_code"])
            if account is None:
                return _error("Account not found.", 404)
        else:
            account = models.Account()
            assign_creation_ownership(account, user)
    except ValidationError as exc:
        return _error("Review the quote options and account ownership.", 422, details=exc.messages)
    return _quote_options_response(account, query["coverage_type"], query["start_date"])


def _quote_options_response(account, coverage_type, start_date):
    lines_query = models.LineOfBusiness.query.filter_by(is_active=True)
    if coverage_type == "form":
        lines_query = lines_query.join(
            models.CoverageBuilderRewriteForm,
            models.LineOfBusiness.coverage_builder_rewrite_form_id
            == models.CoverageBuilderRewriteForm.id,
        ).filter(models.CoverageBuilderRewriteForm.published_version > 0)
    elif coverage_type == "template":
        lines_query = lines_query.join(
            models.CoverageTemplate,
            models.LineOfBusiness.coverage_template_id == models.CoverageTemplate.id,
        ).filter(
            models.CoverageTemplate.is_active.is_(True),
            models.LineOfBusiness.coverage_builder_rewrite_form_id.is_(None),
        )
    elif coverage_type == "commercial":
        lines_query = lines_query.filter(
            models.LineOfBusiness.business_segment == "commercial",
            models.LineOfBusiness.coverage_type.is_(None)
            | models.LineOfBusiness.coverage_type.notin_(("auto", "home")),
        )
    else:
        lines_query = lines_query.filter_by(
            coverage_type=coverage_type,
            coverage_template_id=None,
        ).filter(models.LineOfBusiness.coverage_builder_rewrite_form_id.is_(None))
    lines = lines_query.order_by(models.LineOfBusiness.name).all()
    line_ids = [line.id for line in lines]
    lines_by_id = {line.id: line for line in lines}
    agreements = []
    if line_ids:
        rows = models.CommissionCompanyAgreement.query.filter(
            models.CommissionCompanyAgreement.line_of_business_id.in_(line_ids),
            models.CommissionCompanyAgreement.effective_date <= start_date,
            (models.CommissionCompanyAgreement.end_date.is_(None))
            | (models.CommissionCompanyAgreement.end_date >= start_date),
        ).order_by(
            models.CommissionCompanyAgreement.insurance_company_id,
            models.CommissionCompanyAgreement.id,
        ).all()
        companies_by_id = {
            company.id: company
            for company in models.InsuranceCompany.query.filter(
                models.InsuranceCompany.id.in_(
                    {row.insurance_company_id for row in rows}
                )
            ).all()
        } if rows else {}
        for row in rows:
            if not (
                row.transaction_types is None
                or "NBS" in {
                    item.strip().upper()
                    for item in row.transaction_types.split(",")
                }
            ):
                continue
            line = lines_by_id.get(row.line_of_business_id)
            company = companies_by_id.get(row.insurance_company_id)
            eligible = not bool(row.criteria)
            error = None
            try:
                resolve_commission_basis(
                    account,
                    row.insurance_company_id,
                    row.line_of_business_id,
                    row.id,
                    start_date,
                )
            except PolicyRewriteQuoteError as err:
                eligible = False
                error = str(err)
            agreements.append({
                "id": row.id,
                "insurance_company_id": row.insurance_company_id,
                "insurance_company_name": company.name if company else None,
                "line_of_business_id": row.line_of_business_id,
                "line_of_business_name": line.name if line else None,
                "label": row.label,
                "commission_rate": float(row.commission_rate),
                "eligible": eligible,
                "eligibility_error": error,
            })

    return jsonify({
        "success": True,
        "data": {
            "start_date": start_date.isoformat(),
            "agreements": agreements,
            "lines_of_business": [
                {"id": line.id, "name": line.name} for line in lines
            ],
            **({
                "broker_information": rewrite_lines.commercial.broker_information(
                    account.branch_id, account.writing_user_id,
                ),
            } if coverage_type == "commercial" else {}),
        },
    })


def _serialize_policy_form_for_account(account, form_id, form_version):
    version = coverage_builder_rewrite_forms.get_published_version(form_id, form_version)
    if version is None:
        raise PolicyRewriteQuoteError("The pinned Coverage Builder Rewrite form was not found.", 409)
    from app.services.coverage_builder_rewrite_source import build_source_context

    return {
        "form": coverage_builder_rewrite_forms.serialize_policy_version(version),
        "source_context": build_source_context(account.customer_code),
    }


@api_bp.route(
    "/accounts/<customer_code>/policy-rewrite/lines/<int:line_id>/coverage-form",
    methods=["GET"],
)
def get_policy_rewrite_line_form(customer_code, line_id):
    account, _user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    line = models.LineOfBusiness.query.filter_by(id=line_id, is_active=True).one_or_none()
    form = (
        line.coverage_builder_rewrite_form
        if line is not None
        else None
    )
    if form is None or form.published_version < 1:
        return _error("A published Coverage Builder Rewrite form is not assigned to this line.", 404)
    version = coverage_builder_rewrite_forms.get_published_version(
        form.id, form.published_version
    )
    if version is None:
        return _error("The assigned Coverage Builder Rewrite form version is missing.", 409)
    try:
        data = _serialize_policy_form_for_account(account, form.id, version.number)
    except coverage_builder_rewrite_forms.CoverageBuilderRewriteError as error:
        return _error(str(error), error.status_code)
    data.update({"contract_data": None, "quote_version": None, "quote_status": None})
    return jsonify({"success": True, "data": data})


@api_bp.route(
    "/policy-rewrite/quotes/<int:quote_id>/coverage-form",
    methods=["GET"],
)
def get_policy_rewrite_quote_form(quote_id):
    user = get_current_user()
    if user is None:
        return _error("Authentication required.", 401, label="Unauthorized")
    quote = db.session.get(models.PolicyRewriteQuote, quote_id)
    account = (
        models.Account.query.filter_by(customer_code=quote.client_customer_code).one_or_none()
        if quote is not None
        else None
    )
    if quote is None or account is None or not account_in_scope(user, account):
        return _error("Policy not found.", 404)
    if rewrite_lines.contract_type(
        db.session.get(models.LineOfBusiness, quote.line_of_business_id),
        quote.contract_data,
    ) != "form":
        return _error("This policy does not use a Coverage Builder Rewrite form.", 409)
    contract_data = quote.contract_data
    if quote.status == "issued":
        from app.services.policy import rewrite_change_service as changes

        current = changes.issued_snapshot(quote, changes.active_tip(quote))
        contract_data = current["contract_data"]
    try:
        data = _serialize_policy_form_for_account(
            account,
            contract_data.get("form_id"),
            contract_data.get("form_version"),
        )
    except coverage_builder_rewrite_forms.CoverageBuilderRewriteError as error:
        return _error(str(error), error.status_code)
    data.update({
        "contract_data": contract_data,
        "quote_version": quote.version,
        "quote_status": quote.status,
    })
    return jsonify({"success": True, "data": data})


@api_bp.route(
    "/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>/assets",
    methods=["PUT"],
)
def correct_policy_rewrite_assets(customer_code, quote_id):
    account, user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    if not user_is_admin(user):
        return _error("Administrator access is required to correct issued policy assets.", 403)
    quote = _quote_for_account(customer_code, quote_id, user)
    if quote is None:
        return _error("Policy-rewrite quote not found.", 404)
    data = _load_payload(PolicyRewriteAssetCorrectionSchema(), request.get_json(silent=True) or {})
    if isinstance(data, tuple):
        return _error("Asset correction validation failed.", 422, details=data[1])

    try:
        check_version(quote, data["version"])
        if quote.status != "issued" or quote.issued_at is None:
            db.session.rollback()
            return _error("Only issued rewrite policies can have assets corrected.", 409)

        from app.services.policy import rewrite_change_service as changes

        line = db.session.get(models.LineOfBusiness, quote.line_of_business_id)
        current_snapshot = changes.issued_snapshot(quote, changes.active_tip(quote))
        current_contract = current_snapshot["contract_data"]
        adapter = rewrite_lines.adapter_for(
            line,
            require_active=False,
            contract=current_contract,
        )
        corrected = adapter.load_contract(data["contract_data"])
        if adapter.key == "form" and (
            corrected.get("form_id") != current_contract.get("form_id")
            or corrected.get("form_version") != current_contract.get("form_version")
        ):
            raise PolicyRewriteQuoteError(
                "Asset correction must keep the policy's pinned form version.", 409
            )
        adapter.validate_contract(account, quote.named_insureds, corrected, False)
        corrected = adapter.snapshot_contract(account, corrected)
        corrected = rewrite_lines.freeze_locked_values(account, line, corrected)
        assets_were_unrecorded = quote.assets_unrecorded
        current_snapshot["contract_data"] = _json_safe(corrected)
        quote.contract_data = _json_safe(corrected)
        if (
            adapter.key == "home" and corrected.get("locations")
            or adapter.key == "auto" and (corrected.get("vehicles") or corrected.get("drivers"))
            or adapter.key == "commercial"
        ):
            quote.assets_unrecorded = False
        db.session.flush()

        tip = changes.active_tip(quote)
        change_id = tip.id if tip else None
        has_prior_asset_revision = models.PolicyRewriteRevision.query.filter(
            models.PolicyRewriteRevision.quote_id == quote.id,
            models.PolicyRewriteRevision.change_id == change_id,
            models.PolicyRewriteRevision.revision_type.in_(("asset_baseline", "asset_edit")),
        ).first() is not None
        revision_type = "asset_edit" if has_prior_asset_revision else "asset_baseline"
        revision = models.PolicyRewriteRevision(
            quote_id=quote.id,
            quote_version=quote.version,
            change_id=change_id,
            revision_type=revision_type,
            contract_snapshot=deepcopy(current_snapshot),
            created_by_user_id=user.id,
        )
        db.session.add(revision)
        create_audit_log(
            db,
            operation="update",
            entity_type="policy_rewrite_quote",
            entity_id=quote.id,
            changes={
                "previous_version": data["version"],
                "revision_type": revision_type,
                "changed_fields": [
                    "contract_data",
                    *(["assets_unrecorded"] if assets_were_unrecorded != quote.assets_unrecorded else []),
                ],
                "change_id": change_id,
            },
            note="Issued rewrite policy assets corrected without creating a policy transaction.",
        )
        db.session.commit()
        return jsonify({
            "success": True,
            "data": {
                "quote": _serialize_quote(quote),
                "revision_type": revision_type,
            },
        })
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except StaleDataError:
        db.session.rollback()
        return database_version_conflict()
    except PolicyRewriteQuoteError as err:
        db.session.rollback()
        return _error(str(err), err.status_code)
    except IntegrityError:
        db.session.rollback()
        logger.exception("Policy-rewrite asset correction failed on a database constraint")
        return _error("The policy assets could not be corrected because of a data conflict.", 409)
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Policy-rewrite asset correction failed")
        return _error("The policy assets could not be corrected. No changes were saved.", 500)


@api_bp.route(
    "/accounts/<customer_code>/policy-rewrite/quotes",
    methods=["GET"],
)
def list_policy_rewrite_auto_quotes(customer_code):
    account, _user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    options = _load_payload(PolicyRewriteQuoteListSchema(), request.args.to_dict())
    if isinstance(options, tuple):
        return _error("Quote list validation failed.", 422, details=options[1])
    query = models.PolicyRewriteQuote.query.filter_by(client_customer_code=customer_code)
    if "coverage_type" in options:
        if options["coverage_type"] == "form":
            query = query.join(
                models.LineOfBusiness,
                models.PolicyRewriteQuote.line_of_business_id == models.LineOfBusiness.id,
            ).filter(models.LineOfBusiness.coverage_builder_rewrite_form_id.is_not(None))
        elif options["coverage_type"] == "template":
            query = query.filter(
                models.PolicyRewriteQuote.contract_data["template_version_id"].as_string().is_not(None)
            )
        else:
            query = query.join(
                models.LineOfBusiness,
                models.PolicyRewriteQuote.line_of_business_id == models.LineOfBusiness.id,
            ).filter(
                models.LineOfBusiness.coverage_type == options["coverage_type"],
                models.LineOfBusiness.coverage_template_id.is_(None),
                models.LineOfBusiness.coverage_builder_rewrite_form_id.is_(None),
            )
    quotes = query.order_by(
        models.PolicyRewriteQuote.updated_at.desc(), models.PolicyRewriteQuote.id.desc(),
    ).all()
    transactions = {quote.id: [] for quote in quotes}
    if quotes:
        for row in models.PolicyRewriteTransaction.query.filter(
            models.PolicyRewriteTransaction.quote_id.in_([quote.id for quote in quotes]),
        ).all():
            transactions[row.quote_id].append(row)
    return jsonify({
        "success": True,
        "data": [
            _serialize_quote(quote, next((row for row in transactions[quote.id] if row.transaction_type in ("NBS", "RWL")), None), transactions[quote.id])
            for quote in quotes
        ],
    })


@api_bp.route(
    "/accounts/<customer_code>/policy-rewrite/quotes",
    methods=["POST"],
)
def create_policy_rewrite_auto_quote(customer_code):
    account, user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    data = _load_payload(_create_schema, request.get_json(silent=True) or {})
    if isinstance(data, tuple):
        return _error("Quote validation failed.", 422, details=data[1])

    try:
        require_new_quote_rollout(account)
        quote_data = _prepare_quote_data(account, data, user.id)
        quote = models.PolicyRewriteQuote(
            client_customer_code=customer_code,
            status="quote",
            **quote_data,
        )
        db.session.add(quote)
        db.session.flush()
        create_audit_log(
            db,
            operation="create",
            entity_type="policy_rewrite_quote",
            entity_id=quote.id,
            changes={"status": "quote", "transaction_type": "NBS"},
            note="Policy-rewrite quote created.",
        )
        db.session.commit()
    except PolicyRewriteQuoteError as err:
        db.session.rollback()
        return _error(str(err), err.status_code)
    except IntegrityError:
        db.session.rollback()
        logger.exception("Policy-rewrite Auto quote creation failed on a database constraint")
        return _error("The quote could not be saved because of a data conflict.", 409)

    return jsonify({"success": True, "data": _serialize_quote(quote)}), 201


@api_bp.route(
    "/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>",
    methods=["GET"],
)
def get_policy_rewrite_auto_quote(customer_code, quote_id):
    account, user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    quote = models.PolicyRewriteQuote.query.filter_by(
        id=quote_id, client_customer_code=customer_code
    ).one_or_none()
    if not quote:
        return _error("Policy-rewrite quote not found.", 404)
    transactions = models.PolicyRewriteTransaction.query.filter_by(quote_id=quote.id).all()
    transaction = next((row for row in transactions if row.transaction_type in ("NBS", "RWL")), None)
    return jsonify({"success": True, "data": _serialize_quote(quote, transaction, transactions)})


@api_bp.route(
    "/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>/withdraw",
    methods=["POST"],
)
def withdraw_policy_rewrite_auto_quote(customer_code, quote_id):
    account, user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    quote = _quote_for_account(customer_code, quote_id, user)
    if quote is None:
        return _error("Policy-rewrite quote not found.", 404)
    data = _load_payload(PolicyRewriteAutoQuoteWithdrawSchema(), request.get_json(silent=True))
    if isinstance(data, tuple):
        return _error("Withdraw validation failed.", 422, details=data[1])
    try:
        check_version(quote, data["version"])
        if quote.status != "quote" or quote.issued_at is not None:
            db.session.rollback()
            return _error("Only an unissued rewrite quote or renewal draft can be withdrawn.", 409)
        if models.PolicyRewriteTransaction.query.filter_by(quote_id=quote.id).first() is not None:
            db.session.rollback()
            return _error("A rewrite quote with a recorded transaction cannot be withdrawn.", 409)
        previous_status = quote.status
        quote.status = "withdrawn"
        create_audit_log(
            db, operation="update", entity_type="policy_rewrite_quote", entity_id=quote.id,
            changes={"previous_version": data["version"], "previous_status": previous_status,
                     "status": quote.status, "renewal_of_id": quote.renewal_of_id},
            note="Unissued policy-rewrite Auto quote withdrawn; saved revisions retained.",
        )
        db.session.flush()
        response = jsonify({"success": True, "data": {"quote": _serialize_quote(quote)}})
        db.session.commit()
        return response
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except StaleDataError:
        db.session.rollback()
        return database_version_conflict()
    except IntegrityError:
        db.session.rollback()
        logger.exception("Policy-rewrite quote withdrawal failed on a database constraint")
        return _error("The quote could not be withdrawn because of a data conflict.", 409)
    except Exception:
        db.session.rollback()
        logger.exception("Policy-rewrite quote withdrawal failed")
        return _error("The quote could not be withdrawn. No changes were saved.", 500)


@api_bp.route(
    "/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>/revisions",
    methods=["GET"],
)
def get_policy_rewrite_auto_revisions(customer_code, quote_id):
    from app.services.policy import rewrite_cancellation_service as cancellations

    account, _user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    quote = models.PolicyRewriteQuote.query.filter_by(
        id=quote_id, client_customer_code=customer_code,
    ).one_or_none()
    if not quote:
        return _error("Policy-rewrite quote not found.", 404)
    revisions = models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote.id,
    ).order_by(
        models.PolicyRewriteRevision.created_at.desc(),
        models.PolicyRewriteRevision.id.desc(),
    ).all()
    change_states = {
        row.id: row.status for row in models.PolicyRewriteChange.query.filter_by(quote_id=quote.id).all()
    }
    transaction = models.PolicyRewriteTransaction.query.filter_by(
        quote_id=quote.id, transaction_type=opening_transaction_type(quote),
    ).one_or_none()
    return jsonify({
        "success": True,
        "data": {
            "quote_id": quote.id,
            "version": quote.version,
            "policy_number": quote.policy_number,
            "status": quote.status,
            **cancellations.coverage_state(quote),
            "issued_at": quote.issued_at.isoformat() if quote.issued_at else None,
            "transaction": _serialize_transaction(transaction),
            "revisions": [{
                "id": revision.id,
                "quote_version": revision.quote_version,
                "revision_type": revision.revision_type,
                "change_id": revision.change_id,
                "change_status": change_states.get(revision.change_id),
                "created_at": revision.created_at.isoformat(),
                "created_by_user_id": revision.created_by_user_id,
                "contract_snapshot": revision.contract_snapshot,
            } for revision in revisions],
        },
    })


@api_bp.route(
    "/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>",
    methods=["PUT"],
)
def update_policy_rewrite_auto_quote(customer_code, quote_id):
    account, user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    quote = _quote_for_account(customer_code, quote_id, user)
    if not quote:
        return _error("Policy-rewrite quote not found.", 404)
    data = _load_payload(_update_schema, request.get_json(silent=True) or {})
    if isinstance(data, tuple):
        return _error("Quote validation failed.", 422, details=data[1])

    try:
        check_version(quote, data.pop("version"))
        if quote.status != "quote":
            db.session.rollback()
            return _error("An issued policy quote cannot be edited.", 409)
        line = db.session.get(models.LineOfBusiness, quote.line_of_business_id)
        stored_type = rewrite_lines.contract_type(line, quote.contract_data)
        if stored_type == "commercial":
            data["contract_type"] = "commercial"
        elif data.get("contract_type") == "commercial":
            raise PolicyRewriteQuoteError(
                "Existing quotes cannot be converted to the coded commercial contract.", 409,
            )
        if quote.renewal_of_id:
            from app.services.policy.rewrite_renewal_service import validate_draft
            validate_draft(quote, account, data)
        quote_data = _prepare_quote_data(account, data, user.id, renewal=quote if quote.renewal_of_id else None)
        quote_data.pop("created_by_user_id")
        if quote.assets_unrecorded:
            quote_data["assets_unrecorded"] = not _assets_ready_for_review(account, quote_data)
        changed_fields = [
            key for key, value in quote_data.items()
            if getattr(quote, key) != value
        ]
        if not changed_fields:
            db.session.rollback()
            return jsonify({"success": True, "data": _serialize_quote(quote)})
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
            note="Policy-rewrite Auto quote updated.",
        )
        db.session.commit()
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except StaleDataError:
        db.session.rollback()
        return database_version_conflict()
    except PolicyRewriteQuoteError as err:
        db.session.rollback()
        return _error(str(err), err.status_code)
    except IntegrityError:
        db.session.rollback()
        logger.exception("Policy-rewrite Auto quote update failed on a database constraint")
        return _error("The quote could not be saved because of a data conflict.", 409)

    return jsonify({"success": True, "data": _serialize_quote(quote)})


@api_bp.route(
    "/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>/review",
    methods=["POST"],
)
def review_policy_rewrite_auto_quote(customer_code, quote_id):
    account, user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    quote = _quote_for_account(customer_code, quote_id, user)
    if not quote:
        return _error("Policy-rewrite quote not found.", 404)
    payload = request.get_json(silent=True) or {}
    version = payload.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        return _error("A valid quote version is required.", 422)

    try:
        check_version(quote, version)
        if quote.status != "quote":
            db.session.rollback()
            return _error("Only a quote can be reviewed.", 409)
        if quote.assets_unrecorded:
            db.session.rollback()
            return _error("Record and save the policy assets before reviewing this renewal.", 422)
        if quote.renewal_of_id:
            from app.services.policy.rewrite_renewal_service import validate_draft
            validate_draft(quote, account)
        line = models.LineOfBusiness.query.filter_by(id=quote.line_of_business_id).one_or_none()
        reviewed_contract = rewrite_lines.prepare_contract(
            account, line, quote.named_insureds, quote.contract_data,
            for_review=True, validated=True,
        )
        reviewed_contract = rewrite_lines.freeze_locked_values(
            account, line, reviewed_contract
        )
        revision = models.PolicyRewriteRevision.query.filter_by(
            quote_id=quote.id,
            quote_version=quote.version,
            revision_type="review",
        ).one_or_none()
        if not revision:
            snapshot = _contract_snapshot(quote)
            snapshot["contract_data"] = _json_safe(reviewed_contract)
            revision = models.PolicyRewriteRevision(
                quote_id=quote.id,
                quote_version=quote.version,
                revision_type="review",
                contract_snapshot=snapshot,
                created_by_user_id=user.id,
            )
            db.session.add(revision)
            create_audit_log(
                db,
                operation="update",
                entity_type="policy_rewrite_quote",
                entity_id=quote.id,
                changes={"reviewed_version": quote.version},
                note="Policy-rewrite Auto quote reviewed.",
            )
            db.session.commit()
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except StaleDataError:
        db.session.rollback()
        return database_version_conflict()
    except PolicyRewriteQuoteError as err:
        db.session.rollback()
        return _error(str(err), err.status_code)

    return jsonify({
        "success": True,
        "data": {
            "quote_id": quote.id,
            "quote_version": revision.quote_version,
            "revision_id": revision.id,
            "reviewed_at": revision.created_at.isoformat(),
        },
    })


@api_bp.route(
    "/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>/issue",
    methods=["POST"],
)
def issue_policy_rewrite_auto_quote(customer_code, quote_id):
    account, user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    quote = _quote_for_account(customer_code, quote_id, user)
    if not quote:
        return _error("Policy-rewrite quote not found.", 404)
    data = _load_payload(PolicyRewriteAutoIssueSchema(), request.get_json(silent=True))
    if isinstance(data, tuple):
        return _error("Issue validation failed.", 422, details=data[1])
    version = data["version"]

    try:
        check_version(quote, version)
        if quote.status != "quote":
            db.session.rollback()
            return _error("This quote has already been issued.", 409)
        line = db.session.get(models.LineOfBusiness, quote.line_of_business_id)
        if rewrite_lines.is_supported(line):
            rewrite_lines.validate_term(line, quote.contract_data, quote.start_date, quote.expiry_date)
        if quote.renewal_of_id:
            from app.services.policy.rewrite_renewal_service import validate_draft
            validate_draft(quote, account, for_issue=True)
        if not quote.policy_number or not quote.policy_number.strip():
            db.session.rollback()
            return _error("A policy number is required before issue.", 422)
        if quote.premium is None:
            db.session.rollback()
            return _error("A known premium, including $0, is required before issue.", 422)
        duplicate = models.PolicyRewriteQuote.query.filter(
            models.PolicyRewriteQuote.id != quote.id,
            models.PolicyRewriteQuote.policy_number == quote.policy_number,
            models.PolicyRewriteQuote.status == "issued",
        ).first() if not quote.renewal_of_id else None
        if duplicate:
            db.session.rollback()
            return _error("That policy number is already in use in the rewrite workflow.", 409)

        review = models.PolicyRewriteRevision.query.filter_by(
            quote_id=quote.id,
            quote_version=quote.version,
            revision_type="review",
        ).one_or_none()
        if not review:
            db.session.rollback()
            return _error(
                "Review the current quote version before issuing it.", 409
            )

        if quote.assets_unrecorded:
            quote.assets_unrecorded = False
        statement_month = quote.statement_month
        if "financials" in data:
            statement_month = data["financials"]["statement_month"] if data["financials"] is not None else None
        if statement_month is not None:
            from app.services.auth.permissions import user_can_manage_owned

            if not user_can_manage_owned(user, "policies.confirm_financials", quote):
                db.session.rollback()
                return _error(
                    "You do not have permission to confirm policy financials. Issue with financials pending instead.",
                    403,
                )
        from app.services.policy.rewrite_auto_quote_service import issue_reviewed_quote
        transaction = issue_reviewed_quote(quote, review.contract_snapshot, user, statement_month, datetime.now(timezone.utc).replace(tzinfo=None))
        create_audit_log(
            db,
            operation="create",
            entity_type="policy_rewrite_transaction",
            entity_id=transaction.id,
            changes={
                "quote_id": quote.id,
                "transaction_type": transaction.transaction_type,
                "premium": str(quote.premium),
                "previous_version": version,
                "version": quote.version,
                "statement_month": transaction.statement_month,
                "status": transaction.status,
                "insurer_issued_at": quote.insurer_issued_at.isoformat() if quote.insurer_issued_at else None,
                "financial_choice": (
                    "pending" if data["financials"] is None else "finalize"
                ) if "financials" in data else "quote_statement_month",
                "agreement_snapshot": transaction.agreement_snapshot,
                **{
                    field: str(getattr(transaction, field))
                    if getattr(transaction, field) is not None else None
                    for field in ("gross_commission", "brokerage_amount", "branch_amount", "agent_amount")
                },
            },
            note="Policy-rewrite Auto policy issued.",
        )
        db.session.commit()
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except PolicyRewriteQuoteError as err:
        db.session.rollback()
        return _error(str(err), err.status_code)
    except StaleDataError:
        db.session.rollback()
        return database_version_conflict()
    except IntegrityError:
        db.session.rollback()
        logger.exception("Policy-rewrite Auto issue failed on a database constraint")
        return _error("The policy could not be issued because of a data conflict.", 409)

    return jsonify({
        "success": True,
        "data": _serialize_quote(quote, transaction),
    })


@api_bp.route(
    "/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>/finalize-financials",
    methods=["POST"],
)
def finalize_policy_rewrite_financials(customer_code, quote_id):
    account, user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    data = _load_payload(PolicyRewriteFinancialFinalizeSchema(), request.get_json(silent=True))
    if isinstance(data, tuple):
        return _error("Financial validation failed.", 422, details=data[1])
    quote = _quote_for_account(customer_code, quote_id, user)
    if not quote:
        return _error("Policy-rewrite quote not found.", 404)
    from app.services.auth.permissions import user_can_manage_owned

    if not user_can_manage_owned(user, "policies.confirm_financials", quote):
        return _error("You do not have permission to confirm policy financials.", 403)
    try:
        check_version(quote, data["version"])
        transaction = finalize_financials(quote, data["statement_month"])
        create_audit_log(
            db,
            operation="update",
            entity_type="policy_rewrite_transaction",
            entity_id=transaction.id,
            changes={
                "quote_id": quote.id,
                "previous_version": data["version"],
                "version": quote.version,
                "status": {"old": "pending", "new": "confirmed"},
                "statement_month": {"old": None, "new": transaction.statement_month},
                "premium": str(transaction.premium),
                "agreement_snapshot": transaction.agreement_snapshot,
                **{
                    field: str(getattr(transaction, field))
                    for field in ("gross_commission", "brokerage_amount", "branch_amount", "agent_amount")
                },
            },
            note=f"Policy-rewrite {transaction.transaction_type} financials finalized using the issued premium and saved agreements.",
        )
        db.session.commit()
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except PolicyRewriteQuoteError as err:
        db.session.rollback()
        return _error(str(err), err.status_code)
    except StaleDataError:
        return database_version_conflict()
    except IntegrityError:
        db.session.rollback()
        logger.exception("Policy-rewrite financial finalization failed on a database constraint")
        return _error("Financials could not be finalized because of a data conflict.", 409)
    return jsonify({
        "success": True,
        "data": {
            "quote_id": quote.id,
            "version": quote.version,
            "transaction": _serialize_transaction(transaction),
        },
    })
