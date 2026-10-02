from datetime import date
from flask import request, jsonify
from app.extensions import db
from app.api.home_policy import home_policy_bp
from app.services.home_policy.state_service import HomePolicyStateService
import models


def _serialize_log(log):
    return {
        "id": log.id,
        "policy_id": log.policy_id,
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
    }


@home_policy_bp.route("/<int:policy_id>/changes/start", methods=["POST"])
def start_change(policy_id):
    """Return a snapshot of the current policy state — no DB writes."""
    models.Policy.query.get_or_404(policy_id)
    snapshot = HomePolicyStateService.snapshot(policy_id)
    return jsonify({"success": True, "data": snapshot})


@home_policy_bp.route("/<int:policy_id>/changes/commit", methods=["POST"])
def commit_change(policy_id):
    """Apply after_state, compute diff, persist HomePolicyChangeLog."""
    models.Policy.query.get_or_404(policy_id)
    data = request.get_json() or {}

    after_state = data.get("after_state")
    if not after_state:
        return jsonify({"success": False, "error": "after_state is required"}), 400

    effective_date_str = data.get("effective_date")
    if not effective_date_str:
        return jsonify({"success": False, "error": "effective_date is required"}), 400

    log = HomePolicyStateService.commit_change(
        policy_id=policy_id,
        after_state=after_state,
        effective_date=date.fromisoformat(effective_date_str),
        notes=data.get("notes"),
        requested_by=data.get("requested_by"),
    )
    if data.get("premium_change") is not None:
        log.premium_change = data["premium_change"]
        log.premium_type = data.get("premium_type")
        log.premium_notes = data.get("premium_notes")
        db.session.commit()
    return jsonify({"success": True, "data": _serialize_log(log)})


@home_policy_bp.route("/<int:policy_id>/changes", methods=["GET"])
def list_changes(policy_id):
    models.Policy.query.get_or_404(policy_id)
    logs = models.HomePolicyChangeLog.query.filter_by(policy_id=policy_id).order_by(
        models.HomePolicyChangeLog.effective_date.desc(), models.HomePolicyChangeLog.created_at.desc()
    ).all()
    return jsonify({"success": True, "data": [_serialize_log(l) for l in logs]})


@home_policy_bp.route("/<int:policy_id>/changes/<int:log_id>", methods=["GET"])
def get_change(policy_id, log_id):
    log = models.HomePolicyChangeLog.query.filter_by(id=log_id, policy_id=policy_id).first_or_404()
    full = _serialize_log(log)
    full["before_state"] = log.before_state
    full["after_state"] = log.after_state
    return jsonify({"success": True, "data": full})


@home_policy_bp.route("/<int:policy_id>/changes/<int:log_id>", methods=["DELETE"])
def delete_change(policy_id, log_id):
    """Undo a change: restore before_state onto the HomePolicyDetail row and remove the log."""
    log = models.HomePolicyChangeLog.query.filter_by(id=log_id, policy_id=policy_id).first_or_404()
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
    log = models.HomePolicyChangeLog.query.filter_by(id=log_id, policy_id=policy_id).first_or_404()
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
