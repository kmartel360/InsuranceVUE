from flask import Blueprint, request, jsonify

commercial_coverage_v2_bp = Blueprint("commercial_coverage_v2", __name__, url_prefix="/commercial-coverage-v2")


@commercial_coverage_v2_bp.before_request
def guard_bound_coverage():
    from app.extensions import db
    from app.api.schemas import CommercialCoverageTermLinkSchema
    from app.services.policy.history_service import (
        lock_commercial_coverage, require_current_term, PolicyHistoryError,
    )
    from marshmallow import ValidationError
    from models import CommercialPolicyCoverage, PolicyTerm

    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return None
    coverage_id = (request.view_args or {}).get("coverage_id")
    if request.path.endswith("/changes/start"):
        return None
    coverage = CommercialPolicyCoverage.query.get_or_404(coverage_id) if coverage_id is not None else None
    try:
        term_ids = {coverage.policy_id} if coverage is not None and coverage.policy_id is not None else set()
        if request.endpoint.rsplit(".", 1)[-1] in {"create_coverage", "update_coverage"}:
            data = CommercialCoverageTermLinkSchema().load(request.get_json() or {})
            if data.get("policy_id") is not None:
                term_ids.add(data["policy_id"])
        terms = [PolicyTerm.query.get_or_404(term_id) for term_id in term_ids]
        for term in sorted(terms, key=lambda row: (row.policy_id, row.id)):
            require_current_term(term)
        if coverage is not None:
            lock_commercial_coverage(coverage)
    except ValidationError as exc:
        db.session.rollback()
        return jsonify({"success": False, "error": "Validation failed", "details": exc.messages}), 422
    except PolicyHistoryError as exc:
        db.session.rollback()
        return jsonify({"success": False, "error": str(exc)}), 400
    return None


from . import coverage, locations, changes, specialty, audit  # noqa: F401, E402
