from datetime import date, datetime
from flask import request, jsonify
from marshmallow import ValidationError
from app.extensions import db
from app.api.auto_policy import auto_policy_bp
from app.api.schemas import AutoDriverCreateSchema
import models

_create_schema = AutoDriverCreateSchema()


def _serialize_driver(d):
    return {
        "id": d.id,
        "first_name": d.first_name,
        "last_name": d.last_name,
        "full_name": f"{d.first_name} {d.last_name}",
        "date_of_birth": d.date_of_birth.isoformat() if d.date_of_birth else None,
        "gender": d.gender,
        "marital_status": d.marital_status,
        "licence_number": d.licence_number,
        "licence_province": d.licence_province,
        "licence_class": d.licence_class,
        "g1_date": d.g1_date.isoformat() if d.g1_date else None,
        "g2_date": d.g2_date.isoformat() if d.g2_date else None,
        "g_date": d.g_date.isoformat() if d.g_date else None,
        "drivers_training": d.drivers_training,
        "years_licensed": d.years_licensed,
        "role": d.role,
        "principal_vehicle_id": d.principal_vehicle_id,
        "added_date": d.added_date.isoformat() if d.added_date else None,
        "removed_date": d.removed_date.isoformat() if d.removed_date else None,
        "linked_member_id": d.linked_member_id,
        "occupation": d.occupation,
        "relationship": d.relationship,
        "retired": d.retired,
        "continuously_insured_since": d.continuously_insured_since.isoformat() if d.continuously_insured_since else None,
        "current_company_since": d.current_company_since.isoformat() if d.current_company_since else None,
        "current_carrier": d.current_carrier,
        "convictions": d.convictions or [],
        "claims": d.claims or [],
        "lapses": d.lapses or [],
    }


def _apply_driver_data(d, data):
    for f in ("first_name", "last_name", "gender", "marital_status", "licence_number",
              "licence_province", "licence_class", "drivers_training", "years_licensed",
              "role", "principal_vehicle_id", "linked_member_id",
              "occupation", "relationship", "retired", "current_carrier",
              "convictions", "claims", "lapses"):
        if f in data:
            setattr(d, f, data[f])
    for date_f in ("date_of_birth", "g1_date", "g2_date", "g_date", "added_date",
                   "continuously_insured_since", "current_company_since"):
        if date_f in data:
            setattr(d, date_f, date.fromisoformat(data[date_f]) if data[date_f] else None)
    d.updated_at = datetime.utcnow()


@auto_policy_bp.route("/members/<int:member_id>/latest-driver", methods=["GET"])
def latest_driver_for_member(member_id):
    """
    Return this member's most recent AutoDriver record across ALL auto
    policies (if any), so the "link existing driver" feature can pre-fill a
    new driver's license/claims/conviction history instead of re-typing it.
    Excludes the current policy's own in-progress driver when `exclude_id`
    is passed (avoids matching the row currently being edited).
    """
    models.AccountMember.query.get_or_404(member_id)
    exclude_id = request.args.get("exclude_id", type=int)

    q = models.AutoDriver.query.filter_by(linked_member_id=member_id)
    if exclude_id:
        q = q.filter(models.AutoDriver.id != exclude_id)

    driver = q.order_by(models.AutoDriver.added_date.desc(), models.AutoDriver.id.desc()).first()
    if not driver:
        return jsonify({"success": True, "data": None})

    return jsonify({"success": True, "data": _serialize_driver(driver)})


@auto_policy_bp.route("/<int:policy_id>/drivers", methods=["GET"])
def list_drivers(policy_id):
    models.AutoPolicy.query.get_or_404(policy_id)
    include_removed = request.args.get("include_removed") == "true"
    q = models.AutoDriver.query.filter_by(auto_policy_id=policy_id)
    if not include_removed:
        q = q.filter_by(removed_date=None)
    return jsonify({"success": True, "data": [_serialize_driver(d) for d in q.all()]})


@auto_policy_bp.route("/<int:policy_id>/drivers", methods=["POST"])
def add_driver(policy_id):
    models.AutoPolicy.query.get_or_404(policy_id)
    data = request.get_json() or {}
    try:
        _create_schema.load(data)
    except ValidationError as err:
        return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422

    d = models.AutoDriver(
        auto_policy_id=policy_id,
        first_name=data["first_name"].strip(),
        last_name=data["last_name"].strip(),
        added_date=date.fromisoformat(data["added_date"]) if data.get("added_date") else date.today(),
    )
    _apply_driver_data(d, data)
    db.session.add(d)
    db.session.commit()
    return jsonify({"success": True, "data": _serialize_driver(d)}), 201


@auto_policy_bp.route("/<int:policy_id>/drivers/<int:driver_id>", methods=["PUT"])
def update_driver(policy_id, driver_id):
    d = models.AutoDriver.query.filter_by(id=driver_id, auto_policy_id=policy_id).first_or_404()
    _apply_driver_data(d, request.get_json() or {})
    db.session.commit()
    return jsonify({"success": True, "data": _serialize_driver(d)})


@auto_policy_bp.route("/<int:policy_id>/drivers/<int:driver_id>", methods=["DELETE"])
def remove_driver(policy_id, driver_id):
    d = models.AutoDriver.query.filter_by(id=driver_id, auto_policy_id=policy_id).first_or_404()
    data = request.get_json() or {}
    d.removed_date = date.fromisoformat(data["removed_date"]) if data.get("removed_date") else date.today()
    d.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"success": True})
