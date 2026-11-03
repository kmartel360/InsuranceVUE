import logging

from flask import request, jsonify, abort
from marshmallow import ValidationError
from app.extensions import db
from app.api.home_policy import home_policy_bp
from app.api.schemas import (
    ChangeLogCommitSchema, ChangeLogTransactionSchema, HomePolicyChangeBindSchema,
)
from app.api.utils import home_policy_in_scope, policy_in_scope, scoped_to
from app.auth import get_current_user
from app.services.home_policy.state_service import HomePolicyStateService
from app.services.policy.policy_lifecycle_service import (
    PolicyLifecycleError, PolicyLifecycleService,
)
from app.utils.optimistic_locking import (
    VersionMismatchError, check_version, database_version_conflict,
    version_conflict_response,
)
from sqlalchemy.orm.exc import StaleDataError
import models

_commit_schema      = ChangeLogCommitSchema()
_transaction_schema = ChangeLogTransactionSchema()
_bind_schema        = HomePolicyChangeBindSchema()
logger = logging.getLogger(__name__)


def _serialize_log(log):
    return {
        "id": log.id,
        "home_policy_id": log.home_policy_id,
        "effective_date": log.effective_date.isoformat() if log.effective_date else None,
        "change_summary": log.change_summary or [],
        "notes": log.notes,
        "requested_by": log.requested_by,
        "premium_change": float(log.premium_change) if log.premium_change is not None else None,
        "premium_type": log.premium_type,
        "premium_notes": log.premium_notes,
        "change_document_id": log.change_document_id,
        "linked_policy_event_id": log.linked_policy_event_id,
        "created_at": log.created_at.isoformat() if log.created_at else None,
        "document_generation_error": getattr(log, "document_generation_error", None),
    }


@home_policy_bp.route("/<int:policy_id>/changes/start", methods=["POST"])
@scoped_to(models.HomePolicy, home_policy_in_scope, param='policy_id', target='policy')
def start_change(policy):
    """Return a snapshot of the current policy state — no DB writes."""
    snapshot = HomePolicyStateService.snapshot(policy.id)
    return jsonify({"success": True, "data": snapshot})


@home_policy_bp.route("/<int:policy_id>/changes/commit", methods=["POST"])
@scoped_to(models.HomePolicy, home_policy_in_scope, param='policy_id', target='policy')
def commit_change(policy):
    """Apply after_state, compute diff, persist HomePolicyChangeLog, optionally generate letter."""
    policy_id = policy.id
    try:
        data = _commit_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422

    log = HomePolicyStateService.commit_change(
        home_policy_id=policy_id,
        after_state=data["after_state"],
        effective_date=data["effective_date"],
        notes=data["notes"],
        requested_by=data["requested_by"],
        generate_document=data["generate_document"],
        premium_change=data["premium_change"],
        premium_type=data["premium_type"],
        premium_notes=data["premium_notes"],
    )
    return jsonify({"success": True, "data": _serialize_log(log)})


@home_policy_bp.route("/<int:policy_id>/changes/bind", methods=["POST"])
@scoped_to(models.HomePolicy, home_policy_in_scope, param='policy_id', target='policy')
def bind_change(policy):
    """Apply a Home coverage change, create its Policy transaction, and link both atomically."""
    try:
        command = _bind_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422

    term = db.session.get(models.PolicyTerm, policy.linked_policy_id)
    if term is None or not policy_in_scope(get_current_user(), term):
        abort(404)
    if term.home_policy_id != policy.id:
        return jsonify({
            "success": False,
            "error": "Policy linkage changed",
            "message": "Reload the Home policy before binding this change.",
        }), 409

    change = command["change"]
    action = command["policy_action"]
    try:
        from app.services.policy import history_service
        history_service.lock_term(term)
        check_version(term, action["version"])
        from app.services.member_service import touch_policy_term
        touch_policy_term(term)
        log = HomePolicyStateService.stage_change(
            home_policy_id=policy.id,
            after_state=change["after_state"],
            effective_date=change["effective_date"],
            notes=change["notes"],
            requested_by=change["requested_by"],
            premium_change=change["premium_change"],
            premium_type=change["premium_type"],
            premium_notes=change["premium_notes"],
        )
        _, event = PolicyLifecycleService.perform_action(term, action, get_current_user())
        log.linked_policy_event_id = event.id
        db.session.commit()
    except ValidationError as err:
        db.session.rollback()
        return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except PolicyLifecycleError as err:
        db.session.rollback()
        return jsonify({"success": False, "error": str(err)}), err.status_code
    except StaleDataError:
        db.session.rollback()
        return database_version_conflict()
    except ValueError as err:
        db.session.rollback()
        return jsonify({"success": False, "error": str(err)}), 400
    except Exception:
        db.session.rollback()
        logger.exception("Atomic Home policy change bind failed")
        return jsonify({
            "success": False,
            "error": "Change bind failed",
            "message": "No coverage or policy changes were saved.",
        }), 500

    if change["generate_document"] and log.change_summary:
        HomePolicyStateService.generate_change_document(log)
    return jsonify({"success": True, "data": _serialize_log(log)})


@home_policy_bp.route("/<int:policy_id>/changes", methods=["GET"])
@scoped_to(models.HomePolicy, home_policy_in_scope, param='policy_id', target='policy')
def list_changes(policy):
    logs = models.HomePolicyChangeLog.query.filter_by(home_policy_id=policy.id).order_by(
        models.HomePolicyChangeLog.effective_date.desc(), models.HomePolicyChangeLog.created_at.desc()
    ).all()
    return jsonify({"success": True, "data": [_serialize_log(l) for l in logs]})


def _get_scoped_home_policy(policy_id):
    """Load a HomePolicy by id, aborting 404 if it doesn't exist or isn't in the
    current user's RBAC scope. Used by the two-key (policy_id + log_id) routes
    below, which can't use the single-param @scoped_to decorator."""
    policy = models.HomePolicy.query.get_or_404(policy_id)
    if not home_policy_in_scope(get_current_user(), policy):
        abort(404)
    return policy


@home_policy_bp.route("/<int:policy_id>/changes/<int:log_id>", methods=["GET"])
def get_change(policy_id, log_id):
    _get_scoped_home_policy(policy_id)
    log = models.HomePolicyChangeLog.query.filter_by(id=log_id, home_policy_id=policy_id).first_or_404()
    full = _serialize_log(log)
    full["before_state"] = log.before_state
    full["after_state"] = log.after_state
    return jsonify({"success": True, "data": full})


@home_policy_bp.route("/<int:policy_id>/changes/<int:log_id>", methods=["DELETE"])
def delete_change(policy_id, log_id):
    """Undo a change: restore before_state onto the HomePolicyDetail row and remove the log."""
    _get_scoped_home_policy(policy_id)
    log = models.HomePolicyChangeLog.query.filter_by(id=log_id, home_policy_id=policy_id).first_or_404()
    if log.linked_policy_event_id is not None:
        return jsonify({"success": False, "error": "Cannot delete a bound change log. Delete the linked policy event instead."}), 409
    # Reversing a non-latest log would clobber whatever a newer log did on top of it.
    if not HomePolicyStateService.is_latest_change_log(log_id):
        return jsonify({"success": False, "error": "Only the most recent change can be undone — undo newer changes first."}), 409
    HomePolicyStateService.undo_change_log(log_id)
    db.session.commit()
    return jsonify({"success": True})


@home_policy_bp.route("/<int:policy_id>/changes/<int:log_id>/financials", methods=["PATCH"])
def patch_change_financials(policy_id, log_id):
    """Update financial or linkage fields on an existing change log entry."""
    _get_scoped_home_policy(policy_id)
    log = models.HomePolicyChangeLog.query.filter_by(id=log_id, home_policy_id=policy_id).first_or_404()
    data = request.get_json() or {}
    if "premium_change" in data:
        log.premium_change = data["premium_change"]
    if "premium_type" in data:
        log.premium_type = data["premium_type"]
    if "premium_notes" in data:
        log.premium_notes = data["premium_notes"]
    if "linked_policy_event_id" in data:
        log.linked_policy_event_id = data["linked_policy_event_id"]
    db.session.commit()
    return jsonify({"success": True, "data": _serialize_log(log)})


@home_policy_bp.route("/<int:policy_id>/transactions", methods=["POST"])
@scoped_to(models.HomePolicy, home_policy_in_scope, param='policy_id', target='policy')
def record_transaction(policy):
    """Create a financial-only log entry with no structural change."""
    policy_id = policy.id
    try:
        data = _transaction_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422

    log = models.HomePolicyChangeLog(
        home_policy_id=policy_id,
        effective_date=data["effective_date"],
        before_state=None,
        after_state=None,
        change_summary=[],
        notes=data["notes"],
        requested_by=data["requested_by"],
        premium_change=data["premium_change"],
        premium_type=data["premium_type"],
        premium_notes=data["premium_notes"],
    )
    db.session.add(log)
    db.session.commit()
    return jsonify({"success": True, "data": _serialize_log(log)}), 201
