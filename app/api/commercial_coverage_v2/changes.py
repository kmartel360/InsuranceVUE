from datetime import date
from flask import request, jsonify
from app.api.commercial_coverage_v2 import commercial_coverage_v2_bp
from app.services.commercial_coverage_v2.state_service import CommercialCoverageStateService
import models


def _serialize_change_log(log):
    return {
        "id": log.id,
        "coverage_id": log.coverage_id,
        "effective_date": log.effective_date.isoformat() if log.effective_date else None,
        "change_types": log.change_types or [],
        "change_summary": log.change_summary or [],
        "notes": log.notes,
        "requested_by": log.requested_by,
        "change_document_id": log.change_document_id,
        "linked_policy_event_id": log.linked_policy_event_id,
        "created_at": log.created_at.isoformat() if log.created_at else None,
    }


@commercial_coverage_v2_bp.route("/<int:coverage_id>/changes/start", methods=["POST"])
def start_change(coverage_id):
    """Return a snapshot of the current coverage state — no DB writes."""
    models.CommercialPolicyCoverage.query.get_or_404(coverage_id)
    snapshot = CommercialCoverageStateService.snapshot(coverage_id)
    return jsonify({"success": True, "data": snapshot})


@commercial_coverage_v2_bp.route("/<int:coverage_id>/changes/commit", methods=["POST"])
def commit_change(coverage_id):
    """Apply after_state, compute diff, persist CommercialCoverageChangeLog."""
    models.CommercialPolicyCoverage.query.get_or_404(coverage_id)
    data = request.get_json() or {}

    after_state = data.get("after_state")
    if not after_state:
        return jsonify({"success": False, "error": "after_state is required"}), 400

    effective_date_str = data.get("effective_date")
    if not effective_date_str:
        return jsonify({"success": False, "error": "effective_date is required"}), 400

    log = CommercialCoverageStateService.commit_change(
        coverage_id=coverage_id,
        after_state=after_state,
        effective_date=date.fromisoformat(effective_date_str),
        notes=data.get("notes"),
        requested_by=data.get("requested_by"),
        generate_document=data.get("generate_document", True),
    )
    return jsonify({"success": True, "data": _serialize_change_log(log)})


@commercial_coverage_v2_bp.route("/<int:coverage_id>/changes", methods=["GET"])
def list_changes(coverage_id):
    models.CommercialPolicyCoverage.query.get_or_404(coverage_id)
    logs = models.CommercialCoverageChangeLog.query.filter_by(coverage_id=coverage_id).order_by(
        models.CommercialCoverageChangeLog.effective_date.desc(),
        models.CommercialCoverageChangeLog.created_at.desc(),
    ).all()
    return jsonify({"success": True, "data": [_serialize_change_log(l) for l in logs]})


@commercial_coverage_v2_bp.route("/<int:coverage_id>/changes/<int:log_id>", methods=["GET"])
def get_change(coverage_id, log_id):
    log = models.CommercialCoverageChangeLog.query.filter_by(id=log_id, coverage_id=coverage_id).first_or_404()
    data = _serialize_change_log(log)
    data["before_state"] = log.before_state
    data["after_state"] = log.after_state
    return jsonify({"success": True, "data": data})
