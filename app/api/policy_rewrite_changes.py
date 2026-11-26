"""DEPRECATED(modernization): Legacy Flask Policy Rewrite Changes blueprint.

Replaced by FastAPI ``app/routers/policy_rewrite_changes.py`` + ``app/schemas/policy_rewrite_lifecycle.py``
(Track B, Slice B3). Unregistered from ``app/api/__init__.py``; scheduled for removal in Phase 4 cleanup.
"""

import logging
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from marshmallow import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

import models
from app.extensions import db
from app.services.policy import rewrite_change_service as service
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError, financial_summary
from app.services.policy.rewrite_documents import auto_generation
from app.utils.core.audit import create_audit_log
from app.utils.optimistic_locking import (
    VersionMismatchError, check_version, database_version_conflict, version_conflict_response,
)
from .policy_rewrite import _account_for_user, _quote_for_account, _error, _serialize_transaction
from .policy_rewrite_schemas import (
    PolicyRewriteChangeCommandSchema, PolicyRewriteChangeStartSchema,
    PolicyRewriteChangeUpdateSchema, PolicyRewriteChangeIssueSchema,
    PolicyRewriteChangeFinalizeSchema, PolicyRewriteChangeReverseSchema,
)
from .utils import register_error_handlers

bp = Blueprint("policy_rewrite_changes", __name__)
register_error_handlers(bp)
logger = logging.getLogger(__name__)
BASE = "/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>/changes"


@bp.errorhandler(Exception)
def command_failure(error):
    from werkzeug.exceptions import HTTPException

    db.session.rollback()
    if isinstance(error, HTTPException):
        return _error(error.description, error.code, label=error.name)
    logger.exception("Unexpected policy change failure")
    return _error("The policy change failed. No business changes were saved.", 500)


def _serialize_change(change, quote):
    from app.services.policy import rewrite_cancellation_service as cancellations

    active_cancellation = cancellations.active_cancellation(quote)
    invalidated = any(
        change.id in row.invalidated_draft_ids
        for row in models.PolicyRewriteCancellation.query.filter_by(quote_id=quote.id).all()
    )
    review = models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote.id, change_id=change.id, quote_version=quote.version,
        revision_type="change_review",
    ).one_or_none()
    transactions = models.PolicyRewriteTransaction.query.filter_by(
        quote_id=quote.id, change_id=change.id,
    ).order_by(models.PolicyRewriteTransaction.id).all()
    return {
        "id": change.id, "status": change.status, "source_change_id": change.source_change_id,
        "effective_at": service.local_time(change.effective_at),
        "premium": float(change.premium) if change.premium is not None else None,
        "notes": change.notes, "contract_snapshot": change.contract_snapshot,
        "created_at": change.created_at.isoformat(),
        "issued_at": change.issued_at.isoformat() if change.issued_at else None,
        "bound_at": service.local_time(change.bound_at),
        "reversed_at": change.reversed_at.isoformat() if change.reversed_at else None,
        "reviewed": review is not None,
        "invalidated_by_cancellation": invalidated,
        "superseded_by_cancellation_id": (
            active_cancellation.id
            if active_cancellation and change.id in active_cancellation.affected_change_ids else None
        ),
        "transactions": [{**_serialize_transaction(row), "reversal_of_id": row.reversal_of_id} for row in transactions],
    }


@bp.route(BASE, methods=["GET"])
def list_changes(customer_code, quote_id):
    account, _user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    quote = models.PolicyRewriteQuote.query.filter_by(id=quote_id, client_customer_code=customer_code).one_or_none()
    if quote is None:
        return _error("Policy not found.", 404)
    if quote.status != "issued":
        return _error("Issue this policy before starting policy changes.", 409)
    changes = models.PolicyRewriteChange.query.filter_by(quote_id=quote.id).order_by(
        models.PolicyRewriteChange.effective_at.desc(), models.PolicyRewriteChange.id.desc(),
    ).all()
    try:
        tip = service.active_tip(quote)
        now = datetime.now(timezone.utc)
        applicable = service.active_changes(quote).filter(models.PolicyRewriteChange.effective_at <= now).first()
        latest = service.issued_snapshot(quote, tip)
        current = service.issued_snapshot(quote, applicable)
    except PolicyRewriteQuoteError as err:
        return _error(str(err), err.status_code)
    from app.services.policy import rewrite_cancellation_service as cancellation_service

    transactions = models.PolicyRewriteTransaction.query.filter_by(quote_id=quote.id).all() + cancellation_service.transactions(quote)
    summary = financial_summary(transactions)
    return jsonify({"success": True, "data": {
        "quote_id": quote.id, "version": quote.version,
        "latest_change_id": tip.id if tip else None,
        "latest_contract": latest, "applicable_contract": current,
        "opening_contract": service.issued_snapshot(quote),
        "as_of": now.isoformat(),
        **cancellation_service.coverage_state(quote, now),
        **summary,
        "changes": [_serialize_change(row, quote) for row in changes],
    }})


@bp.route(BASE, methods=["POST"])
@bp.route(BASE + "/<int:change_id>", methods=["PUT"])
@bp.route(BASE + "/<int:change_id>/<action>", methods=["POST"])
def command(customer_code, quote_id, change_id=None, action=None):
    account, user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    operation = action or ("update" if change_id else "start")
    if action is not None and action not in ("review", "issue", "reverse", "withdraw"):
        return _error("Policy change command not found.", 404)
    schemas = {
        "start": PolicyRewriteChangeStartSchema,
        "update": PolicyRewriteChangeUpdateSchema,
        "review": PolicyRewriteChangeCommandSchema,
        "issue": PolicyRewriteChangeIssueSchema,
        "reverse": PolicyRewriteChangeReverseSchema,
        "withdraw": PolicyRewriteChangeCommandSchema,
    }
    if operation not in schemas:
        return _error("Policy change command not found.", 404)
    try:
        data = schemas[operation]().load(request.get_json(silent=True))
    except ValidationError as err:
        return _error("Policy change validation failed.", 422, details=err.messages)
    quote = _quote_for_account(customer_code, quote_id, user)
    if quote is None:
        return _error("Policy not found.", 404)
    if operation in ("issue", "reverse") and data.get("financials") is not None:
        from app.services.auth.permissions import user_can_manage_owned

        if not user_can_manage_owned(user, "policies.confirm_financials", quote):
            return _error(
                "You do not have permission to confirm change financials. Leave financials pending instead.",
                403,
            )
    try:
        check_version(quote, data["version"])
        change = models.PolicyRewriteChange.query.filter_by(id=change_id, quote_id=quote.id).one_or_none() if change_id else None
        if change_id and change is None:
            db.session.rollback()
            return _error("Policy change not found.", 404)
        transaction = None
        if operation == "start":
            change = service.start_change(quote, data["effective_at"], user)
        elif operation == "update":
            service.update_change(quote, change, data, account, user)
        elif operation == "review":
            service.review_change(quote, change, account, user)
        elif operation == "issue":
            transaction = service.issue_change(quote, change, data, user)
        elif operation == "withdraw":
            service.withdraw_change(quote, change)
        else:
            transaction = service.reverse_change(quote, change, data)
        db.session.flush()
        create_audit_log(
            db, operation="update", entity_type="policy_rewrite_change", entity_id=change.id,
            changes={
                "action": operation, "quote_id": quote.id, "previous_version": data["version"],
                "version": quote.version, "effective_at": service.local_time(change.effective_at),
                "source_change_id": change.source_change_id, "status": change.status,
                "transaction": _serialize_transaction(transaction),
            },
            note=f"Policy-rewrite Auto change {operation}.",
        )
        db.session.commit()
        payload = {"version": quote.version, "change": _serialize_change(change, quote)}
        # The change is committed, so letters are generated afterwards and can never undo it.
        if operation == "issue" and data["generate_change_letter"]:
            payload["documents"] = auto_generation.generate_change_letters(quote, change)
        return jsonify({"success": True, "data": payload}), 201 if operation == "start" else 200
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
        logger.exception("Policy change command failed on a database constraint")
        return _error("The policy change could not be saved because of a data conflict.", 409)


@bp.route(BASE + "/transactions/<int:transaction_id>/finalize", methods=["POST"])
def finalize_change_financials(customer_code, quote_id, transaction_id):
    account, user = _account_for_user(customer_code)
    if not account:
        return _error("Account not found.", 404)
    try:
        data = PolicyRewriteChangeFinalizeSchema().load(request.get_json(silent=True))
    except ValidationError as err:
        return _error("Financial validation failed.", 422, details=err.messages)
    quote = _quote_for_account(customer_code, quote_id, user)
    if quote is None:
        return _error("Policy not found.", 404)
    from app.services.auth.permissions import user_can_manage_owned

    if not user_can_manage_owned(user, "policies.confirm_financials", quote):
        return _error("You do not have permission to confirm change financials.", 403)
    transaction = models.PolicyRewriteTransaction.query.filter(
        models.PolicyRewriteTransaction.id == transaction_id,
        models.PolicyRewriteTransaction.quote_id == quote.id,
        models.PolicyRewriteTransaction.transaction_type.in_(["PCH", "PCH_REV"]),
    ).one_or_none()
    if transaction is None:
        return _error("Change transaction not found.", 404)
    try:
        check_version(quote, data["version"])
        before = _serialize_transaction(transaction)
        service.finalize_change_transaction(quote, transaction, data)
        create_audit_log(
            db, operation="update", entity_type="policy_rewrite_transaction", entity_id=transaction.id,
            changes={"quote_id": quote.id, "previous_version": data["version"], "version": quote.version,
                     "before": before, "after": _serialize_transaction(transaction),
                     "agreement_snapshot": transaction.agreement_snapshot},
            note="Policy-rewrite change financials finalized.",
        )
        db.session.commit()
        return jsonify({"success": True, "data": {"version": quote.version, "transaction": _serialize_transaction(transaction)}})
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
        logger.exception("Change financial finalization failed on a database constraint")
        return _error("The financials could not be finalized because of a data conflict.", 409)
