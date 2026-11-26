"""DEPRECATED(modernization): Legacy Flask Policy Rewrite Renewals & Pipeline blueprint.

Replaced by FastAPI ``app/routers/policy_rewrite_renewals.py`` + ``app/schemas/policy_rewrite_lifecycle.py``
(Track B, Slice B3). Unregistered from ``app/api/__init__.py``; scheduled for removal in Phase 4 cleanup.
"""

import logging

from flask import Blueprint, jsonify, request
from marshmallow import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

import models
from app.auth import get_current_user
from app.extensions import db
from app.services.policy import rewrite_renewal_service as service
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.utils.core.audit import create_audit_log
from app.utils.optimistic_locking import (
    VersionMismatchError, check_version, database_version_conflict, version_conflict_response,
)
from app.services.policy import rewrite_renewal_pipeline_service as pipeline
from .policy_rewrite import _account_for_user, _quote_for_account, _error, _serialize_quote, _serialize_transaction
from .policy_rewrite_schemas import PolicyRewriteRenewalCreateSchema, PolicyRewriteRenewalOptionsSchema, PolicyRewriteRenewalIssueSchema
from .policy_rewrite_renewal_pipeline_schemas import (
    RewriteRenewalPipelineQuerySchema,
    RewriteRenewalPipelineStatusSchema,
)
from .utils import register_error_handlers

bp = Blueprint("policy_rewrite_renewals", __name__)
register_error_handlers(bp)
logger = logging.getLogger(__name__)
BASE = "/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>/renewals"
PIPELINE = "/policy-rewrite/renewals"


@bp.route(BASE + "/options", methods=["GET"])
def renewal_options(customer_code, quote_id):
    account, user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    quote = _quote_for_account(customer_code, quote_id, user)
    if quote is None:
        return _error("Policy not found.", 404)
    try:
        data = PolicyRewriteRenewalOptionsSchema().load(request.args.to_dict())
        service.require_predecessor(quote)
        agreements, selected_agreement_id = service.agreement_options(quote, account)
        available_from = service.issuance_available_from(quote.expiry_date)
        return jsonify({"success": True, "data": {
            "start_date": quote.expiry_date.isoformat(), "policy_number": quote.policy_number,
            "version": quote.version, "insurer_agreement_date": quote.expiry_date.isoformat(), "agreements": agreements,
            "selected_agreement_id": selected_agreement_id,
            "issuance_available_from": available_from.isoformat(),
            "can_issue": service.datetime.now(service.changes.TORONTO).date() >= available_from,
        }})
    except ValidationError as error:
        return _error("Renewal options validation failed.", 422, details=error.messages)
    except PolicyRewriteQuoteError as error:
        return _error(str(error), error.status_code)


@bp.route(BASE, methods=["GET"])
def list_renewals(customer_code, quote_id):
    account, user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    quote = _quote_for_account(customer_code, quote_id, user)
    if quote is None:
        return _error("Policy not found.", 404)
    rows = models.PolicyRewriteQuote.query.filter_by(
        renewal_of_id=quote.id, client_customer_code=customer_code,
    ).order_by(models.PolicyRewriteQuote.id).all()
    return jsonify({"success": True, "data": {"version": quote.version, "renewals": [
        {**_serialize_quote(row),
         "source_stale": row.status == "quote" and row.renewal_source_snapshot != service.source_contract(quote)}
        for row in rows
    ]}})


@bp.route(BASE, methods=["POST"])
@bp.route(BASE + "/issue", methods=["POST"])
def create_renewal(customer_code, quote_id):
    account, user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    try:
        direct_issue = request.path.endswith("/issue")
        schema = PolicyRewriteRenewalIssueSchema if direct_issue else PolicyRewriteRenewalCreateSchema
        data = schema().load(request.get_json(silent=True))
    except ValidationError as error:
        return _error("Renewal validation failed.", 422, details=error.messages)
    quote = _quote_for_account(customer_code, quote_id, user)
    if quote is None:
        return _error("Policy not found.", 404)
    if direct_issue and data.get("financials") is not None:
        from app.services.auth.permissions import user_can_manage_owned

        if not user_can_manage_owned(user, "policies.confirm_financials", quote):
            return _error(
                "You do not have permission to confirm renewal financials. Leave financials pending instead.",
                403,
            )
    try:
        check_version(quote, data["version"])
        if direct_issue:
            renewal, transaction = service.renew_and_issue(quote, account, data, user)
        else:
            renewal = service.create(quote, account, data, user)
            transaction = None
        create_audit_log(
            db, operation="create", entity_type="policy_rewrite_renewal", entity_id=renewal.id,
            changes={"renewal_of_id": quote.id, "previous_version": data["version"], "version": quote.version,
                     "insurer_issued_at": renewal.insurer_issued_at.isoformat() if renewal.insurer_issued_at else None,
                     "start_date": renewal.start_date.isoformat(), "commission_basis": renewal.commission_basis,
                     "status": renewal.status, "transaction": _serialize_transaction(transaction)},
            note="Policy renewed and issued atomically; predecessor coverage unchanged." if direct_issue else "Insurer-issued renewal draft recorded; predecessor coverage unchanged.",
        )
        response = jsonify({"success": True, "data": {
            "version": quote.version, "renewal": _serialize_quote(renewal, transaction),
        }})
        db.session.commit()
        return response, 201
    except VersionMismatchError as error:
        db.session.rollback()
        return version_conflict_response(error)
    except PolicyRewriteQuoteError as error:
        db.session.rollback()
        return _error(str(error), error.status_code)
    except StaleDataError:
        db.session.rollback()
        return database_version_conflict()
    except IntegrityError:
        db.session.rollback()
        logger.exception("Renewal creation constraint conflict")
        return _error("The renewal conflicts with saved policy history.", 409)
    except Exception:
        db.session.rollback()
        logger.exception("Unexpected renewal creation failure")
        return _error("Renewal preparation failed. No business changes were saved.", 500)


@bp.route(PIPELINE, methods=["GET"])
def list_pipeline_renewals():
    from app.validation import DomainValidationError, validate_payload

    user = get_current_user()
    if user is None:
        return _error("Authentication required.", 401)
    try:
        data = validate_payload(RewriteRenewalPipelineQuerySchema, request.args.to_dict())
    except DomainValidationError as error:
        return _error("Renewal pipeline query validation failed.", 422, details=error.details)
    result = pipeline.list_expiring_terms(
        user.id,
        month=data.month,
        window=data.window,
    )
    return jsonify({"success": True, "data": result})


@bp.route(PIPELINE + "/<int:quote_id>/status", methods=["PATCH"])
def update_pipeline_status(quote_id):
    from app.validation import DomainValidationError, validate_payload

    user = get_current_user()
    if user is None:
        return _error("Authentication required.", 401)
    try:
        data = validate_payload(
            RewriteRenewalPipelineStatusSchema,
            request.get_json(silent=True) or {},
        )
    except DomainValidationError as error:
        return _error("Renewal pipeline status validation failed.", 422, details=error.details)

    quote = models.PolicyRewriteQuote.query.filter_by(
        id=quote_id,
        writing_user_id=user.id,
        status="issued",
    ).with_for_update().one_or_none()
    if quote is None:
        return _error("Rewrite policy not found.", 404)

    try:
        check_version(quote, data.version)
        previous_status = quote.renewal_status
        changed = pipeline.set_pipeline_status(quote, data.renewal_status)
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
        db.session.commit()
        return jsonify({"success": True, "data": {
            "id": quote.id,
            "version": quote.version,
            "renewal_status": quote.renewal_status,
        }})
    except VersionMismatchError as error:
        db.session.rollback()
        return version_conflict_response(error)
    except StaleDataError:
        db.session.rollback()
        return database_version_conflict()
    except Exception:
        db.session.rollback()
        logger.exception("Rewrite renewal pipeline status update failed")
        return _error("Renewal pipeline status could not be saved.", 500)
