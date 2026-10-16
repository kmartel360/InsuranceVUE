"""Convert a legacy AutoCoverage (JSON blob) policy into the new Auto Policy module.

Implements the "Phase 6 — Coverage Setup Flow" from design_docs/auto_policy/AUTO_POLICY_MODULE_PLAN.md:
legacy policies are converted on-demand (no bulk migration) the first time a
broker opens coverage for a policy whose `Policy.auto_policy_id` is still null.

Accident Benefits are intentionally NOT migrated field-by-field: the legacy
`OntarioAccidentBenefits` shape (boolean + free-amount pairs) doesn't map
cleanly onto the new module's fixed-tier `AccidentBenefitsOptions`, and
guessing the nearest tier risks silently misstating coverage. The converted
policy gets the mandatory base Accident Benefits row only; the broker must
re-enter any optional benefits via Edit Assets using the legacy page/documents
as reference.
"""
import uuid
from datetime import date

from app.extensions import db
import models
from app.services.auto_policy.state_service import AutoPolicyStateService


def _coverage(code, limit_amount=None, deductible=None, is_waived=False):
    return {
        "coverage_code": code,
        "limit_amount": limit_amount,
        "deductible": deductible,
        "is_waived": is_waived,
        "endorsements": [],
        "notes": None,
    }


def _legacy_vehicle_to_state(v: dict) -> dict:
    """Map one legacy OntarioVehicle dict to the AutoPolicyStateService vehicle shape."""
    coverages = [
        _coverage("tpl", limit_amount=v.get("liability_limit"), is_waived=v.get("liability_limit") is None),
        _coverage("dcpd",
                   deductible=v.get("dcpd_deductible") if v.get("dcpd_deductible") not in (None, "none") else None,
                   is_waived=v.get("dcpd_deductible") in (None, "none")),
        _coverage("uninsured"),
        # Mandatory base benefit only — optional tiers need manual review, see module docstring.
        _coverage("accident_benefits"),
    ]

    cap_type = v.get("collision_all_perils_type")
    if cap_type in ("collision", "all_perils"):
        coverages.append(_coverage(cap_type, deductible=v.get("collision_all_perils_deductible")))

    cs_type = v.get("comp_specified_type")
    if cs_type in ("comprehensive", "specified_perils"):
        coverages.append(_coverage(cs_type, deductible=v.get("comp_specified_deductible")))

    if v.get("opcf_5a"):
        coverages.append(_coverage("opcf_5a"))
    if v.get("opcf_20"):
        coverages.append(_coverage("loss_of_use", limit_amount=v.get("opcf_20_limit")))
    if v.get("opcf_23a"):
        coverages.append(_coverage("opcf_23a"))
    if v.get("opcf_43"):
        coverages.append(_coverage("opcf_43", limit_amount=v.get("opcf_43_months")))
    if v.get("opcf_44"):
        coverages.append(_coverage("opcf_44"))
    if v.get("accident_waiver"):
        coverages.append(_coverage("accident_forgiveness"))
    if v.get("minor_conviction_protection"):
        coverages.append(_coverage("conviction_protection"))

    return {
        "vehicle_uuid": v.get("id") or str(uuid.uuid4()),
        "year": v.get("year"),
        "make": v.get("make") or "",
        "model": v.get("model") or "",
        "vin": v.get("vin"),
        "ownership": v.get("ownership"),
        "purchase_date": v.get("purchase_date"),
        "purchase_condition": v.get("purchase_condition"),
        "km_at_purchase": v.get("km_at_purchase"),
        "lienholder_name": v.get("lienholder_name"),
        "lienholder_address": v.get("lienholder_address1"),
        "lienholder_city": v.get("lienholder_city"),
        "lienholder_province": v.get("lienholder_province"),
        "lienholder_postal": v.get("lienholder_postal_code"),
        "coverages": coverages,
    }


def convert_legacy_policy(policy_id: int) -> models.AutoPolicy:
    """Create (or reuse) the AutoPolicy for a Policy and, if it has no vehicles
    yet, import them from the legacy AutoCoverage.vehicles JSON. Idempotent —
    safe to call more than once, and never overwrites vehicles already entered
    on the new module (e.g. via a stub created by `_ensure_auto_policy_stub`).
    """
    policy = models.Policy.query.get(policy_id)
    if not policy:
        raise ValueError("Policy not found")

    if policy.auto_policy_id:
        auto_policy = models.AutoPolicy.query.get(policy.auto_policy_id)
        if not auto_policy:
            raise ValueError("Policy.auto_policy_id points to a missing AutoPolicy")
    else:
        client = models.Client.query.filter_by(customer_code=policy.client_customer_code).first()
        auto_policy = models.AutoPolicy(
            policy_number=policy.policy_number,
            insured_name=(client.name if client else None) or policy.client_customer_code,
            insurance_company_id=policy.insurance_company_id,
            start_date=policy.start_date,
            expiry_date=policy.expiry_date,
            premium=policy.premium,
            client_customer_code=policy.client_customer_code,
            linked_policy_id=policy.id,
            policy_status="active" if policy.issued_at is not None else "quote",
        )
        db.session.add(auto_policy)
        db.session.flush()
        policy.auto_policy_id = auto_policy.id

    has_vehicles = auto_policy.vehicles.filter_by(removed_date=None).count() > 0
    if not has_vehicles:
        legacy = models.AutoCoverage.query.filter_by(policy_id=policy_id).first()
        legacy_vehicles = (legacy.vehicles or []) if legacy else []
        if legacy_vehicles:
            after_state = {"vehicles": [_legacy_vehicle_to_state(v) for v in legacy_vehicles], "drivers": []}
            AutoPolicyStateService.apply_state(auto_policy.id, after_state, effective_date=policy.start_date or date.today())

    return auto_policy
