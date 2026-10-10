from datetime import datetime
from flask import request, jsonify
from app.extensions import db
from app.api.commercial_coverage_v2 import commercial_coverage_v2_bp
from app.services.commercial_coverage_v2.state_service import LOCATION_FIELDS, serialize_location
import models


@commercial_coverage_v2_bp.route("/<int:coverage_id>/locations", methods=["GET"])
def list_locations(coverage_id):
    models.CommercialPolicyCoverage.query.get_or_404(coverage_id)
    locs = models.CommercialPolicyCoverageLocation.query.filter_by(coverage_id=coverage_id).order_by(
        models.CommercialPolicyCoverageLocation.order_position
    ).all()
    return jsonify({"success": True, "data": [serialize_location(l) for l in locs]})


@commercial_coverage_v2_bp.route("/<int:coverage_id>/locations", methods=["POST"])
def add_location(coverage_id):
    models.CommercialPolicyCoverage.query.get_or_404(coverage_id)
    data = request.get_json() or {}
    max_pos = db.session.query(db.func.max(models.CommercialPolicyCoverageLocation.order_position)).filter_by(
        coverage_id=coverage_id
    ).scalar()
    loc = models.CommercialPolicyCoverageLocation(
        coverage_id=coverage_id,
        order_position=data.get("order_position", (max_pos + 1) if max_pos is not None else 0),
    )
    for f in LOCATION_FIELDS:
        if f in data:
            setattr(loc, f, data[f])
    db.session.add(loc)
    db.session.commit()
    return jsonify({"success": True, "data": serialize_location(loc)}), 201


@commercial_coverage_v2_bp.route("/<int:coverage_id>/locations/<int:location_id>", methods=["PUT"])
def update_location(coverage_id, location_id):
    loc = models.CommercialPolicyCoverageLocation.query.filter_by(id=location_id, coverage_id=coverage_id).first_or_404()
    data = request.get_json() or {}
    if "order_position" in data:
        loc.order_position = data["order_position"]
    for f in LOCATION_FIELDS:
        if f in data:
            setattr(loc, f, data[f])
    loc.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"success": True, "data": serialize_location(loc)})


@commercial_coverage_v2_bp.route("/<int:coverage_id>/locations/<int:location_id>", methods=["DELETE"])
def delete_location(coverage_id, location_id):
    loc = models.CommercialPolicyCoverageLocation.query.filter_by(id=location_id, coverage_id=coverage_id).first_or_404()
    db.session.delete(loc)
    db.session.commit()
    return jsonify({"success": True})
