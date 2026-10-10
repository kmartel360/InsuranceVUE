from flask import request, jsonify
from app.api.commercial_coverage_v2 import commercial_coverage_v2_bp
from app.services.commercial_coverage_v2.application_mapping_service import CommercialApplicationMappingService
import models


@commercial_coverage_v2_bp.route("/<int:coverage_id>/pull-from-application", methods=["POST"])
def pull_from_application(coverage_id):
    """Manual, re-runnable: map a linked CommercialApplication's answers onto this coverage."""
    models.CommercialPolicyCoverage.query.get_or_404(coverage_id)
    data = request.get_json() or {}
    application_id = data.get("application_id")
    if not application_id:
        return jsonify({"success": False, "error": "application_id is required"}), 400

    summary = CommercialApplicationMappingService.pull_from_application(coverage_id, application_id)
    return jsonify({"success": True, "data": summary})
