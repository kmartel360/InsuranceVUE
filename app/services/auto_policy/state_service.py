"""
AutoPolicyStateService — snapshot, diff, apply, and commit policy changes.

snapshot()   → full current state dict (vehicles + coverages + drivers)
diff()       → structured list of human-readable changes between two snapshots
apply_state()→ writes an after_state dict back to DB rows
commit_change() → atomic: capture before, apply after, diff, persist AutoChangeLog
"""
import uuid
import logging
from datetime import date, datetime
from marshmallow import ValidationError, fields, validate
from app.extensions import db
import models
from app.services.auto_policy.change_doc_service import COVERAGE_LABELS
from app.services.auto_policy.driver_contract import (
    stored_driver_details, normalize_driver_details, validate_driver_assignments,
    legacy_assignment_fields, derive_driver_exclusions,
)

log = logging.getLogger(__name__)

_BUSINESS_KM_FIELD = fields.Integer(
    allow_none=True, validate=validate.Range(min=0)
)


def _fmt_cov_val(field: str, val) -> str:
    """Format a coverage field value for display in diff output."""
    if val is None:
        return "—"
    if field in ("limit_amount", "deductible"):
        try:
            return f"${float(val):,.0f}"
        except (TypeError, ValueError):
            pass
    return str(val)


def _coverage_changed(existing, new_vals: dict) -> bool:
    """True if any of new_vals differs from the current AutoVehicleCoverage row."""
    return any(getattr(existing, field) != val for field, val in new_vals.items())

VEHICLE_FIELD_LABELS = {
    "year": "Year", "make": "Make", "model": "Model", "trim": "Trim",
    "vin": "VIN", "plate": "Plate Number", "use_code": "Vehicle Use",
    "annual_km": "Annual KM", "business_km": "Business KM",
    "purchase_price": "Purchase Price",
    "lienholder_name": "Lienholder", "lienholder_address": "Lienholder Address",
    "lienholder_postal": "Lienholder Postal",
}

DRIVER_FIELD_LABELS = {
    "first_name": "First Name", "last_name": "Last Name",
    "date_of_birth": "Date of Birth", "gender": "Gender",
    "marital_status": "Marital Status", "licence_number": "Licence Number",
    "licence_province": "Licence Province", "licence_class": "Licence Class",
    "g1_date": "G1 Date", "g2_date": "G2 Date", "g_date": "G Date",
    "drivers_training": "Driver's Training", "years_licensed": "Years Licensed",
    "role": "Driver Role",
}


class AutoPolicyStateService:

    @staticmethod
    def snapshot(policy_id: int) -> dict:
        """Build a full serializable state dict for the given policy."""
        vehicles = models.AutoVehicle.query.filter_by(
            auto_policy_id=policy_id, removed_date=None
        ).order_by(models.AutoVehicle.id).all()

        drivers = models.AutoDriver.query.filter_by(
            auto_policy_id=policy_id, removed_date=None
        ).order_by(models.AutoDriver.id).all()

        return {
            "vehicles": [AutoPolicyStateService._serialize_vehicle_snapshot(v) for v in vehicles],
            "drivers": [AutoPolicyStateService._serialize_driver_snapshot(d) for d in drivers],
        }

    @staticmethod
    def _serialize_vehicle_snapshot(v) -> dict:
        return {
            "id": v.id,
            "vehicle_uuid": v.vehicle_uuid,
            "year": v.year, "make": v.make, "model": v.model, "trim": v.trim,
            "vin": v.vin, "plate": v.plate, "use_code": v.use_code,
            "annual_km": v.annual_km,
            "km_one_way": v.km_one_way,
            "business_km": v.business_km,
            "ownership": v.ownership,
            "is_commercial": v.is_commercial,
            "use_class": v.use_class,
            "pleasure_pct": float(v.pleasure_pct) if v.pleasure_pct is not None else None,
            "business_pct": float(v.business_pct) if v.business_pct is not None else None,
            "normal_radius": v.normal_radius,
            "max_radius": v.max_radius,
            "gvw": v.gvw,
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
            "class_rating": v.class_rating,
            "liability_star": v.liability_star,
            "collision_star": v.collision_star,
            "quoted_premium": float(v.quoted_premium) if v.quoted_premium is not None else None,
            "coverages": [
                {
                    "coverage_code": c.coverage_code,
                    "limit_amount": float(c.limit_amount) if c.limit_amount is not None else None,
                    "deductible": float(c.deductible) if c.deductible is not None else None,
                    "is_waived": c.is_waived,
                    "endorsements": c.endorsements or [],
                    "notes": c.notes,
                }
                for c in v.coverages if c.superseded_in_change_log_id is None
            ],
        }

    @staticmethod
    def _serialize_driver_snapshot(d) -> dict:
        return {
            **stored_driver_details(d),
            "id": d.id,
            "member_id": d.member_id,
            "first_name": d.first_name, "last_name": d.last_name,
            "date_of_birth": d.date_of_birth.isoformat() if d.date_of_birth else None,
            "gender": d.gender, "marital_status": d.marital_status,
            "licence_number": d.licence_number, "licence_province": d.licence_province,
            "licence_class": d.licence_class,
            "g1_date": d.g1_date.isoformat() if d.g1_date else None,
            "g2_date": d.g2_date.isoformat() if d.g2_date else None,
            "g_date": d.g_date.isoformat() if d.g_date else None,
            "drivers_training": d.drivers_training, "years_licensed": d.years_licensed,
            "role": d.role,
            "principal_vehicle_id": d.principal_vehicle_id,
            "added_date": d.added_date.isoformat() if d.added_date else None,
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

    @staticmethod
    def diff(before: dict, after: dict) -> list:
        """Return a human-readable list of changes between two snapshots."""
        summary = []

        before_vehicles = {v["vehicle_uuid"]: v for v in before.get("vehicles", []) if v.get("vehicle_uuid")}
        after_vehicles = {v.get("vehicle_uuid") or str(uuid.uuid4()): v for v in after.get("vehicles", [])}

        for vuuid, av in after_vehicles.items():
            label = f"{av['year']} {av['make']} {av['model']}"
            if vuuid not in before_vehicles:
                summary.append({"section": label, "field": "Status", "before": "—", "after": "Added to policy"})
                for cov in av.get("coverages", []):
                    cov_label = COVERAGE_LABELS.get(cov["coverage_code"], cov["coverage_code"])
                    parts = []
                    if cov.get("limit_amount"):
                        parts.append(f"${cov['limit_amount']:,.0f}")
                    if cov.get("deductible"):
                        parts.append(f"${cov['deductible']:,.0f} ded.")
                    if cov.get("is_waived"):
                        parts.append("Waived")
                    if parts:
                        summary.append({"section": label, "field": cov_label, "before": "—", "after": ", ".join(parts)})
            else:
                bv = before_vehicles[vuuid]
                for field, field_label in VEHICLE_FIELD_LABELS.items():
                    b_val = str(bv.get(field) if bv.get(field) is not None else "—")
                    a_val = str(av.get(field) if av.get(field) is not None else "—")
                    if b_val != a_val:
                        summary.append({"section": label, "field": field_label, "before": b_val, "after": a_val})
                # diff coverages
                b_covs = {c["coverage_code"]: c for c in bv.get("coverages", [])}
                a_covs = {c["coverage_code"]: c for c in av.get("coverages", [])}
                for code, ac in a_covs.items():
                    cov_label = COVERAGE_LABELS.get(code, code)
                    if code not in b_covs:
                        summary.append({"section": label, "field": cov_label, "before": "—", "after": "Added"})
                    else:
                        bc = b_covs[code]
                        for sub_f, sub_label in [("limit_amount", "Limit"), ("deductible", "Deductible"), ("is_waived", "Waived")]:
                            bv2 = _fmt_cov_val(sub_f, bc.get(sub_f))
                            av2 = _fmt_cov_val(sub_f, ac.get(sub_f))
                            if bv2 != av2:
                                summary.append({"section": f"{label} — {cov_label}", "field": sub_label, "before": bv2, "after": av2})
                        # endorsement diff
                        b_endc = {e.get("code") for e in (bc.get("endorsements") or [])}
                        a_endc = {e.get("code") for e in (ac.get("endorsements") or [])}
                        for added_e in a_endc - b_endc:
                            summary.append({"section": f"{label} — {cov_label}", "field": added_e, "before": "—", "after": "Added endorsement"})
                        for removed_e in b_endc - a_endc:
                            summary.append({"section": f"{label} — {cov_label}", "field": removed_e, "before": "Endorsement active", "after": "Removed"})

        for vuuid, bv in before_vehicles.items():
            if vuuid not in after_vehicles:
                label = f"{bv['year']} {bv['make']} {bv['model']}"
                summary.append({"section": label, "field": "Status", "before": "On policy", "after": "Removed from policy"})

        # driver diff (match by id when present, else by name)
        before_drivers = {d.get("id") or f"{d['first_name']}_{d['last_name']}": d for d in before.get("drivers", [])}
        after_drivers = {d.get("id") or f"{d['first_name']}_{d['last_name']}": d for d in after.get("drivers", [])}
        for dk, ad in after_drivers.items():
            full_name = f"{ad['first_name']} {ad['last_name']}"
            if dk not in before_drivers:
                summary.append({"section": f"Driver: {full_name}", "field": "Status", "before": "—", "after": "Added to policy"})
            else:
                bd = before_drivers[dk]
                for field, field_label in DRIVER_FIELD_LABELS.items():
                    b_val = str(bd.get(field) or "—")
                    a_val = str(ad.get(field) or "—")
                    if b_val != a_val:
                        summary.append({"section": f"Driver: {full_name}", "field": field_label, "before": b_val, "after": a_val})
                for field, label in (("suspensions", "Licence Suspensions"),
                                     ("vehicle_assignments", "Vehicle Assignments")):
                    old, new = bd.get(field) or [], ad.get(field) or []
                    if old != new:
                        summary.append({"section": f"Driver: {full_name}", "field": label,
                                        "before": str(old) if old else "None recorded",
                                        "after": str(new) if new else "None recorded"})
        for dk, bd in before_drivers.items():
            if dk not in after_drivers:
                full_name = f"{bd['first_name']} {bd['last_name']}"
                summary.append({"section": f"Driver: {full_name}", "field": "Status", "before": "On policy", "after": "Removed from policy"})

        return summary

    @staticmethod
    def _infer_change_types(summary: list) -> list:
        types = set()
        for item in summary:
            section = item.get("section", "")
            field = item.get("field", "")
            after = item.get("after", "")
            if "Driver:" in section:
                if after == "Added to policy":
                    types.add("driver_add")
                elif after == "Removed from policy":
                    types.add("driver_remove")
                else:
                    types.add("driver_role_change" if field in ("Driver Role", "Vehicle Assignments") else "driver_add")
            elif after == "Added to policy":
                types.add("vehicle_add")
            elif after == "Removed from policy":
                types.add("vehicle_remove")
            elif "endorsement" in after.lower():
                types.add("coverage_change")
            elif field in ("Lienholder", "Lienholder Address", "Lienholder Postal"):
                types.add("lienholder_change")
            elif field == "Status":
                pass
            else:
                types.add("coverage_change" if any(k in section for k in COVERAGE_LABELS.values()) else "vehicle_change")
        return sorted(types) or ["general_change"]

    @staticmethod
    def apply_state(policy_id: int, after_state: dict, effective_date: date, change_log_id: int = None) -> None:
        """Write after_state vehicles and drivers back to DB rows atomically.

        change_log_id (if given) is stamped onto every row this call creates,
        removes, or supersedes, so history can be reconstructed/undone later.
        """
        after_vehicles = after_state.get("vehicles", [])
        after_drivers = after_state.get("drivers", [])
        for vehicle in after_vehicles:
            if not vehicle.get("vehicle_uuid"):
                vehicle["vehicle_uuid"] = str(uuid.uuid4())
            if "business_km" in vehicle:
                try:
                    value = vehicle["business_km"]
                    vehicle["business_km"] = _BUSINESS_KM_FIELD.deserialize(
                        0 if value is None else value
                    )
                except ValidationError as exc:
                    raise ValueError(f"Invalid business_km: {exc.messages}") from exc
        current_drivers = {
            driver.id: driver for driver in models.AutoDriver.query.filter_by(
                auto_policy_id=policy_id, removed_date=None,
            ).all()
        }
        normalized_drivers = []
        for incoming in after_drivers:
            existing = current_drivers.get(incoming.get("id"))
            details = stored_driver_details(existing) if existing else {}
            normalized_drivers.append(normalize_driver_details({**details, **incoming}))
        validate_driver_assignments(after_vehicles, normalized_drivers)
        after_drivers = normalized_drivers
        after_state["drivers"] = normalized_drivers
        derive_driver_exclusions(after_vehicles, normalized_drivers)

        # ── Vehicles ──────────────────────────────────────────────────────────
        existing_vehicles = {
            v.vehicle_uuid: v
            for v in models.AutoVehicle.query.filter_by(auto_policy_id=policy_id, removed_date=None).all()
        }
        seen_uuids = set()
        for vd in after_vehicles:
            vuuid = vd.get("vehicle_uuid") or str(uuid.uuid4())
            seen_uuids.add(vuuid)
            if vuuid in existing_vehicles:
                v = existing_vehicles[vuuid]
            else:
                v = models.AutoVehicle(
                    auto_policy_id=policy_id,
                    vehicle_uuid=vuuid,
                    year=vd["year"], make=vd["make"], model=vd["model"],
                    added_date=effective_date,
                    created_in_change_log_id=change_log_id,
                )
                db.session.add(v)
                db.session.flush()

            for f in ("year", "make", "model", "trim", "vin", "plate", "use_code",
                      "annual_km", "km_one_way", "business_km", "ownership", "is_commercial",
                      "use_class", "pleasure_pct", "business_pct",
                      "normal_radius", "max_radius", "gvw",
                      "class_rating", "liability_star", "collision_star", "quoted_premium",
                      "purchase_price", "purchase_condition", "km_at_purchase",
                      "lienholder_name", "lienholder_address", "lienholder_city",
                      "lienholder_province", "lienholder_postal"):
                if f in vd:
                    setattr(v, f, vd[f])
            if vd.get("purchase_date"):
                v.purchase_date = (
                    date.fromisoformat(vd["purchase_date"])
                    if isinstance(vd["purchase_date"], str) else vd["purchase_date"]
                )
            elif "purchase_date" in vd:
                v.purchase_date = None
            v.updated_at = datetime.utcnow()

            # coverages: supersede-and-insert on change (preserves history) — but
            # when there's no change_log_id to tag the supersession with (e.g. the
            # untracked /assets PUT endpoint), setting superseded_in_change_log_id
            # to None is a no-op (it's already None), so the old "current" row
            # never actually stops being current and collides with the new insert
            # on the partial unique index. With no change log there's no history
            # to preserve anyway, so update/delete in place instead.
            existing_covs = {c.coverage_code: c for c in v.coverages if c.superseded_in_change_log_id is None}
            incoming_covs = {c["coverage_code"]: c for c in vd.get("coverages", [])}
            for code, cdata in incoming_covs.items():
                new_vals = {
                    "limit_amount": cdata.get("limit_amount"),
                    "deductible": cdata.get("deductible"),
                    "is_waived": cdata.get("is_waived", False),
                    "endorsements": cdata.get("endorsements", []),
                    "notes": cdata.get("notes"),
                }
                existing = existing_covs.get(code)
                if existing and not _coverage_changed(existing, new_vals):
                    continue
                if existing and change_log_id is None:
                    for field, val in new_vals.items():
                        setattr(existing, field, val)
                    continue
                if existing:
                    existing.superseded_in_change_log_id = change_log_id
                db.session.add(models.AutoVehicleCoverage(
                    auto_vehicle_id=v.id,
                    coverage_code=code,
                    created_in_change_log_id=change_log_id,
                    **new_vals,
                ))
            for code, c in existing_covs.items():
                if code not in incoming_covs:
                    if change_log_id is None:
                        db.session.delete(c)
                    else:
                        c.superseded_in_change_log_id = change_log_id

        # mark removed vehicles
        for vuuid, v in existing_vehicles.items():
            if vuuid not in seen_uuids:
                v.removed_date = effective_date
                v.removed_in_change_log_id = change_log_id
                v.updated_at = datetime.utcnow()

        # ── Drivers ───────────────────────────────────────────────────────────
        existing_drivers = {
            d.id: d
            for d in models.AutoDriver.query.filter_by(auto_policy_id=policy_id, removed_date=None).all()
        }
        seen_driver_ids = set()
        for dd in after_drivers:
            did = dd.get("id")
            if did and did in existing_drivers:
                d = existing_drivers[did]
                seen_driver_ids.add(did)
            else:
                if not dd.get("member_id"):
                    raise ValueError(
                        f"Driver \"{dd.get('first_name')} {dd.get('last_name')}\" has no "
                        "member_id — every driver must be resolved to an AccountMember "
                        "before being added (see MemberFinderDialog)."
                    )
                d = models.AutoDriver(
                    auto_policy_id=policy_id,
                    first_name=dd["first_name"], last_name=dd["last_name"],
                    member_id=dd["member_id"],
                    added_date=effective_date,
                    created_in_change_log_id=change_log_id,
                )
                db.session.add(d)
                db.session.flush()
                seen_driver_ids.add(d.id)

            for f in ("first_name", "last_name", "gender", "marital_status", "licence_number",
                      "licence_province", "licence_class", "drivers_training", "years_licensed",
                      "role", "principal_vehicle_id", "member_id",
                      "occupation", "relationship", "retired", "current_carrier",
                      "convictions", "claims", "lapses", "suspensions", "vehicle_assignments"):
                if f in dd:
                    setattr(d, f, dd[f])
            if dd.get("vehicle_assignments") is not None:
                active_vehicles = [
                    {"id": vehicle.id, "vehicle_uuid": vehicle.vehicle_uuid}
                    for vehicle in models.AutoVehicle.query.filter_by(
                        auto_policy_id=policy_id, removed_date=None,
                    ).all() if vehicle.vehicle_uuid in seen_uuids
                ]
                for field, value in legacy_assignment_fields(dd["vehicle_assignments"], active_vehicles).items():
                    setattr(d, field, value)
            for date_f in ("date_of_birth", "g1_date", "g2_date", "g_date",
                            "continuously_insured_since", "current_company_since"):
                if date_f in dd:
                    setattr(d, date_f, date.fromisoformat(dd[date_f]) if dd[date_f] else None)
            d.updated_at = datetime.utcnow()

        for did, d in existing_drivers.items():
            if did not in seen_driver_ids:
                d.removed_date = effective_date
                d.removed_in_change_log_id = change_log_id
                d.updated_at = datetime.utcnow()

    @staticmethod
    def commit_change(policy_id: int, after_state: dict, effective_date: date,
                      notes: str = None, requested_by: str = None,
                      generate_document: bool = True) -> "models.AutoChangeLog":
        from app.services.policy.history_service import lock_coverage_policy
        lock_coverage_policy(db.session.get(models.AutoPolicy, policy_id))
        before_state = AutoPolicyStateService.snapshot(policy_id)

        # Created (and flushed for its id) before apply_state so new/superseded/removed
        # rows can be stamped with created_in/superseded_in/removed_in_change_log_id.
        change_log = models.AutoChangeLog(
            auto_policy_id=policy_id,
            effective_date=effective_date,
            before_state=before_state,
            notes=notes,
            requested_by=requested_by,
        )
        db.session.add(change_log)
        db.session.flush()

        AutoPolicyStateService.apply_state(policy_id, after_state, effective_date, change_log_id=change_log.id)

        summary = AutoPolicyStateService.diff(before_state, after_state)
        change_log.change_types = AutoPolicyStateService._infer_change_types(summary)
        change_log.after_state = after_state
        change_log.change_summary = summary
        db.session.commit()

        if generate_document and summary:
            try:
                from app.services.auto_policy.change_doc_service import AutoChangeDocumentService
                AutoChangeDocumentService.generate(change_log.id)
            except Exception as e:
                log.warning("Change letter generation failed for log %s: %s", change_log.id, e)
                # Transient (non-persisted) attribute — surfaced via the API response
                # by _serialize_log() so the frontend can toast it instead of the
                # failure only ever showing up in the server log.
                change_log.document_generation_error = str(e)

        return change_log

    @staticmethod
    def is_latest_change_log(change_log_id: int) -> bool:
        """True if change_log_id is the most recent AutoChangeLog for its policy."""
        current = models.AutoChangeLog.query.get(change_log_id)
        if not current:
            return False
        latest = models.AutoChangeLog.query.filter_by(
            auto_policy_id=current.auto_policy_id
        ).order_by(models.AutoChangeLog.id.desc()).first()
        return latest is not None and latest.id == change_log_id

    @staticmethod
    def undo_change_log(change_log_id: int) -> None:
        """Reverse this change log's effect on vehicles/drivers/coverages and delete it.

        Caller must confirm is_latest_change_log() first — reversing anything but the
        most recent change log would corrupt whatever a newer one did on top of it.
        Does not commit; caller controls the transaction.
        """
        log_row = db.session.get(models.AutoChangeLog, change_log_id)
        before_drivers = (log_row.before_state or {}).get("drivers", []) if log_row else []
        # Delete everything this log created *first* — restoring a superseded/removed
        # row to "current" while its replacement still exists would collide with the
        # partial unique index (both rows "current" for the same vehicle+code at once).
        models.AutoVehicleCoverage.query.filter_by(created_in_change_log_id=change_log_id).delete(synchronize_session=False)
        models.AutoVehicle.query.filter_by(created_in_change_log_id=change_log_id).delete(synchronize_session=False)
        models.AutoDriver.query.filter_by(created_in_change_log_id=change_log_id).delete(synchronize_session=False)

        models.AutoVehicle.query.filter_by(removed_in_change_log_id=change_log_id).update(
            {"removed_in_change_log_id": None, "removed_date": None}, synchronize_session=False
        )
        models.AutoDriver.query.filter_by(removed_in_change_log_id=change_log_id).update(
            {"removed_in_change_log_id": None, "removed_date": None}, synchronize_session=False
        )
        models.AutoVehicleCoverage.query.filter_by(superseded_in_change_log_id=change_log_id).update(
            {"superseded_in_change_log_id": None}, synchronize_session=False
        )

        for before in before_drivers:
            driver = db.session.get(models.AutoDriver, before.get("id"))
            if driver and log_row and driver.auto_policy_id == log_row.auto_policy_id:
                driver.suspensions = before.get("suspensions") or []
                driver.vehicle_assignments = before.get("vehicle_assignments")
                driver.role = before.get("role")
                driver.principal_vehicle_id = before.get("principal_vehicle_id")
        if log_row:
            db.session.delete(log_row)
