from datetime import date, datetime
from flask import request, jsonify
from marshmallow import ValidationError
from app.extensions import db
from app.api.auto_policy import auto_policy_bp
from app.api.schemas import ChangeLogCommitSchema, ChangeLogTransactionSchema
from app.services.auto_policy.state_service import AutoPolicyStateService
import models

_commit_schema      = ChangeLogCommitSchema()
_transaction_schema = ChangeLogTransactionSchema()


def _serialize_log(log):
    return {
        "id": log.id,
        "auto_policy_id": log.auto_policy_id,
        "effective_date": log.effective_date.isoformat() if log.effective_date else None,
        "change_types": log.change_types or [],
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


@auto_policy_bp.route("/<int:policy_id>/changes/start", methods=["POST"])
def start_change(policy_id):
    """Return a snapshot of the current policy state — no DB writes."""
    models.AutoPolicy.query.get_or_404(policy_id)
    snapshot = AutoPolicyStateService.snapshot(policy_id)
    return jsonify({"success": True, "data": snapshot})


@auto_policy_bp.route("/<int:policy_id>/changes/commit", methods=["POST"])
def commit_change(policy_id):
    """Apply after_state, compute diff, persist AutoChangeLog, optionally generate letter."""
    models.AutoPolicy.query.get_or_404(policy_id)
    try:
        data = _commit_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422

    try:
        log = AutoPolicyStateService.commit_change(
            policy_id=policy_id,
            after_state=data["after_state"],
            effective_date=data["effective_date"],
            notes=data["notes"],
            requested_by=data["requested_by"],
            generate_document=data["generate_document"],
        )
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"success": False, "error": str(exc)}), 400
    if data["premium_change"] is not None:
        log.premium_change = data["premium_change"]
        log.premium_type = data["premium_type"]
        log.premium_notes = data["premium_notes"]
        db.session.commit()
    return jsonify({"success": True, "data": _serialize_log(log)})


@auto_policy_bp.route("/<int:policy_id>/changes", methods=["GET"])
def list_changes(policy_id):
    models.AutoPolicy.query.get_or_404(policy_id)
    logs = models.AutoChangeLog.query.filter_by(auto_policy_id=policy_id).order_by(
        models.AutoChangeLog.effective_date.desc(), models.AutoChangeLog.created_at.desc()
    ).all()
    return jsonify({"success": True, "data": [_serialize_log(l) for l in logs]})


@auto_policy_bp.route("/<int:policy_id>/changes/<int:log_id>", methods=["GET"])
def get_change(policy_id, log_id):
    log = models.AutoChangeLog.query.filter_by(id=log_id, auto_policy_id=policy_id).first_or_404()
    full = _serialize_log(log)
    full["before_state"] = log.before_state
    full["after_state"] = log.after_state
    return jsonify({"success": True, "data": full})


@auto_policy_bp.route("/<int:policy_id>/changes/<int:log_id>", methods=["DELETE"])
def delete_change(policy_id, log_id):
    """Delete an unbound draft change and reverse its effect on vehicles/drivers/coverages."""
    log = models.AutoChangeLog.query.filter_by(id=log_id, auto_policy_id=policy_id).first_or_404()
    if log.linked_policy_event_id is not None:
        return jsonify({"success": False, "error": "Cannot delete a bound change log. Delete the linked policy event instead."}), 409
    # Reversing a non-latest log would corrupt whatever a newer log did on top of it.
    if not AutoPolicyStateService.is_latest_change_log(log_id):
        return jsonify({"success": False, "error": "Only the most recent change can be undone — undo newer changes first."}), 409
    AutoPolicyStateService.undo_change_log(log_id)
    db.session.commit()
    return jsonify({"success": True})


@auto_policy_bp.route("/<int:policy_id>/changes/<int:log_id>", methods=["PUT"])
def update_change(policy_id, log_id):
    """Replace an unbound draft's structural change in place (undo + recommit) so
    continuing to edit a saved draft doesn't leave a duplicate AutoChangeLog behind."""
    log = models.AutoChangeLog.query.filter_by(id=log_id, auto_policy_id=policy_id).first_or_404()
    if log.linked_policy_event_id is not None:
        return jsonify({"success": False, "error": "Cannot edit a bound change log. Discard and start a new change instead."}), 409
    # Reversing a non-latest log would corrupt whatever a newer log did on top of it.
    if not AutoPolicyStateService.is_latest_change_log(log_id):
        return jsonify({"success": False, "error": "Only the most recent change can be edited — undo newer changes first."}), 409

    try:
        data = _commit_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422

    notes = data["notes"] if data["notes"] is not None else log.notes
    requested_by = data["requested_by"] if data["requested_by"] is not None else log.requested_by

    AutoPolicyStateService.undo_change_log(log_id)
    try:
        new_log = AutoPolicyStateService.commit_change(
            policy_id=policy_id,
            after_state=data["after_state"],
            effective_date=data["effective_date"],
            notes=notes,
            requested_by=requested_by,
            generate_document=data["generate_document"],
        )
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"success": False, "error": str(exc)}), 400
    return jsonify({"success": True, "data": _serialize_log(new_log)})


@auto_policy_bp.route("/<int:policy_id>/changes/<int:log_id>/financials", methods=["PATCH"])
def patch_change_financials(policy_id, log_id):
    """Update financial or linkage fields on an existing change log entry."""
    log = models.AutoChangeLog.query.filter_by(id=log_id, auto_policy_id=policy_id).first_or_404()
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


@auto_policy_bp.route("/<int:policy_id>/transactions", methods=["POST"])
def record_transaction(policy_id):
    """Create a financial-only log entry with no structural change."""
    models.AutoPolicy.query.get_or_404(policy_id)
    try:
        data = _transaction_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422

    log = models.AutoChangeLog(
        auto_policy_id=policy_id,
        effective_date=data["effective_date"],
        change_types=[],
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
