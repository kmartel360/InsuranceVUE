"""
HomePolicyStateService — snapshot, diff, apply, and commit changes to a HomePolicyDetail row.

HomePolicyDetail is a single flat row per policy (no child-row collections like Auto's
vehicles/drivers/coverages), so there's nothing to supersede — undo just re-applies
before_state onto the row.

snapshot()      → current HomePolicyDetail state as a dict
diff()          → human-readable list of changes between two snapshots
apply_state()   → writes an after_state dict back onto the HomePolicyDetail row
commit_change() → atomic: capture before, apply after, diff, persist HomePolicyChangeLog
"""
import logging
from datetime import date
from decimal import Decimal
from app.extensions import db
import models

log = logging.getLogger(__name__)

SCALAR_FIELDS = (
    "policy_type", "risk_address", "risk_city", "risk_province", "risk_postal_code",
    "year_built", "construction_type", "roof_type", "roof_year", "square_footage",
    "num_stories", "occupancy_type", "dwelling_limit", "detached_structures",
    "improvements_limit", "loss_assessment", "unit_owners_protection",
    "contents_limit", "contents_deductible", "liability_limit", "additional_living",
    "all_risk_contents", "all_peril_deductible", "mortgagee_name", "mortgagee_address",
)

FIELD_LABELS = {
    "policy_type": "Policy Type", "risk_address": "Risk Address", "risk_city": "Risk City",
    "risk_province": "Risk Province", "risk_postal_code": "Risk Postal Code",
    "year_built": "Year Built", "construction_type": "Construction Type",
    "roof_type": "Roof Type", "roof_year": "Roof Year", "square_footage": "Square Footage",
    "num_stories": "Number of Stories", "occupancy_type": "Occupancy Type",
    "dwelling_limit": "Dwelling Limit", "detached_structures": "Detached Structures Limit",
    "improvements_limit": "Improvements Limit", "loss_assessment": "Loss Assessment Limit",
    "unit_owners_protection": "Unit Owners Protection", "contents_limit": "Contents Limit",
    "contents_deductible": "Contents Deductible", "liability_limit": "Liability Limit",
    "additional_living": "Additional Living Expenses", "all_risk_contents": "All-Risk Contents",
    "all_peril_deductible": "All-Peril Deductible", "mortgagee_name": "Mortgagee Name",
    "mortgagee_address": "Mortgagee Address",
}


def _fmt(val) -> str:
    if val is None:
        return "—"
    if isinstance(val, bool):
        return "Yes" if val else "No"
    if isinstance(val, Decimal):
        return f"{val:,.2f}".rstrip("0").rstrip(".")
    return str(val)


class HomePolicyStateService:

    @staticmethod
    def snapshot(home_policy_id: int) -> dict:
        """Build a full serializable state dict for the given policy's HomePolicyDetail row."""
        detail = models.HomePolicyDetail.query.filter_by(home_policy_id=home_policy_id).first()
        if detail is None:
            state = {f: None for f in SCALAR_FIELDS}
            state["endorsements"] = []
            return state
        state = {}
        for f in SCALAR_FIELDS:
            val = getattr(detail, f)
            state[f] = float(val) if isinstance(val, Decimal) else val
        state["endorsements"] = detail.endorsements or []
        return state

    @staticmethod
    def diff(before: dict, after: dict) -> list:
        """Return a human-readable list of changes between two snapshots."""
        summary = []

        for f in SCALAR_FIELDS:
            b_val, a_val = _fmt(before.get(f)), _fmt(after.get(f))
            if b_val != a_val:
                summary.append({"field": FIELD_LABELS.get(f, f), "before": b_val, "after": a_val})

        before_ends = {e["code"]: e for e in (before.get("endorsements") or []) if e.get("code")}
        after_ends = {e["code"]: e for e in (after.get("endorsements") or []) if e.get("code")}

        for code, ae in after_ends.items():
            label = ae.get("label", code)
            if code not in before_ends:
                parts = []
                if ae.get("limit"):
                    parts.append(f"${ae['limit']:,.0f}")
                if ae.get("deductible"):
                    parts.append(f"${ae['deductible']:,.0f} ded.")
                summary.append({"field": f"Endorsement: {label}", "before": "—", "after": ", ".join(parts) or "Added"})
            else:
                be = before_ends[code]
                for sub, sub_label in (("limit", "Limit"), ("deductible", "Deductible")):
                    b_val, a_val = _fmt(be.get(sub)), _fmt(ae.get(sub))
                    if b_val != a_val:
                        summary.append({"field": f"Endorsement: {label} — {sub_label}", "before": b_val, "after": a_val})
        for code, be in before_ends.items():
            if code not in after_ends:
                label = be.get("label", code)
                summary.append({"field": f"Endorsement: {label}", "before": "Active", "after": "Removed"})

        return summary

    @staticmethod
    def apply_state(home_policy_id: int, after_state: dict) -> "models.HomePolicyDetail":
        """Write after_state back onto the policy's single HomePolicyDetail row."""
        detail = models.HomePolicyDetail.query.filter_by(home_policy_id=home_policy_id).first()
        if detail is None:
            detail = models.HomePolicyDetail(home_policy_id=home_policy_id)
            db.session.add(detail)

        for f in SCALAR_FIELDS:
            if f in after_state:
                setattr(detail, f, after_state[f])
        if "endorsements" in after_state:
            detail.endorsements = after_state["endorsements"]
        detail.updated_at = date.today()
        return detail

    @staticmethod
    def stage_change(home_policy_id: int, after_state: dict, effective_date: date,
                     notes: str = None, requested_by: str = None,
                     premium_change=None, premium_type=None,
                     premium_notes=None) -> "models.HomePolicyChangeLog":
        from app.services.policy.history_service import lock_coverage_policy
        lock_coverage_policy(db.session.get(models.HomePolicy, home_policy_id))
        before_state = HomePolicyStateService.snapshot(home_policy_id)
        HomePolicyStateService.apply_state(home_policy_id, after_state)
        summary = HomePolicyStateService.diff(before_state, after_state)

        change_log = models.HomePolicyChangeLog(
            home_policy_id=home_policy_id,
            effective_date=effective_date,
            before_state=before_state,
            after_state=after_state,
            change_summary=summary,
            notes=notes,
            requested_by=requested_by,
            premium_change=premium_change,
            premium_type=premium_type,
            premium_notes=premium_notes,
        )
        db.session.add(change_log)
        db.session.flush()
        return change_log

    @staticmethod
    def generate_change_document(change_log: "models.HomePolicyChangeLog") -> None:
        if change_log.change_summary:
            try:
                from app.services.home_policy.change_doc_service import HomeChangeDocumentService
                HomeChangeDocumentService.generate(change_log.id)
            except Exception as e:
                log.warning("Change letter generation failed for log %s: %s", change_log.id, e)
                # Transient (non-persisted) attribute — surfaced via the API response
                # by _serialize_log() so the frontend can toast it instead of the
                # failure only ever showing up in the server log.
                change_log.document_generation_error = str(e)

    @staticmethod
    def commit_change(home_policy_id: int, after_state: dict, effective_date: date,
                      notes: str = None, requested_by: str = None,
                      generate_document: bool = True, premium_change=None,
                      premium_type=None, premium_notes=None) -> "models.HomePolicyChangeLog":
        change_log = HomePolicyStateService.stage_change(
            home_policy_id=home_policy_id,
            after_state=after_state,
            effective_date=effective_date,
            notes=notes,
            requested_by=requested_by,
            premium_change=premium_change,
            premium_type=premium_type,
            premium_notes=premium_notes,
        )
        db.session.commit()
        if generate_document and change_log.change_summary:
            HomePolicyStateService.generate_change_document(change_log)
        return change_log

    @staticmethod
    def is_latest_change_log(change_log_id: int) -> bool:
        """True if change_log_id is the most recent HomePolicyChangeLog for its policy."""
        current = models.HomePolicyChangeLog.query.get(change_log_id)
        if not current:
            return False
        latest = models.HomePolicyChangeLog.query.filter_by(
            home_policy_id=current.home_policy_id
        ).order_by(models.HomePolicyChangeLog.id.desc()).first()
        return latest is not None and latest.id == change_log_id

    @staticmethod
    def undo_change_log(change_log_id: int) -> None:
        """Restore before_state onto the HomePolicyDetail row and delete the log.

        Caller must confirm is_latest_change_log() first — reversing anything but the
        most recent change log would clobber whatever a newer one did on top of it.
        Does not commit; caller controls the transaction.
        """
        log_row = models.HomePolicyChangeLog.query.get(change_log_id)
        if not log_row:
            return
        if log_row.before_state is None:
            db.session.delete(log_row)
            return
        before = log_row.before_state
        if before.get("policy_type") is None:
            # before_state means no HomePolicyDetail row existed yet — this change log
            # created the row from scratch, so undo removes it rather than nulling out
            # policy_type (a NOT NULL column).
            detail = models.HomePolicyDetail.query.filter_by(home_policy_id=log_row.home_policy_id).first()
            if detail is not None:
                db.session.delete(detail)
        else:
            HomePolicyStateService.apply_state(log_row.home_policy_id, before)
        db.session.delete(log_row)
