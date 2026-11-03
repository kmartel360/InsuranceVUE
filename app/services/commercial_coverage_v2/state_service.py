"""
CommercialCoverageStateService — snapshot, diff, apply, and commit coverage changes.

snapshot()   -> full current state dict (business profile + flat coverage_data + locations)
diff()       -> structured list of human-readable changes between two snapshots
apply_state()-> writes an after_state dict back to DB rows
commit_change() -> atomic: capture before, apply after, diff, persist CommercialCoverageChangeLog
"""
import logging
from datetime import date, datetime
from decimal import Decimal
from app.extensions import db
import models

log = logging.getLogger(__name__)

BUSINESS_PROFILE_FIELDS = (
    "description_of_operations", "construction_type", "year_built", "square_footage",
    "number_of_employees", "occupancy_type", "sprinklered", "status", "insurance_company_id",
)

LOCATION_FIELDS = (
    "address_line1", "city", "province", "postal_code",
    "broad_form_all_risk", "named_perils", "actual_cash_value", "replacement_cost",
    "delete_same_site_clause", "sewer_backup", "flood", "earthquake",
    "blanket_coverage", "stated_amount_waiver", "bylaws", "extension_endorsement",
    "building_coverage", "building_deductible", "building_coinsurance", "building_limit",
    "contents_coverage", "contents_deductible", "equipment_limit", "tenants_improvements_limit",
    "stock_acv_limit", "customers_goods_limit", "contents_total",
    "condo_coverage", "condo_a_deductible", "condo_a_limit", "condo_b_deductible", "condo_b_limit",
    "condo_c_deductible", "condo_c_limit",
    "edp_coverage", "edp_deductible", "edp_limit", "off_premises_laptops", "number_of_laptops", "laptop_value",
    "sign_floater", "sign_floater_deductible", "sign_floater_limit",
)


def _jsonable(val):
    if isinstance(val, Decimal):
        return float(val)
    return val


def serialize_location(l) -> dict:
    data = {
        "id": l.id,
        "coverage_id": l.coverage_id,
        "order_position": l.order_position,
        "created_at": l.created_at.isoformat() if l.created_at else None,
        "updated_at": l.updated_at.isoformat() if l.updated_at else None,
    }
    for f in LOCATION_FIELDS:
        data[f] = _jsonable(getattr(l, f))
    return data


def _humanize(key: str) -> str:
    return key.replace("_", " ").title()


def _fmt_val(val) -> str:
    if val is None or val == "":
        return "—"
    if isinstance(val, bool):
        return "Yes" if val else "No"
    if isinstance(val, Decimal):
        val = float(val)
    if isinstance(val, float):
        return f"${val:,.2f}"
    if isinstance(val, int):
        return f"{val:,}"
    return str(val)


def _category_label(cat_key: str) -> str:
    return _humanize(cat_key.replace("_data", "").replace("_coverages", ""))


class CommercialCoverageStateService:

    @staticmethod
    def snapshot(coverage_id: int) -> dict:
        """Build a full serializable state dict for the given coverage record."""
        c = models.CommercialPolicyCoverage.query.get(coverage_id)
        locations = models.CommercialPolicyCoverageLocation.query.filter_by(
            coverage_id=coverage_id
        ).order_by(models.CommercialPolicyCoverageLocation.order_position).all()

        state = {
            "business_profile": {f: getattr(c, f) for f in BUSINESS_PROFILE_FIELDS},
            "locations": [serialize_location(l) for l in locations],
            "attached_specialty_steps": c.attached_specialty_steps or [],
            "coverage_data": c.coverage_data or {},
        }
        return state

    @staticmethod
    def diff(before: dict, after: dict) -> list:
        """Return a human-readable list of changes between two snapshots."""
        summary = []

        bp_before = before.get("business_profile", {})
        bp_after = after.get("business_profile", {})
        for key in BUSINESS_PROFILE_FIELDS:
            b, a = bp_before.get(key), bp_after.get(key)
            if b != a:
                summary.append({"section": "Business Profile", "field": _humanize(key), "before": _fmt_val(b), "after": _fmt_val(a)})

        b_cov = before.get("coverage_data") or {}
        a_cov = after.get("coverage_data") or {}
        for k in sorted(set(b_cov) | set(a_cov)):
            b, a = b_cov.get(k), a_cov.get(k)
            if b != a:
                summary.append({"section": "Coverage", "field": _humanize(k), "before": _fmt_val(b), "after": _fmt_val(a)})

        b_locs = {l["id"]: l for l in before.get("locations", []) if l.get("id")}
        seen = set()
        for idx, al in enumerate(after.get("locations", [])):
            lid = al.get("id")
            label = al.get("address_line1") or f"Location {idx + 1}"
            if not lid or lid not in b_locs:
                summary.append({"section": label, "field": "Status", "before": "—", "after": "Added"})
                continue
            seen.add(lid)
            bl = b_locs[lid]
            for f in LOCATION_FIELDS:
                b, a = bl.get(f), al.get(f)
                if b != a:
                    summary.append({"section": label, "field": _humanize(f), "before": _fmt_val(b), "after": _fmt_val(a)})
        for lid, bl in b_locs.items():
            if lid not in seen:
                label = bl.get("address_line1") or f"Location (id {lid})"
                summary.append({"section": label, "field": "Status", "before": "On policy", "after": "Removed"})

        b_steps = {s["step_id"]: s.get("name", f"Specialty Step {s['step_id']}") for s in before.get("attached_specialty_steps", [])}
        a_steps = {s["step_id"]: s.get("name", f"Specialty Step {s['step_id']}") for s in after.get("attached_specialty_steps", [])}
        for step_id in sorted(set(b_steps) | set(a_steps)):
            label = a_steps.get(step_id) or b_steps.get(step_id)
            if step_id in a_steps and step_id not in b_steps:
                summary.append({"section": label, "field": "Status", "before": "\u2014", "after": "Added"})
            elif step_id in b_steps and step_id not in a_steps:
                summary.append({"section": label, "field": "Status", "before": "On policy", "after": "Removed"})

        return summary

    @staticmethod
    def _infer_change_types(summary: list) -> list:
        types = set()
        for item in summary:
            section, after = item.get("section", ""), item.get("after", "")
            if after == "Added":
                types.add("location_add")
            elif after == "Removed":
                types.add("location_remove")
            elif section == "Business Profile":
                types.add("profile_change")
            elif section in ("Liability", "Automobile Liability"):
                types.add("liability_change")
            else:
                types.add("coverage_change")
        return sorted(types) or ["general_change"]

    @staticmethod
    def apply_state(coverage_id: int, after_state: dict) -> None:
        """Write after_state back to the coverage row and its location rows."""
        c = models.CommercialPolicyCoverage.query.get_or_404(coverage_id)

        profile = after_state.get("business_profile") or {}
        for f in BUSINESS_PROFILE_FIELDS:
            if f in profile:
                setattr(c, f, profile[f])

        if "coverage_data" in after_state:
            c.coverage_data = after_state["coverage_data"]
        if "attached_specialty_steps" in after_state:
            c.attached_specialty_steps = after_state["attached_specialty_steps"]
        c.updated_at = datetime.utcnow()

        existing = {
            l.id: l for l in models.CommercialPolicyCoverageLocation.query.filter_by(coverage_id=coverage_id).all()
        }
        seen_ids = set()
        for idx, ld in enumerate(after_state.get("locations", [])):
            lid = ld.get("id")
            if lid and lid in existing:
                loc = existing[lid]
                seen_ids.add(lid)
            else:
                loc = models.CommercialPolicyCoverageLocation(coverage_id=coverage_id)
                db.session.add(loc)
                db.session.flush()
                seen_ids.add(loc.id)
            loc.order_position = ld.get("order_position", idx)
            for f in LOCATION_FIELDS:
                if f in ld:
                    setattr(loc, f, ld[f])
            loc.updated_at = datetime.utcnow()

        for lid, loc in existing.items():
            if lid not in seen_ids:
                db.session.delete(loc)

    @staticmethod
    def commit_change(coverage_id: int, after_state: dict, effective_date: date,
                       notes: str = None, requested_by: str = None,
                       generate_document: bool = True) -> "models.CommercialCoverageChangeLog":
        from app.services.policy.history_service import lock_commercial_coverage
        lock_commercial_coverage(db.session.get(models.CommercialPolicyCoverage, coverage_id))
        before_state = CommercialCoverageStateService.snapshot(coverage_id)

        CommercialCoverageStateService.apply_state(coverage_id, after_state)
        db.session.flush()
        after_snapshot = CommercialCoverageStateService.snapshot(coverage_id)

        summary = CommercialCoverageStateService.diff(before_state, after_snapshot)
        change_log = models.CommercialCoverageChangeLog(
            coverage_id=coverage_id,
            effective_date=effective_date,
            change_types=CommercialCoverageStateService._infer_change_types(summary),
            before_state=before_state,
            after_state=after_snapshot,
            change_summary=summary,
            notes=notes,
            requested_by=requested_by,
        )
        db.session.add(change_log)
        db.session.commit()

        if generate_document and summary:
            try:
                from app.services.commercial_coverage_v2.change_doc_service import CommercialCoverageChangeDocumentService
                CommercialCoverageChangeDocumentService.generate(change_log.id)
            except Exception as e:
                log.warning("Change letter generation failed for log %s: %s", change_log.id, e)

        return change_log
