from datetime import date, datetime
from flask import request, jsonify, abort
from marshmallow import ValidationError
from app.extensions import db
from app.api.auto_policy import auto_policy_bp
from app.api.schemas import AutoDriverCreateSchema
from app.api.utils import auto_policy_in_scope, member_in_scope, scoped_to
from app.auth import get_current_user
from app.services.auto_policy.state_service import DRIVER_FIELD_LABELS
from app.services.auto_policy.driver_contract import (
    stored_driver_details, normalize_driver_details, validate_driver_assignments,
    legacy_assignment_fields, derive_driver_exclusions,
)
import models

_create_schema = AutoDriverCreateSchema()


def _serialize_driver(d):
    return {
        **stored_driver_details(d),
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
              "convictions", "claims", "lapses", "suspensions", "vehicle_assignments"):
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
    member = models.AccountMember.query.get_or_404(member_id)
    if not member_in_scope(get_current_user(), member):
        abort(404)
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
    member = models.AccountMember.query.get_or_404(member_id)
    if not member_in_scope(get_current_user(), member):
        abort(404)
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


@auto_policy_bp.route("/<int:policy_id>/drivers", methods=["POST"])
@scoped_to(models.AutoPolicy, auto_policy_in_scope, param='policy_id', target='policy')
def add_driver(policy):
    policy_id = policy.id
    data = request.get_json() or {}
    try:
        _create_schema.load(data)
    except ValidationError as err:
        return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422

    try:
        data = normalize_driver_details(data)
        vehicles = [{"id": vehicle.id, "vehicle_uuid": vehicle.vehicle_uuid}
                    for vehicle in policy.vehicles.filter_by(removed_date=None).all()]
        drivers = [_serialize_driver(driver) for driver in policy.drivers.filter_by(removed_date=None).all()]
        validate_driver_assignments(vehicles, [*drivers, data])
        if data.get("vehicle_assignments") is not None:
            data.update(legacy_assignment_fields(data["vehicle_assignments"], vehicles))
    except ValueError as exc:
        return jsonify({"success": False, "error": "Invalid driver details", "message": str(exc)}), 422

    d = models.AutoDriver(
        auto_policy_id=policy_id,
        first_name=data["first_name"].strip(),
        last_name=data["last_name"].strip(),
        member_id=data["member_id"],
        added_date=date.fromisoformat(data["added_date"]) if data.get("added_date") else date.today(),
    )
    _apply_driver_data(d, data)
    db.session.add(d)
    if d.vehicle_assignments is not None:
        db.session.flush()
        from app.services.auto_policy.state_service import AutoPolicyStateService
        state = AutoPolicyStateService.snapshot(policy_id)
        derive_driver_exclusions(state["vehicles"], state["drivers"])
        for vehicle in state["vehicles"]:
            derived = next((row for row in vehicle["coverages"] if row["coverage_code"] == "opcf_28a"), None)
            if derived is not None:
                current = models.AutoVehicleCoverage.query.filter_by(
                    auto_vehicle_id=vehicle["id"], coverage_code="opcf_28a",
                    superseded_in_change_log_id=None,
                ).one_or_none()
                if current is None:
                    current = models.AutoVehicleCoverage(
                        auto_vehicle_id=vehicle["id"], coverage_code="opcf_28a", endorsements=[],
                    )
                    db.session.add(current)
                current.is_waived = derived["is_waived"]
    db.session.commit()
    return jsonify({"success": True, "data": _serialize_driver(d)}), 201
