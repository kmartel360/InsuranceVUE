"""API for Auto quotes stored in the isolated policy-rewrite workflow."""

import logging
from datetime import date, datetime, timezone
from decimal import Decimal

from flask import jsonify, request
from marshmallow import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

import models
from app.auth import get_current_user
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import (
    PolicyRewriteQuoteError,
    commission_amounts,
    require_new_quote_rollout,
    resolve_commission_basis,
    snapshot_auto_drivers,
    snapshot_named_insureds,
    validate_auto_contract,
)
from app.utils.core.audit import create_audit_log
from app.utils.optimistic_locking import (
    VersionMismatchError,
    check_version,
    database_version_conflict,
    version_conflict_response,
)
from . import api_bp
from .schemas import PolicyRewriteAutoQuoteInputSchema, PolicyRewriteAutoQuoteUpdateSchema
from .utils import account_in_scope


logger = logging.getLogger(__name__)
_create_schema = PolicyRewriteAutoQuoteInputSchema()
_update_schema = PolicyRewriteAutoQuoteUpdateSchema()


def _error(message, status, *, label="Policy rewrite request failed", details=None):
    payload = {"success": False, "error": label, "message": message}
    if details is not None:
        payload["details"] = details
    return jsonify(payload), status


def _serialize_quote(quote, transaction=None):
    return {
        "id": quote.id,
        "version": quote.version,
        "client_customer_code": quote.client_customer_code,
        "status": quote.status,
        "policy_number": quote.policy_number,
        "insurance_company_id": quote.insurance_company_id,
        "insurance_company_name": quote.commission_basis["company"]["name"],
        "line_of_business_id": quote.line_of_business_id,
        "line_of_business_name": quote.commission_basis["line_of_business"]["name"],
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
        "billing_type": quote.billing_type,
        "named_insureds": quote.named_insureds,
        "auto_contract": quote.auto_contract,
        "policy_information": quote.policy_information,
        "commission_basis": quote.commission_basis,
        "notes": quote.notes,
        "issued_at": quote.issued_at.isoformat() if quote.issued_at else None,
        "created_at": quote.created_at.isoformat() if quote.created_at else None,
        "updated_at": quote.updated_at.isoformat() if quote.updated_at else None,
        "transaction": (
            {
                "id": transaction.id,
                "transaction_type": transaction.transaction_type,
                "effective_date": transaction.effective_date.isoformat(),
                "premium": float(transaction.premium),
                "statement_month": transaction.statement_month,
                "status": transaction.status,
                "gross_commission": (
                    float(transaction.gross_commission)
                    if transaction.gross_commission is not None else None
                ),
                "brokerage_amount": (
                    float(transaction.brokerage_amount)
                    if transaction.brokerage_amount is not None else None
                ),
                "branch_amount": (
                    float(transaction.branch_amount)
                    if transaction.branch_amount is not None else None
                ),
                "agent_amount": (
                    float(transaction.agent_amount)
                    if transaction.agent_amount is not None else None
                ),
            }
            if transaction else None
        ),
    }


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


def _prepare_quote_data(account, data, user_id):
    company = models.InsuranceCompany.query.filter_by(
        id=data["insurance_company_id"]
    ).one_or_none()
    if not company:
        raise PolicyRewriteQuoteError("Select an active insurance company.")
    basis, company_agreement, brokerage_agreement, user_agreement = resolve_commission_basis(
        account,
        data["insurance_company_id"],
        data["line_of_business_id"],
        data["commission_agreement_id"],
        data["start_date"],
    )
    named_insureds = snapshot_named_insureds(account, data["named_insured_ids"])
    validate_auto_contract(account, named_insureds, data["auto_contract"])
    auto_contract = snapshot_auto_drivers(account, data["auto_contract"])
    result = {
        "insurance_company_id": company.id,
        "line_of_business_id": data["line_of_business_id"],
        "commission_agreement_id": company_agreement.id,
        "brokerage_branch_agreement_id": brokerage_agreement.id,
        "user_commission_agreement_id": user_agreement.id,
        "brokerage_id": account.brokerage_id,
        "branch_id": account.branch_id,
        "writing_user_id": account.writing_user_id,
        "start_date": data["start_date"],
        "expiry_date": data["expiry_date"],
        "policy_number": data["policy_number"],
        "premium": data["premium"],
        "statement_month": data["statement_month"],
        "billing_type": data["billing_type"],
        "named_insureds": named_insureds,
        "auto_contract": _json_safe(auto_contract),
        "commission_basis": basis,
        "notes": data["notes"],
        "created_by_user_id": user_id,
    }
    if "policy_information" in data:
        result["policy_information"] = data["policy_information"]
    return result


def _json_safe(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    return value


def _contract_snapshot(quote):
    information = quote.policy_information or {}
    address_fields = ("address1", "address2", "city", "province", "postal_code")
    mailing = {
        field: (
            getattr(quote.account, field)
            if information.get("mailing_same_as_account", True)
            else information.get(f"mailing_{field}")
        )
        for field in address_fields
    }
    risk = (
        dict(mailing)
        if information.get("risk_same_as_mailing", True)
        else {field: information.get(f"risk_{field}") for field in address_fields}
    )
    return {
        "quote_id": quote.id,
        "policy_number": quote.policy_number,
        "insurance_company_id": quote.insurance_company_id,
        "line_of_business_id": quote.line_of_business_id,
        "start_date": quote.start_date.isoformat(),
        "expiry_date": quote.expiry_date.isoformat(),
        "premium": str(quote.premium) if quote.premium is not None else None,
        "statement_month": quote.statement_month,
        "billing_type": quote.billing_type,
        "named_insureds": quote.named_insureds,
        "auto_contract": quote.auto_contract,
        "policy_information": information,
        "resolved_addresses": {"mailing": mailing, "risk": risk},
        "commission_basis": quote.commission_basis,
    }


@api_bp.route(
    "/accounts/<customer_code>/policy-rewrite/auto-options",
    methods=["GET"],
)
def get_policy_rewrite_auto_quote_options(customer_code):
    account, _user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    try:
        start_date = date.fromisoformat(request.args.get("start_date", ""))
    except ValueError:
        return _error("A valid start_date in YYYY-MM-DD format is required.", 422)

    lines = models.LineOfBusiness.query.filter_by(
        coverage_type="auto", is_active=True
    ).order_by(models.LineOfBusiness.name).all()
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
            "auto_lines_of_business": [
                {"id": line.id, "name": line.name} for line in lines
            ],
        },
    })


@api_bp.route(
    "/accounts/<customer_code>/policy-rewrite/auto-quotes",
    methods=["GET"],
)
def list_policy_rewrite_auto_quotes(customer_code):
    account, _user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    quotes = (
        models.PolicyRewriteQuote.query.filter_by(client_customer_code=customer_code)
        .order_by(models.PolicyRewriteQuote.updated_at.desc(), models.PolicyRewriteQuote.id.desc())
        .all()
    )
    transactions = {
        row.quote_id: row
        for row in models.PolicyRewriteTransaction.query.filter(
            models.PolicyRewriteTransaction.quote_id.in_([quote.id for quote in quotes])
        ).all()
    } if quotes else {}
    return jsonify({
        "success": True,
        "data": [_serialize_quote(quote, transactions.get(quote.id)) for quote in quotes],
    })


@api_bp.route(
    "/accounts/<customer_code>/policy-rewrite/auto-quotes",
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
            note="Policy-rewrite Auto quote created.",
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
    "/accounts/<customer_code>/policy-rewrite/auto-quotes/<int:quote_id>",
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
    transaction = models.PolicyRewriteTransaction.query.filter_by(
        quote_id=quote.id
    ).one_or_none()
    return jsonify({"success": True, "data": _serialize_quote(quote, transaction)})


@api_bp.route(
    "/accounts/<customer_code>/policy-rewrite/auto-quotes/<int:quote_id>",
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
        quote_data = _prepare_quote_data(account, data, user.id)
        quote_data.pop("created_by_user_id")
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
    "/accounts/<customer_code>/policy-rewrite/auto-quotes/<int:quote_id>/review",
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
        validate_auto_contract(
            account, quote.named_insureds, quote.auto_contract, for_review=True
        )
        revision = models.PolicyRewriteRevision.query.filter_by(
            quote_id=quote.id,
            quote_version=quote.version,
            revision_type="review",
        ).one_or_none()
        if not revision:
            revision = models.PolicyRewriteRevision(
                quote_id=quote.id,
                quote_version=quote.version,
                revision_type="review",
                contract_snapshot=_contract_snapshot(quote),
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
    "/accounts/<customer_code>/policy-rewrite/auto-quotes/<int:quote_id>/issue",
    methods=["POST"],
)
def issue_policy_rewrite_auto_quote(customer_code, quote_id):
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
            return _error("This quote has already been issued.", 409)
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
        ).first()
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

        transaction = models.PolicyRewriteTransaction(
            quote_id=quote.id,
            transaction_type="NBS",
            effective_date=quote.start_date,
            premium=quote.premium,
            statement_month=quote.statement_month,
            status="confirmed" if quote.statement_month else "pending",
            agreement_snapshot=quote.commission_basis,
        )
        if quote.statement_month:
            (
                transaction.gross_commission,
                transaction.brokerage_amount,
                transaction.branch_amount,
                transaction.agent_amount,
            ) = commission_amounts(quote.premium, quote.commission_basis)
        revision = models.PolicyRewriteRevision(
            quote_id=quote.id,
            quote_version=quote.version,
            revision_type="issue",
            contract_snapshot=review.contract_snapshot,
            created_by_user_id=user.id,
        )
        quote.status = "issued"
        quote.issued_at = datetime.now(timezone.utc).replace(tzinfo=None)
        quote.issued_by_user_id = user.id
        db.session.add_all([transaction, revision])
        db.session.flush()
        create_audit_log(
            db,
            operation="create",
            entity_type="policy_rewrite_transaction",
            entity_id=transaction.id,
            changes={
                "quote_id": quote.id,
                "transaction_type": "NBS",
                "premium": str(quote.premium),
                "statement_month": quote.statement_month,
                "status": transaction.status,
            },
            note="Policy-rewrite Auto policy issued.",
        )
        db.session.commit()
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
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
