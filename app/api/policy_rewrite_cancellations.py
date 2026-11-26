"""DEPRECATED(modernization): Legacy Flask Policy Rewrite Cancellations blueprint.

Replaced by FastAPI ``app/routers/policy_rewrite_cancellations.py`` + ``app/schemas/policy_rewrite_lifecycle.py``
(Track B, Slice B3). Unregistered from ``app/api/__init__.py``; scheduled for removal in Phase 4 cleanup.
"""

import logging

from flask import Blueprint, jsonify, request
from marshmallow import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError
from werkzeug.exceptions import HTTPException

import models
from app.extensions import db
from app.services.policy import rewrite_cancellation_service as service
from app.services.policy.rewrite_auto_quote_service import (
    PolicyRewriteQuoteError,
    financial_summary,
)
from app.utils.core.audit import create_audit_log
from app.utils.optimistic_locking import (
    VersionMismatchError, check_version, database_version_conflict, version_conflict_response,
)
from .policy_rewrite import _account_for_user, _error, _quote_for_account, _serialize_transaction
from .policy_rewrite_schemas import (
    PolicyRewriteCancellationPreviewSchema, PolicyRewriteCancellationCreateSchema,
    PolicyRewriteRestorationSchema, PolicyRewriteChangeFinalizeSchema, PolicyRewriteAdjustmentSchema,
    PolicyRewriteChangeCommandSchema, PolicyRewriteRenewalCancellationSchema,
)
from .utils import register_error_handlers

bp = Blueprint("policy_rewrite_cancellations", __name__)
register_error_handlers(bp)
logger = logging.getLogger(__name__)
BASE = "/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>/cancellations"


@bp.errorhandler(Exception)
def command_failure(error):
    db.session.rollback()
    if isinstance(error, HTTPException):
        return _error(error.description, error.code, label=error.name)
    logger.exception("Unexpected rewrite cancellation failure")
    return _error("The cancellation command failed. No business changes were saved.", 500)


def serialize_transaction(row):
    return {
        **_serialize_transaction(row), "ledger": "lifecycle",
        "cancellation_id": row.cancellation_id,
        "original_change_transaction_id": row.original_change_transaction_id,
        "renewal_transaction_id": row.renewal_transaction_id,
        "inverse_of_id": row.inverse_of_id, "adjustment_of_id": row.adjustment_of_id,
        "reason": row.reason,
    }


def serialize(cancellation):
    return {
        "id": cancellation.id, "effective_at": service.changes.local_time(cancellation.effective_at),
        "cancellation_type": cancellation.cancellation_type,
        "bound_at": service.changes.local_time(cancellation.bound_at),
        "created_at": cancellation.created_at.isoformat(),
        "created_by_user_id": cancellation.created_by_user_id,
        "reason": cancellation.reason, "contract_snapshot": cancellation.contract_snapshot,
        "affected_change_ids": cancellation.affected_change_ids,
        "invalidated_draft_ids": cancellation.invalidated_draft_ids,
        "restored_at": cancellation.restored_at.isoformat() if cancellation.restored_at else None,
        "restoration_type": cancellation.restoration_type,
        "restored_by_user_id": cancellation.restored_by_user_id,
    }


def result(quote):
    rows = models.PolicyRewriteCancellation.query.filter_by(quote_id=quote.id).order_by(
        models.PolicyRewriteCancellation.id,
    ).all()
    ledger = service.transactions(quote)
    return {
        "quote_id": quote.id, "version": quote.version,
        **service.coverage_state(quote),
        **financial_summary(
            models.PolicyRewriteTransaction.query.filter_by(quote_id=quote.id).all() + ledger,
            opening_premium_unrecorded=quote.opening_premium_unrecorded,
        ),
        "cancellations": [serialize(row) for row in rows],
        "transactions": [serialize_transaction(row) for row in ledger],
    }


@bp.route(BASE, methods=["GET"])
def list_cancellations(customer_code, quote_id):
    account, user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    quote = _quote_for_account(customer_code, quote_id, user)
    if quote is None:
        return _error("Policy not found.", 404)
    return jsonify({"success": True, "data": result(quote)})


@bp.route(BASE, methods=["POST"])
@bp.route(BASE + "/preview", methods=["POST"])
@bp.route(BASE + "/<int:cancellation_id>/restore", methods=["POST"])
@bp.route(BASE + "/transactions/<int:transaction_id>/finalize", methods=["POST"])
@bp.route(BASE + "/transactions/<int:transaction_id>/adjust", methods=["POST"])
@bp.route("/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>/renewal-cancellation", methods=["POST"])
@bp.route("/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>/renewal-cancellation/preview", methods=["POST"])
def command(customer_code, quote_id, cancellation_id=None, transaction_id=None):
    account, user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    operation = request.path.rsplit("/", 1)[-1]
    renewal = "/renewal-cancellation" in request.path
    operation = operation if operation in ("preview", "restore", "finalize", "adjust") else "cancel"
    schemas = {
        "preview": PolicyRewriteChangeCommandSchema if renewal else PolicyRewriteCancellationPreviewSchema,
        "cancel": PolicyRewriteRenewalCancellationSchema if renewal else PolicyRewriteCancellationCreateSchema,
        "restore": PolicyRewriteRestorationSchema,
        "finalize": PolicyRewriteChangeFinalizeSchema,
        "adjust": PolicyRewriteAdjustmentSchema,
    }
    try:
        data = schemas[operation]().load(request.get_json(silent=True))
    except ValidationError as error:
        return _error("Cancellation validation failed.", 422, details=error.messages)
    quote = _quote_for_account(customer_code, quote_id, user)
    if quote is None:
        return _error("Policy not found.", 404)
    from app.services.auth.permissions import user_can_manage_owned

    if operation == "finalize" and not user_can_manage_owned(user, "policies.confirm_financials", quote):
        return _error("You do not have permission to confirm cancellation financials.", 403)
    if operation in ("cancel", "restore") and data.get("financials") is not None and not user_can_manage_owned(user, "policies.confirm_financials", quote):
        return _error(
            "You do not have permission to confirm cancellation financials. Leave financials pending instead.",
            403,
        )
    if operation == "adjust" and not user_can_manage_owned(user, "policies.edit_transactions", quote):
        return _error("You do not have permission to adjust cancellation transactions.", 403)
    try:
        check_version(quote, data["version"])
        if operation == "preview":
            if renewal:
                effective, affected, snapshot, opening = service.renewal_preview(quote, user)
            else:
                effective, affected, snapshot = service.preview(quote, data, user)
            return jsonify({"success": True, "data": {
                "version": quote.version, "effective_at": service.changes.local_time(effective),
                **({"opening_transaction": _serialize_transaction(opening), "premium": float(-opening.premium)} if renewal else {}),
                "affected_change_ids": [row.id for row in affected], "contract_snapshot": snapshot,
                "financial_impacts": [{
                    "change_id": row.id,
                    "transaction": _serialize_transaction(models.PolicyRewriteTransaction.query.filter_by(
                        quote_id=quote.id, change_id=row.id, transaction_type="PCH",
                    ).one()),
                } for row in affected],
            }})
        before = result(quote)
        if operation == "cancel":
            service.cancel(quote, data, user, renewal=renewal)
        elif operation == "restore":
            cancellation = models.PolicyRewriteCancellation.query.filter_by(id=cancellation_id, quote_id=quote.id).one_or_none()
            if cancellation is None:
                raise PolicyRewriteQuoteError("Cancellation not found.", 404)
            service.restore(quote, cancellation, data, user)
        else:
            row = models.PolicyRewriteLifecycleTransaction.query.filter_by(id=transaction_id, quote_id=quote.id).one_or_none()
            if row is None:
                raise PolicyRewriteQuoteError("Lifecycle financial transaction not found.", 404)
            if operation == "finalize":
                service.finalize(quote, row, data)
            else:
                service.adjust(quote, row, data)
        after = result(quote)
        create_audit_log(
            db, operation="update", entity_type="policy_rewrite_cancellation", entity_id=quote.id,
            changes={"action": operation, "previous_version": data["version"], "version": quote.version,
                     "cancellation_type": "renewal" if renewal else "ordinary",
                     "before": before, "after": after},
            note=f"Policy-rewrite cancellation {operation}.",
        )
        db.session.commit()
        return jsonify({"success": True, "data": after}), 201 if operation in ("cancel", "adjust") else 200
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
        logger.exception("Rewrite cancellation constraint conflict")
        return _error("The command conflicts with saved lifecycle history.", 409)
