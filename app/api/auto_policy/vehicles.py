import uuid
from datetime import date, datetime
from flask import request, jsonify
from marshmallow import ValidationError
from app.extensions import db
from app.api.auto_policy import auto_policy_bp
from app.api.schemas import AutoVehicleCreateSchema
import models

_create_schema = AutoVehicleCreateSchema()


def _serialize_coverage(c):
    return {
        "id": c.id,
        "coverage_code": c.coverage_code,
        "limit_amount": float(c.limit_amount) if c.limit_amount is not None else None,
        "deductible": float(c.deductible) if c.deductible is not None else None,
        "is_waived": c.is_waived,
        "endorsements": c.endorsements or [],
        "notes": c.notes,
    }


def _serialize_vehicle(v):
    return {
        "id": v.id,
        "vehicle_uuid": v.vehicle_uuid,
        "year": v.year,
        "make": v.make,
        "model": v.model,
        "trim": v.trim,
        "vin": v.vin,
        "plate": v.plate,
        "use_code": v.use_code,
        "annual_km": v.annual_km,
        "km_one_way": v.km_one_way,
        "ownership": v.ownership,
        "purchase_price": float(v.purchase_price) if v.purchase_price is not None else None,
        "purchase_date": v.purchase_date.isoformat() if v.purchase_date else None,
        "purchase_condition": v.purchase_condition,
        "km_at_purchase": v.km_at_purchase,
        "lienholder_name": v.lienholder_name,
        "lienholder_address": v.lienholder_address,
        "lienholder_city": v.lienholder_city,
        "lienholder_province": v.lienholder_province,
        "lienholder_postal": v.lienholder_postal,
        "added_date": v.added_date.isoformat() if v.added_date else None,
        "removed_date": v.removed_date.isoformat() if v.removed_date else None,
        "is_commercial": v.is_commercial,
        "use_class": v.use_class,
        "pleasure_pct": float(v.pleasure_pct) if v.pleasure_pct is not None else None,
        "business_pct": float(v.business_pct) if v.business_pct is not None else None,
        "normal_radius": v.normal_radius,
        "max_radius": v.max_radius,
        "gvw": v.gvw,
        "class_rating": v.class_rating,
        "liability_star": v.liability_star,
        "collision_star": v.collision_star,
        "quoted_premium": float(v.quoted_premium) if v.quoted_premium is not None else None,
        # superseded rows are history, not current state — see design_docs/auto_policy/AUTO_POLICY_VERSIONING_PLAN.md
        "coverages": [_serialize_coverage(c) for c in v.coverages if c.superseded_in_change_log_id is None],
    }


def _apply_vehicle_data(v, data):
    for f in ("year", "make", "model", "trim", "vin", "plate", "use_code", "annual_km",
              "km_one_way", "ownership", "purchase_condition", "km_at_purchase",
              "lienholder_name", "lienholder_address", "lienholder_city",
              "lienholder_province", "lienholder_postal",
              "is_commercial", "use_class", "pleasure_pct", "business_pct",
              "normal_radius", "max_radius", "gvw"):
        if f in data:
            setattr(v, f, data[f])
    if "purchase_price" in data:
        v.purchase_price = data["purchase_price"]
    if "purchase_date" in data:
        v.purchase_date = date.fromisoformat(data["purchase_date"]) if data["purchase_date"] else None
    if "added_date" in data:
        v.added_date = date.fromisoformat(data["added_date"])
    for f in ("class_rating", "liability_star", "collision_star"):
        if f in data:
            setattr(v, f, data[f])
    if "quoted_premium" in data:
        v.quoted_premium = data["quoted_premium"]
    v.updated_at = datetime.utcnow()


@auto_policy_bp.route("/<int:policy_id>/vehicles", methods=["GET"])
def list_vehicles(policy_id):
    models.AutoPolicy.query.get_or_404(policy_id)
    include_removed = request.args.get("include_removed") == "true"
    q = models.AutoVehicle.query.filter_by(auto_policy_id=policy_id)
    if not include_removed:
        q = q.filter_by(removed_date=None)
    vehicles = q.all()
    return jsonify({"success": True, "data": [_serialize_vehicle(v) for v in vehicles]})


@auto_policy_bp.route("/<int:policy_id>/vehicles", methods=["POST"])
def add_vehicle(policy_id):
    models.AutoPolicy.query.get_or_404(policy_id)
    data = request.get_json() or {}
    try:
        _create_schema.load(data)
    except ValidationError as err:
        return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422

    v = models.AutoVehicle(
        auto_policy_id=policy_id,
        vehicle_uuid=str(uuid.uuid4()),
        year=data["year"],
        make=data["make"],
        model=data["model"],
        added_date=date.fromisoformat(data["added_date"]) if data.get("added_date") else date.today(),
    )
    _apply_vehicle_data(v, data)
    db.session.add(v)
    db.session.flush()

    for cov in data.get("coverages", []):
        c = models.AutoVehicleCoverage(
            auto_vehicle_id=v.id,
            coverage_code=cov["coverage_code"],
            limit_amount=cov.get("limit_amount"),
            deductible=cov.get("deductible"),
            is_waived=cov.get("is_waived", False),
            endorsements=cov.get("endorsements", []),
            notes=cov.get("notes"),
        )
        db.session.add(c)

    db.session.commit()
    return jsonify({"success": True, "data": _serialize_vehicle(v)}), 201


@auto_policy_bp.route("/<int:policy_id>/vehicles/<int:vehicle_id>", methods=["PUT"])
def update_vehicle(policy_id, vehicle_id):
    v = models.AutoVehicle.query.filter_by(id=vehicle_id, auto_policy_id=policy_id).first_or_404()
    data = request.get_json() or {}
    _apply_vehicle_data(v, data)
    db.session.commit()
    return jsonify({"success": True, "data": _serialize_vehicle(v)})


@auto_policy_bp.route("/<int:policy_id>/vehicles/<int:vehicle_id>", methods=["DELETE"])
def remove_vehicle(policy_id, vehicle_id):
    v = models.AutoVehicle.query.filter_by(id=vehicle_id, auto_policy_id=policy_id).first_or_404()
    data = request.get_json() or {}
    v.removed_date = date.fromisoformat(data["removed_date"]) if data.get("removed_date") else date.today()
    v.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"success": True})


@auto_policy_bp.route("/<int:policy_id>/vehicles/<int:vehicle_id>/coverages", methods=["PUT"])
def replace_coverages(policy_id, vehicle_id):
    """Replace the full coverage set for a vehicle (upsert by coverage_code)."""
    v = models.AutoVehicle.query.filter_by(id=vehicle_id, auto_policy_id=policy_id).first_or_404()
    data = request.get_json() or {}
    incoming = {c["coverage_code"]: c for c in data.get("coverages", [])}

    existing = {c.coverage_code: c for c in v.coverages if c.superseded_in_change_log_id is None}
    for code, cov_data in incoming.items():
        if code in existing:
            c = existing[code]
            c.limit_amount = cov_data.get("limit_amount")
            c.deductible = cov_data.get("deductible")
            c.is_waived = cov_data.get("is_waived", False)
            c.endorsements = cov_data.get("endorsements", [])
            c.notes = cov_data.get("notes")
        else:
            db.session.add(models.AutoVehicleCoverage(
                auto_vehicle_id=v.id,
                coverage_code=code,
                limit_amount=cov_data.get("limit_amount"),
                deductible=cov_data.get("deductible"),
                is_waived=cov_data.get("is_waived", False),
                endorsements=cov_data.get("endorsements", []),
                notes=cov_data.get("notes"),
            ))
    # remove coverages not in incoming
    for code, c in existing.items():
        if code not in incoming:
            db.session.delete(c)

    db.session.commit()
    db.session.refresh(v)
    return jsonify({"success": True, "data": _serialize_vehicle(v)})
