"""DEPRECATED(modernization): Legacy Flask Policy Rewrite Administrative Corrections blueprint.

Replaced by FastAPI ``app/routers/policy_rewrite_corrections.py`` + ``app/schemas/policy_rewrite_lifecycle.py``
(Track B, Slice B3). Unregistered from ``app/api/__init__.py``; scheduled for removal in Phase 4 cleanup.
"""

import logging

from flask import Blueprint, jsonify, request
from marshmallow import ValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm.exc import StaleDataError

from app.extensions import db
from app.services.auth.permissions import user_can_manage_owned
from app.services.policy import rewrite_correction_service as service
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.utils.optimistic_locking import (
    VersionMismatchError, check_version, database_version_conflict, version_conflict_response,
)
from .policy_rewrite import _account_for_user, _error, _quote_for_account
from .policy_rewrite_schemas import (
    PolicyRewritePolicyNumberEditSchema, PolicyRewriteTransactionEditSchema,
)
from .utils import register_error_handlers

bp = Blueprint("policy_rewrite_corrections", __name__)
register_error_handlers(bp)
logger = logging.getLogger(__name__)
BASE = "/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>"


@bp.errorhandler(Exception)
def correction_failure(error):
    from werkzeug.exceptions import HTTPException

    db.session.rollback()
    if isinstance(error, HTTPException):
        return _error(error.description, error.code, label=error.name)
    logger.exception("Unexpected policy correction failure")
    return _error("The correction failed. No changes were saved.", 500)


@bp.route(BASE + "/corrections", methods=["GET"])
def correction_context(customer_code, quote_id):
    account, user = _account_for_user(customer_code)
    if account is None:
        return _error("Account not found.", 404)
    quote = _quote_for_account(customer_code, quote_id, user)
    if quote is None:
        return _error("Policy not found.", 404)
    if not (
        user_can_manage_owned(user, "policies.edit_policy_number", quote)
        or user_can_manage_owned(user, "policies.edit_transactions", quote)
    ):
        return _error("You do not have permission to view policy corrections.", 403)
    try:
        service.require_issued(quote)
        rows = service.financial_rows(quote)
        return jsonify({"success": True, "data": {
            "version": quote.version, "policy_number": quote.policy_number,
            "transactions": [
                {**service.transaction_state(row), "source": (
                    {"ledger": service.source_key(row)[0], "id": service.source_key(row)[1]}
                    if service.source_key(row) else None
                )} for row in rows
            ],
            "draft_renewals": [
                {"id": row.id, "version": row.version, "policy_number": row.policy_number,
                 "start_date": row.start_date.isoformat()}
                for row in service.draft_renewals(quote)
            ],
            "insurer_agreements": service.insurer_agreements(quote),
        }})
    except PolicyRewriteQuoteError as error:
        return _error(str(error), error.status_code)


@bp.route(BASE + "/transactions/<ledger>/<int:transaction_id>", methods=["PATCH"])
@bp.route(BASE + "/policy-number", methods=["PATCH"])
def correct_policy(customer_code, quote_id, ledger=None, transaction_id=None):
    account, user = _account_for_user(customer_code)
    if account is None:
        return _error("Account not found.", 404)
    if ledger is not None and ledger not in service.LEDGERS:
        return _error("Transaction ledger not found.", 404)
    schema = PolicyRewriteTransactionEditSchema() if ledger else PolicyRewritePolicyNumberEditSchema()
    try:
        data = schema.load(request.get_json(silent=True))
    except ValidationError as error:
        return _error("Review the correction details.", 422, details=error.messages)
    quote = _quote_for_account(customer_code, quote_id, user)
    if quote is None:
        return _error("Policy not found.", 404)
    required_permission = "policies.edit_transactions" if ledger else "policies.edit_policy_number"
    if not user_can_manage_owned(user, required_permission, quote):
        return _error("You do not have permission to perform this policy correction.", 403)
    try:
        check_version(quote, data["version"])
        if ledger:
            rows = service.edit_transaction(quote, ledger, transaction_id, data)
            result = {"transactions": [service.transaction_state(row) for row in rows]}
        else:
            rows = service.edit_policy_number(quote, data)
            result = {"policy_number": quote.policy_number, "updated_terms": [
                {"id": row.id, "version": row.version} for row in rows
            ]}
        db.session.commit()
        return jsonify({"success": True, "data": {"version": quote.version, **result}})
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
        logger.exception("Policy correction conflicted with stored data")
        return _error("The correction conflicts with stored data. Reload before retrying.", 409)
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Policy correction failed")
        return _error("The correction failed. No changes were saved.", 500)
