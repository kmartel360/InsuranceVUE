from datetime import date, datetime
from flask import request, jsonify
from marshmallow import ValidationError
from app.extensions import db
from app.api.auto_policy import auto_policy_bp
from app.api.schemas import AutoDriverCreateSchema
from app.services.auto_policy.state_service import DRIVER_FIELD_LABELS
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
        "member_id": d.member_id,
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
              "role", "principal_vehicle_id", "member_id",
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

    q = models.AutoDriver.query.filter_by(member_id=member_id)
    if exclude_id:
        q = q.filter(models.AutoDriver.id != exclude_id)

    candidates = q.order_by(models.AutoDriver.updated_at.desc(), models.AutoDriver.id.desc()).all()
    if not candidates:
        return jsonify({"success": True, "data": None})

    top = candidates[0]
    disagreeing = [
        c for c in candidates[1:]
        if any((getattr(c, f) or None) != (getattr(top, f) or None) for f in DRIVER_FIELD_LABELS)
    ]
    if not disagreeing:
        return jsonify({"success": True, "data": _serialize_driver(top)})

    # Multiple candidates disagree on identity fields — let the user pick.
    return jsonify({
        "success": True,
        "data": None,
        "candidates": [_serialize_driver(c) for c in candidates],
    })


@auto_policy_bp.route("/members/<int:member_id>/driver-drift", methods=["GET"])
def driver_drift_for_member(member_id):
    """Return other active AutoDriver rows for this member whose identity fields
    (DRIVER_FIELD_LABELS) differ from `exclude_id`'s current values, so the UI can
    surface a "this doesn't match what we have on file elsewhere" banner."""
    models.AccountMember.query.get_or_404(member_id)
    exclude_id = request.args.get("exclude_id", type=int)

    q = models.AutoDriver.query.filter_by(member_id=member_id, removed_date=None)
    rows = q.all()
    if exclude_id:
        current = next((r for r in rows if r.id == exclude_id), None)
        others = [r for r in rows if r.id != exclude_id]
    else:
        current = rows[0] if rows else None
        others = rows[1:]

    if not current or not others:
        return jsonify({"success": True, "data": []})

    drift = []
    for other in others:
        diffs = {
            f: {"this": getattr(current, f), "other": getattr(other, f)}
            for f in DRIVER_FIELD_LABELS
            if (getattr(current, f) or None) != (getattr(other, f) or None)
        }
        if diffs:
            drift.append({
                "auto_policy_id": other.auto_policy_id,
                "driver_id": other.id,
                "updated_at": other.updated_at.isoformat() if other.updated_at else None,
                "diffs": diffs,
            })
    return jsonify({"success": True, "data": drift})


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
        member_id=data["member_id"],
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
