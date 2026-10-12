from datetime import datetime
from flask import request, jsonify
from app.extensions import db
from app.api.commercial_coverage_v2 import commercial_coverage_v2_bp
from app.services.commercial_coverage_v2.state_service import serialize_location
from app.services.commercial_coverage_v2.coverage_template_resolver import resolve_coverage_template
from app.utils.core.optimistic_locking import check_version, increment_version, with_version_check
import models

BUSINESS_PROFILE_FIELDS = (
    "description_of_operations", "construction_type", "year_built", "square_footage",
    "number_of_employees", "occupancy_type", "sprinklered",
)


def _serialize_coverage(c, include_locations=False):
    data = {
        "id": c.id,
        "policy_id": c.policy_id,
        "client_customer_code": c.client_customer_code,
        "commercial_application_id": c.commercial_application_id,
        "application_type_id": c.application_type_id,
        "status": c.status,
        "insurance_company_id": c.insurance_company_id,
        "attached_specialty_steps": c.attached_specialty_steps or [],
        "version": c.version,
        "created_at": c.created_at.isoformat() if c.created_at else None,
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
    }
    for f in BUSINESS_PROFILE_FIELDS:
        data[f] = getattr(c, f)
    data["coverage_data"] = c.coverage_data or {}
    if include_locations:
        locs = models.CommercialPolicyCoverageLocation.query.filter_by(coverage_id=c.id).order_by(
            models.CommercialPolicyCoverageLocation.order_position
        ).all()
        data["locations"] = [serialize_location(l) for l in locs]
    return data


@commercial_coverage_v2_bp.route("/<int:coverage_id>", methods=["GET"])
def get_coverage(coverage_id):
    c = models.CommercialPolicyCoverage.query.get_or_404(coverage_id)
    return jsonify({"success": True, "data": _serialize_coverage(c, include_locations=True)})


@commercial_coverage_v2_bp.route("/by-policy/<int:policy_id>", methods=["GET"])
def get_coverage_by_policy(policy_id):
    c = models.CommercialPolicyCoverage.query.filter_by(policy_id=policy_id).order_by(
        models.CommercialPolicyCoverage.id.desc()
    ).first()
    if not c:
        return jsonify({"success": True, "data": None})
    return jsonify({"success": True, "data": _serialize_coverage(c, include_locations=True)})


@commercial_coverage_v2_bp.route("/", methods=["POST"])
def create_coverage():
    data = request.get_json() or {}
    c = models.CommercialPolicyCoverage(
        policy_id=data.get("policy_id"),
        client_customer_code=data.get("client_customer_code"),
        commercial_application_id=data.get("commercial_application_id"),
        status=data.get("status", "draft"),
        insurance_company_id=data.get("insurance_company_id"),
    )
    for f in BUSINESS_PROFILE_FIELDS:
        if f in data:
            setattr(c, f, data[f])
    if "coverage_data" in data:
        c.coverage_data = data["coverage_data"]

    # Resolve the standard-tab CoverageTemplate: explicit override wins, otherwise
    # auto-resolve from the policy's LineOfBusiness (falls back to the global default).
    if data.get("application_type_id"):
        c.application_type_id = data["application_type_id"]
    elif c.policy_id:
        resolved = resolve_coverage_template(policy_id=c.policy_id)
        c.application_type_id = resolved.id if resolved else None

    db.session.add(c)
    db.session.commit()
    return jsonify({"success": True, "data": _serialize_coverage(c)}), 201


@commercial_coverage_v2_bp.route("/<int:coverage_id>", methods=["PUT"])
@with_version_check
def update_coverage(coverage_id):
    c = models.CommercialPolicyCoverage.query.get_or_404(coverage_id)
    data = request.get_json() or {}
    if "version" in data:
        check_version(c, data["version"])
    fields = ("policy_id", "client_customer_code", "commercial_application_id", "status",
              "insurance_company_id", "application_type_id", "coverage_data") + BUSINESS_PROFILE_FIELDS
    for f in fields:
        if f in data:
            setattr(c, f, data[f])
    increment_version(c)
    c.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"success": True, "data": _serialize_coverage(c, include_locations=True)})
