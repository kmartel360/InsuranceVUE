"""Verified Ontario Private Passenger Auto offering presets for the 11 carriers in docs/uw/.

Keyed by canonical insurance company names as stored in remote_dev_18's ``insurance_company`` table:
Aviva, CAA, Echelon, Economical Insurance, Intact, Jevco, Pafco, Pembridge, SGI, Unica, Wawanesa.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from .auto_offerings_catalogue import CANONICAL_OFFERING_BY_CODE, CANONICAL_OFFERING_ORDER


def _item(
    code: str,
    availability: str = "available",
    *,
    scope: str | None = None,
    carrier_form_code: str | None = None,
    carrier_label: str | None = None,
    limit_unit: str | None = None,
    allowed_limits: list[int] | None = None,
    limit_range: dict[str, int | None] | None = None,
    allowed_deductibles: list[int] | None = None,
    deductible_range: dict[str, int | None] | None = None,
    allowed_durations_months: list[int] | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    defn = CANONICAL_OFFERING_BY_CODE[code]
    return {
        "code": code,
        "availability": availability,
        "scope": scope or defn["default_scope"],
        "carrier_form_code": carrier_form_code,
        "carrier_label": carrier_label,
        "limit_unit": limit_unit or defn["limit_unit"],
        "allowed_limits": list(allowed_limits or []),
        "limit_range": dict(limit_range) if limit_range else None,
        "allowed_deductibles": list(allowed_deductibles or []),
        "deductible_range": dict(deductible_range) if deductible_range else None,
        "allowed_durations_months": list(allowed_durations_months or []),
        "notes": notes,
    }


def _bundle(
    code: str,
    label: str,
    bundle_kind: str,
    included_items: list[dict[str, Any]],
    *,
    carrier_form_code: str | None = None,
    applied_pak_codes: list[str] | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    return {
        "code": code,
        "carrier_form_code": carrier_form_code,
        "label": label,
        "bundle_kind": bundle_kind,
        "applied_pak_codes": list(applied_pak_codes or []),
        "included_items": [dict(entry) for entry in included_items],
        "notes": notes,
    }


def _build_profile(
    *,
    market_segment: str,
    policy_terms_months: list[int],
    ab_scope: str,
    ab_death_funeral_coupled: bool,
    notes: str,
    entries: list[dict[str, Any]],
    bundles: list[dict[str, Any]] | None = None,
    default_missing_status: str = "unavailable",
) -> dict[str, Any]:
    by_code = {entry["code"]: entry for entry in entries}
    ordered: list[dict[str, Any]] = []
    for code in CANONICAL_OFFERING_ORDER:
        if code in by_code:
            ordered.append(by_code[code])
        else:
            ordered.append(_item(code, default_missing_status))
    return {
        "market_segment": market_segment,
        "policy_terms_months": list(policy_terms_months),
        "ab_scope": ab_scope,
        "ab_death_funeral_coupled": ab_death_funeral_coupled,
        "offerings": ordered,
        "bundles": list(bundles or []),
        "notes": notes,
    }


_AVIVA_LIAB = [200_000, 300_000, 500_000, 1_000_000, 2_000_000, 3_000_000, 4_000_000, 5_000_000]
_AVIVA_PD_DED = [300, 500, 1_000, 1_500, 2_000, 2_500, 5_000, 7_500, 10_000]
_INTACT_PD_DED = [
    300, 500, 1_000, 1_500, 2_000, 2_500, 5_000, 7_500, 10_000, 15_000, 20_000, 25_000, 50_000, 100_000,
]
_JEVCO_LIAB = [200_000, 300_000, 500_000, 1_000_000, 2_000_000]
_JEVCO_PD_DED = [300, 500, 1_000, 1_500, 2_000, 2_500, 5_000]
_ECHELON_PD_DED = [300, 500, 750, 1_000, 1_250, 1_500, 1_750, 2_000, 2_250, 2_500]
_PAFCO_COLL_DED = [500, 750, 1_000, 1_250, 1_500, 1_750, 2_000, 2_250, 2_500]
_WAWANESA_LIAB = [500_000, 1_000_000, 2_000_000, 3_000_000, 4_000_000, 5_000_000]


CARRIER_PRESETS_BY_NAME: dict[str, dict[str, Any]] = {
    "Aviva": _build_profile(
        market_segment="standard",
        policy_terms_months=[6, 12],
        ab_scope="vehicle",
        ab_death_funeral_coupled=True,
        notes=(
            "Ontario Personal Lines Auto Manual (Update 99). Loss of Use and Non-Owned Auto "
            "are bundled via NPCF 20/27 or NPCF CSD (Worry Free Bundle); increased Death & Funeral "
            "optional AB limits must be purchased together."
        ),
        entries=[
            _item("tpl", allowed_limits=_AVIVA_LIAB),
            _item("accident_benefits", "built_in", notes="Base Med/Rehab/AC + optional SABS via OPCF 47R."),
            _item("dcpd", allowed_deductibles=[0, 300, 500, 1_000], notes="$0 standard; $300/$500/$1,000 optional deductibles."),
            _item("uninsured", "built_in"),
            _item("all_perils", allowed_deductibles=_AVIVA_PD_DED),
            _item("collision", allowed_deductibles=_AVIVA_PD_DED),
            _item("comprehensive", allowed_deductibles=_AVIVA_PD_DED),
            _item("specified_perils", allowed_deductibles=[300, 500, 1_000]),
            _item(
                "loss_of_use",
                "bundled_only",
                carrier_form_code="NPCF 20/27",
                carrier_label="Transportation Replacement (NPCF 20/27 or CSD)",
                allowed_limits=[2_000, 2_500, 5_000],
                notes="Not offered standalone; bundled in NPCF 20/27 or Worry Free Bundle (NPCF CSD).",
            ),
            _item(
                "opcf27",
                "bundled_only",
                carrier_form_code="NPCF 20/27",
                carrier_label="Non-Owned Auto Liability (NPCF 20/27 or CSD)",
                allowed_limits=[75_000, 100_000],
                allowed_deductibles=[500],
                notes="Fixed at $75,000 inside NPCF CSD; $500 deductible or lower Section 7 deductible; 30-day max.",
            ),
            _item("opcf_44", carrier_form_code="OPCF 44R", allowed_limits=_AVIVA_LIAB),
            _item("opcf_43", carrier_form_code="OPCF 43", allowed_durations_months=[48]),
            _item("opcf_43a", carrier_form_code="OPCF 43A", allowed_durations_months=[48]),
            _item("opcf_5", carrier_form_code="OPCF 5"),
            _item("opcf_23a", carrier_form_code="NPCF 23A", carrier_label="NPCF 23A - Lienholder Protection"),
            _item("opcf_28a", carrier_form_code="OPCF 28A"),
            _item("opcf48", carrier_form_code="OPCF 48"),
            _item("opcf_49", carrier_form_code="OPCF 49"),
            _item("opcf_47r", carrier_form_code="OPCF 47R", scope="policy"),
            _item("opcf_13c", carrier_form_code="OPCF 13C"),
            _item("opcf_16", carrier_form_code="OPCF 16 / 17", notes="Max 12 months suspension."),
            _item("opcf_19", carrier_form_code="OPCF 19"),
            _item("opcf_19a", carrier_form_code="OPCF 19A"),
            _item("opcf_38", carrier_form_code="OPCF 38", notes="Rating bands above $1,500 up to $3,501+."),
            _item("opcf_40", carrier_form_code="OPCF 40"),
            _item("opcf_3", carrier_form_code="OPCF 3", allowed_limits=[50_000]),
            _item("opcf_6a", carrier_form_code="OPCF 6A"),
            _item("opcf_8", carrier_form_code="OPCF 8"),
            _item("opcf_30", carrier_form_code="OPCF 30"),
            _item("accident_forgiveness", carrier_form_code="NPCF ARW", carrier_label="Accident Rating Waiver (NPCF ARW)"),
            _item("conviction_protection", carrier_form_code="NPCF CPE", carrier_label="Conviction Protector Endorsement (NPCF CPE)"),
            _item(
                "disappearing_deductible",
                carrier_form_code="NPCF DDE",
                carrier_label="Disappearing Deductible (NPCF DDE)",
                notes="20%/yr claim-free reduction to $0; eligible up to $1,000 Coll/Comp/AP deductibles.",
            ),
            _item("roadside_assistance", carrier_form_code="NPCF RPP", carrier_label="Satellite Roadside Assistance (NPCF RPP)"),
            _item("rideshare", carrier_form_code="NPCF 6U", carrier_label="Transportation Network Extended Coverage (NPCF 6U)"),
            _item("car_sharing", carrier_form_code="NPCF 5S", carrier_label="Vehicle Sharing System (NPCF 5S)", notes="Turo, Outdoorsy, ShiftRide."),
            _item("telematics", carrier_form_code="Aviva Journey", carrier_label="Aviva Journey Program"),
        ],
        bundles=[
            _bundle(
                "NPCF_20_27",
                "NPCF 20/27 - Transportation Replacement & Non-Owned Auto Bundle",
                "mandatory_bundle",
                [
                    {"coverage_code": "loss_of_use", "allowed_limits": [2_000, 2_500, 5_000]},
                    {"coverage_code": "opcf27", "allowed_limits": [75_000, 100_000]},
                ],
                carrier_form_code="NPCF 20/27",
                applied_pak_codes=["PAK6"],
                notes="Aviva bundles Transportation Replacement and Non-Owned Auto into a single endorsement.",
            ),
            _bundle(
                "NPCF_CSD",
                "Worry Free Bundle (NPCF CSD)",
                "fixed_package",
                [
                    {"coverage_code": "disappearing_deductible"},
                    {"coverage_code": "accident_forgiveness"},
                    {"coverage_code": "loss_of_use", "allowed_limits": [2_000, 2_500, 5_000]},
                    {"coverage_code": "opcf27", "fixed_limit": 75_000},
                ],
                carrier_form_code="NPCF CSD",
                notes="Max $1,000 Coll/Comp/AP deductible; NPCF 27 fixed at $75,000.",
            ),
        ],
    ),
    "CAA": _build_profile(
        market_segment="standard",
        policy_terms_months=[12],
        ab_scope="policy",
        ab_death_funeral_coupled=False,
        notes=(
            "CAA Ontario Automobile Insurance Manual. Specified Perils not listed for PPA; "
            "OPCF 27 and Optional AB are policy-level (must match across all CAA policies). "
            "Partial Accident Forgiveness is built in on renewal if CAA1 is not purchased."
        ),
        entries=[
            _item("tpl", allowed_limits=[200_000, 500_000, 1_000_000, 2_000_000], notes="Max $2,000,000."),
            _item("accident_benefits", "built_in", scope="policy", notes="Policy-level; optional ABs must match across all CAA policies."),
            _item("dcpd", notes="Standard DCPD; removable via OPCF 49."),
            _item("uninsured", "built_in"),
            _item("all_perils", deductible_range={"min": 500, "max": None}, notes="Standard min $500; MSRP mins $1,000/$5,000."),
            _item("collision", deductible_range={"min": 500, "max": None}, notes="Standard min $500; MSRP mins $1,000/$5,000."),
            _item("comprehensive", deductible_range={"min": 500, "max": None}, notes="Standard min $500; MSRP mins $1,000/$5,000."),
            _item("specified_perils", "unavailable", notes="Not listed under Coverage Available for Private Passenger."),
            _item("loss_of_use", carrier_form_code="OPCF 20", allowed_limits=[900, 1_200, 1_500, 2_000, 3_000, 4_000, 5_000], notes="No daily limitation."),
            _item("opcf27", carrier_form_code="OPCF 27", scope="policy", allowed_limits=[40_000, 50_000, 75_000, 100_000], notes="Policy-level for PPA."),
            _item("opcf_44", carrier_form_code="OPCF 44R", allowed_limits=[200_000, 500_000, 1_000_000, 2_000_000]),
            _item("opcf_43", carrier_form_code="OPCF 43", allowed_durations_months=[60]),
            _item("opcf_43a", carrier_form_code="OPCF 43A", allowed_durations_months=[60]),
            _item("opcf_5", carrier_form_code="OPCF 5"),
            _item("opcf_23a", carrier_form_code="OPCF 23A"),
            _item("opcf_28a", carrier_form_code="OPCF 28A"),
            _item("opcf48", carrier_form_code="OPCF 48"),
            _item("opcf_49", carrier_form_code="OPCF 49"),
            _item("opcf_47r", carrier_form_code="OPCF 47R", scope="policy"),
            _item("opcf_13c", carrier_form_code="OPCF 13C"),
            _item("opcf_16", carrier_form_code="OPCF 16 / 17", notes="Min 45 days; not available with CAA MyPace."),
            _item("opcf_19", carrier_form_code="OPCF 19"),
            _item("opcf_19a", carrier_form_code="OPCF 19A", notes="Waives deductible on total loss or entire theft."),
            _item("opcf_38", carrier_form_code="OPCF 38"),
            _item("opcf_40", carrier_form_code="OPCF 40", notes="Applies deductible to fire and entire theft."),
            _item("opcf_3", carrier_form_code="OPCF 3"),
            _item("opcf_6a", carrier_form_code="OPCF 6A"),
            _item("opcf_30", carrier_form_code="OPCF 30"),
            _item("accident_forgiveness", carrier_form_code="CAA1", carrier_label="Forgive & Forget (CAA1)", notes="Paid endorsement (free after 10 yrs claim-free with CAA); Partial Forgiveness built-in on renewal."),
            _item("conviction_protection", carrier_form_code="CAA MCP", carrier_label="Minor Conviction Protector (CAA MCP)"),
            _item("telematics", carrier_form_code="CAA Connect / MyPace", carrier_label="CAA Connect (UBI) / CAA MyPace", notes="Mutually exclusive with each other."),
        ],
        bundles=[
            _bundle(
                "CAA_ENDORSEMENT_BUNDLE",
                "Endorsement Bundling (10% Credit)",
                "discount_bundle",
                [
                    {"coverage_code": "loss_of_use"},
                    {"coverage_code": "opcf27"},
                    {"coverage_code": "opcf_43"},
                    {"coverage_code": "opcf_43a"},
                ],
                carrier_form_code="OPCF 20/27/43/43A",
                applied_pak_codes=["PAK3", "PAK5", "PAK6"],
                notes="Any 2+ of OPCF 20, 27, 43/43A earn a 10% credit on each endorsement while keeping standalone limits.",
            ),
        ],
    ),
    "Echelon": _build_profile(
        market_segment="non_standard",
        policy_terms_months=[6, 12],
        ab_scope="policy",
        ab_death_funeral_coupled=False,
        notes=(
            "Echelon ON Private Passenger Rate Manual (non-standard market). Max $2M Liability; "
            "deductibles available above $2,500 in $250 increments; ECH APE & ECH CPE discontinued (grandfathered only)."
        ),
        entries=[
            _item("tpl", limit_range={"min": 200_000, "max": 2_000_000}, notes="Max $2,000,000."),
            _item("accident_benefits", "built_in", scope="policy", notes="Policy-level; optional ABs must match across all Echelon policies."),
            _item("dcpd", notes="No DCPD deductible schedule listed; removable via OPCF 49."),
            _item("uninsured", "built_in"),
            _item("all_perils", allowed_deductibles=_ECHELON_PD_DED, deductible_range={"min": 300, "max": None, "increment": 250}),
            _item("collision", allowed_deductibles=_ECHELON_PD_DED, deductible_range={"min": 300, "max": None, "increment": 250}),
            _item("comprehensive", allowed_deductibles=_ECHELON_PD_DED, deductible_range={"min": 300, "max": None, "increment": 250}),
            _item("specified_perils", allowed_deductibles=_ECHELON_PD_DED, deductible_range={"min": 300, "max": None, "increment": 250}),
            _item("loss_of_use", carrier_form_code="OPCF 20", allowed_limits=[900, 1_200, 1_500]),
            _item("opcf27", carrier_form_code="OPCF 27", allowed_limits=[50_000], notes="Max $50,000; 30-day max rental."),
            _item("opcf_44", carrier_form_code="OPCF 44R", limit_range={"min": 200_000, "max": 2_000_000}),
            _item("opcf_43", carrier_form_code="OPCF 43", allowed_durations_months=[24]),
            _item("opcf_43a", carrier_form_code="OPCF 43A", allowed_durations_months=[24]),
            _item("opcf_5", carrier_form_code="OPCF 5"),
            _item("opcf_23a", carrier_form_code="OPCF 23A"),
            _item("opcf_28a", carrier_form_code="OPCF 28A"),
            _item("opcf48", carrier_form_code="OPCF 48"),
            _item("opcf_49", carrier_form_code="OPCF 49"),
            _item("opcf_47r", carrier_form_code="OPCF 47R", scope="policy"),
            _item("opcf_13c", carrier_form_code="OPCF 13C"),
            _item("opcf_19", carrier_form_code="OPCF 19"),
            _item("opcf_38", carrier_form_code="OPCF 38"),
            _item("opcf_40", carrier_form_code="OPCF 40"),
            _item("opcf_6a", carrier_form_code="OPCF 6A"),
            _item("opcf_8", carrier_form_code="OPCF 8", notes="Snowplows only; UW referral required."),
            _item("opcf_30", carrier_form_code="OPCF 30"),
            _item("opcf_31", carrier_form_code="OPCF 31"),
            _item("opcf_46", carrier_form_code="OPCF 46", scope="operator"),
            _item("accident_forgiveness", "grandfathered", carrier_form_code="ECH APE", carrier_label="Accident Protection Endorsement (Discontinued)", notes="Grandfathered only for existing protected claims."),
            _item("conviction_protection", "grandfathered", carrier_form_code="ECH CPE", carrier_label="Conviction Protection Endorsement (Discontinued)", notes="Grandfathered only for existing protected convictions."),
        ],
    ),
    "Economical Insurance": _build_profile(
        market_segment="standard",
        policy_terms_months=[12],
        ab_scope="vehicle",
        ab_death_funeral_coupled=False,
        notes=(
            "Economical (Definity) ON Auto Product Manual. Proprietary NPCFs replace OPCF 16/17 (NPCF CS), "
            "OPCF 20 (NPCF TR, day-based 30/45/60 days), OPCF 27 (NPCF DN), and OPCF 43/43A (NPCF DW/EDW). "
            "Accident Forgiveness (Driving Record Protector) is built in."
        ),
        entries=[
            _item("tpl", limit_range={"min": 200_000, "max": 2_000_000}, notes="Max $2,000,000 on standalone PPA."),
            _item("accident_benefits", "built_in", scope="vehicle"),
            _item("dcpd", allowed_deductibles=[0], notes="$0 base; higher deductible tiers available."),
            _item("uninsured", "built_in"),
            _item("all_perils", deductible_range={"min": 500, "max": None}, notes="$500 base; MSRP mins $2,000/$5,000."),
            _item("collision", deductible_range={"min": 500, "max": None}, notes="$500 base; MSRP mins $2,000/$5,000."),
            _item("comprehensive", deductible_range={"min": 500, "max": None}, notes="$500 base; MSRP mins $2,000/$5,000."),
            _item("specified_perils", deductible_range={"min": 500, "max": None}, notes="$500 base; MSRP mins $2,000/$5,000."),
            _item(
                "loss_of_use",
                carrier_form_code="NPCF TR",
                carrier_label="Transportation Replacement (NPCF TR)",
                limit_unit="days",
                allowed_limits=[30, 45, 60],
                notes="Day-based limits (30/45/60 days) with no stated dollar cap; capped at 30 days in Protection Plus.",
            ),
            _item(
                "opcf27",
                carrier_form_code="NPCF DN",
                carrier_label="Damage to Non-Owned Automobiles (NPCF DN)",
                scope="policy",
                notes="Follows insured vehicle Section 7 coverage & deductible; capped at 30 days in Protection Plus.",
            ),
            _item("opcf_44", carrier_form_code="OPCF 44R", limit_range={"min": 200_000, "max": 2_000_000}),
            _item("opcf_43", carrier_form_code="NPCF DW", carrier_label="Depreciation Waiver (NPCF DW)", allowed_durations_months=[36, 48, 60], notes="3, 4, or 5 policy terms depending on model year at purchase."),
            _item("opcf_43a", carrier_form_code="NPCF DW(L)", carrier_label="Depreciation Waiver for Lessee (NPCF DW(L))", allowed_durations_months=[36, 48, 60]),
            _item(
                "replacement_cost_extension",
                carrier_form_code="NPCF EDW / EDW(L)",
                carrier_label="Extended Depreciation Waiver - Used/Demo (NPCF EDW)",
                allowed_durations_months=[24],
                notes="2 policy terms for used or demonstrator vehicles within 1 model year old.",
            ),
            _item("opcf_2", "built_in", carrier_form_code="OPCF 2", scope="policy", notes="Automatically read in."),
            _item("opcf_3", carrier_form_code="OPCF 3", allowed_limits=[30_000]),
            _item("opcf_5", carrier_form_code="OPCF 5"),
            _item("opcf_6a", carrier_form_code="OPCF 6A"),
            _item("opcf_13c", carrier_form_code="OPCF 13C", notes="Only with Comprehensive deductible < $1,000."),
            _item("opcf_16", carrier_form_code="NPCF CS", carrier_label="Coverage Suspension (NPCF CS)"),
            _item("opcf_23a", carrier_form_code="OPCF 23A"),
            _item("opcf_28a", carrier_form_code="OPCF 28A", scope="policy"),
            _item("opcf_35", carrier_form_code="OPCF 35", allowed_limits=[50], notes="$50/occurrence, max 4/yr; standalone or Protection Plus."),
            _item("opcf_47r", carrier_form_code="OPCF 47R", scope="policy"),
            _item("opcf48", carrier_form_code="OPCF 48"),
            _item("opcf_49", carrier_form_code="OPCF 49"),
            _item("accident_forgiveness", "built_in", carrier_label="Driving Record Protector", notes="Built-in protection for 1st chargeable accident on DR 6/8/9."),
            _item("conviction_protection", carrier_form_code="NPCF CRP", carrier_label="Conviction Rating Protector (NPCF CRP)", scope="operator"),
            _item("deductible_waiver", carrier_form_code="NPCF HRD", carrier_label="Hit & Run Deductible Waiver (NPCF HRD)", allowed_limits=[1_000]),
            _item("rideshare", carrier_form_code="NPCF RW", carrier_label="Ridesharing Waiver (NPCF RW)"),
            _item("goods_delivery", carrier_form_code="NPCF GDW", carrier_label="Goods Delivery Waiver (NPCF GDW)"),
            _item("car_sharing", "built_in", carrier_label="Turo Car Sharing (Permitted Use)", notes="Up to 4 vehicles on Turo under Business use; no separate form."),
        ],
        bundles=[
            _bundle(
                "PROTECTION_PLUS",
                "Protection Plus",
                "fixed_package",
                [
                    {"coverage_code": "loss_of_use", "fixed_limit": 30, "limit_unit": "days"},
                    {"coverage_code": "opcf27", "notes": "NPCF DN capped at 30 days/occurrence."},
                    {"coverage_code": "opcf_35", "fixed_limit": 50},
                    {"coverage_code": "deductible_waiver", "fixed_limit": 1_000},
                ],
                carrier_form_code="Protection Plus",
                applied_pak_codes=["PAK7"],
                notes="Combines NPCF TR (30 days), NPCF DN (30 days), OPCF 35 ($50), and NPCF HRD ($1,000).",
            ),
        ],
    ),
    "Intact": _build_profile(
        market_segment="standard",
        policy_terms_months=[12],
        ab_scope="vehicle",
        ab_death_funeral_coupled=False,
        notes=(
            "Intact ON Personal Insurance Auto Manual. 12-month term only; Liability up to $5M; "
            "Physical Damage deductibles $300 to $100,000. Personal Lines PPA uses Roadside Assistance "
            "(OPCF 35 is Commercial Lines PPA only)."
        ),
        entries=[
            _item("tpl", allowed_limits=_AVIVA_LIAB),
            _item("accident_benefits", "built_in", scope="vehicle"),
            _item("dcpd", allowed_deductibles=[0, 300, 500]),
            _item("uninsured", "built_in"),
            _item("all_perils", allowed_deductibles=_INTACT_PD_DED),
            _item("collision", allowed_deductibles=_INTACT_PD_DED),
            _item("comprehensive", allowed_deductibles=_INTACT_PD_DED),
            _item("specified_perils", allowed_deductibles=_INTACT_PD_DED),
            _item("loss_of_use", carrier_form_code="OPCF 20", allowed_limits=[1_000, 1_500, 3_000, 5_000], notes="Fixed at $3,000 inside Plus Pac C/D/E."),
            _item("opcf27", carrier_form_code="OPCF 27", allowed_limits=[75_000, 100_000], allowed_deductibles=[500], notes="Fixed at $75,000 inside Plus Pac C/D/E; 30 days."),
            _item("opcf_44", carrier_form_code="OPCF 44R", allowed_limits=_AVIVA_LIAB),
            _item("opcf_43", carrier_form_code="OPCF 43", allowed_durations_months=[24, 48]),
            _item("opcf_43a", carrier_form_code="OPCF 43A", allowed_durations_months=[24, 48]),
            _item("opcf_2", "built_in", carrier_form_code="OPCF 2", scope="policy"),
            _item("opcf_3", carrier_form_code="OPCF 3"),
            _item("opcf_5", carrier_form_code="OPCF 5"),
            _item("opcf_6a", carrier_form_code="OPCF 6A"),
            _item("opcf_8", carrier_form_code="OPCF 8"),
            _item("opcf_13c", carrier_form_code="OPCF 13C"),
            _item("opcf_16", carrier_form_code="OPCF 16 / 17"),
            _item("opcf_19", carrier_form_code="OPCF 19"),
            _item("opcf_19a", carrier_label="Agreed Value Plus", notes="For PPA valued $100,000+; OPCF 19A is Antique/Classic only."),
            _item("opcf_23a", carrier_form_code="OPCF 23A"),
            _item("opcf_28", carrier_form_code="OPCF 28"),
            _item("opcf_28a", carrier_form_code="OPCF 28A", scope="policy"),
            _item("opcf_31", carrier_form_code="OPCF 31"),
            _item("opcf_35", "unavailable", notes="Commercial Lines PPA only; Personal Lines uses Roadside Assistance."),
            _item("opcf_38", carrier_form_code="OPCF 38", limit_range={"min": 1_500, "max": 10_000}),
            _item("opcf_40", carrier_form_code="OPCF 40"),
            _item("opcf_47r", carrier_form_code="OPCF 47R", scope="policy"),
            _item("opcf48", carrier_form_code="OPCF 48"),
            _item("opcf_49", carrier_form_code="OPCF 49"),
            _item("accident_forgiveness", carrier_label="Responsible Driver Guarantee", notes="Paid endorsement; plus built-in DR 5 floor on renewal."),
            _item("conviction_protection", carrier_label="Minor Conviction Protection Endorsement"),
            _item("deductible_waiver", carrier_label="Claims Advantage", allowed_limits=[1_000], notes="Waives deductible on total loss or hit-and-run > $1,000 + mass evacuation $50/day up to 30 days."),
            _item("roadside_assistance", carrier_label="Roadside Assistance Endorsement", notes="Max 4 events/yr; $150/event, $600/yr reimbursement cap."),
            _item("telematics", carrier_label="my Drive (Added Value)", notes="10% activation discount; -25% to +25% renewal factor."),
        ],
        bundles=[
            _bundle(
                "PLUS_PAC_C",
                "Plus Pac - Option C (With Roadside, 24 mo)",
                "fixed_package",
                [
                    {"coverage_code": "loss_of_use", "fixed_limit": 3_000},
                    {"coverage_code": "opcf27", "fixed_limit": 75_000},
                    {"coverage_code": "roadside_assistance"},
                    {"coverage_code": "opcf_43", "fixed_duration_months": 24},
                    {"coverage_code": "opcf_43a", "fixed_duration_months": 24},
                ],
                carrier_form_code="Plus Pac C",
                applied_pak_codes=["PAK8"],
                notes="Personal Lines PPA bundle including 24-month OPCF 43/43A.",
            ),
            _bundle(
                "PLUS_PAC_D",
                "Plus Pac - Option D (With Roadside)",
                "fixed_package",
                [
                    {"coverage_code": "loss_of_use", "fixed_limit": 3_000},
                    {"coverage_code": "opcf27", "fixed_limit": 75_000},
                    {"coverage_code": "roadside_assistance"},
                ],
                carrier_form_code="Plus Pac D",
                applied_pak_codes=["PAK7"],
                notes="Personal Lines PPA bundle without Waiver of Depreciation.",
            ),
            _bundle(
                "PLUS_PAC_E",
                "Plus Pac - Option E (With Roadside, 48 mo)",
                "fixed_package",
                [
                    {"coverage_code": "loss_of_use", "fixed_limit": 3_000},
                    {"coverage_code": "opcf27", "fixed_limit": 75_000},
                    {"coverage_code": "roadside_assistance"},
                    {"coverage_code": "opcf_43", "fixed_duration_months": 48},
                    {"coverage_code": "opcf_43a", "fixed_duration_months": 48},
                ],
                carrier_form_code="Plus Pac E",
                applied_pak_codes=["PAK8"],
                notes="Personal Lines PPA bundle including 48-month OPCF 43/43A.",
            ),
            _bundle(
                "PROTECTOR_PACKAGE",
                "The Protector Package (Built-In)",
                "fixed_package",
                [
                    {"coverage_code": "collision", "notes": "$200 tire blow-out ($0 ded) + $1,000 collision contents."},
                ],
                carrier_form_code="Protector Package",
                notes="Built-in $0 package on PPA carrying Collision or All Perils.",
            ),
        ],
    ),
    "Jevco": _build_profile(
        market_segment="non_standard",
        policy_terms_months=[6, 12],
        ab_scope="vehicle",
        ab_death_funeral_coupled=False,
        notes=(
            "Jevco ON Personal Insurance Auto Manual (Intact non-standard subsidiary). "
            "Max $2M Liability; single-tier OPCF 20 ($1,500) & OPCF 27 ($75,000) standalone or in Plus Pak; "
            "explicitly no Accident Forgiveness."
        ),
        entries=[
            _item("tpl", allowed_limits=_JEVCO_LIAB),
            _item("accident_benefits", "built_in", scope="vehicle"),
            _item("dcpd", allowed_deductibles=[0, 300, 500]),
            _item("uninsured", "built_in"),
            _item("all_perils", allowed_deductibles=_JEVCO_PD_DED),
            _item("collision", allowed_deductibles=_JEVCO_PD_DED),
            _item("comprehensive", allowed_deductibles=_JEVCO_PD_DED),
            _item("specified_perils", allowed_deductibles=_JEVCO_PD_DED),
            _item("loss_of_use", carrier_form_code="OPCF 20", allowed_limits=[1_500]),
            _item("opcf27", carrier_form_code="OPCF 27", allowed_limits=[75_000], allowed_deductibles=[500], notes="30 consecutive days."),
            _item("opcf_44", carrier_form_code="OPCF 44R", allowed_limits=_JEVCO_LIAB),
            _item("opcf_43", carrier_form_code="OPCF 43", allowed_durations_months=[24]),
            _item("opcf_43a", carrier_form_code="OPCF 43A", allowed_durations_months=[24]),
            _item("opcf_5", carrier_form_code="OPCF 5"),
            _item("opcf_13c", carrier_form_code="OPCF 13C"),
            _item("opcf_23a", carrier_form_code="OPCF 23A"),
            _item("opcf_28a", carrier_form_code="OPCF 28A", scope="policy"),
            _item("opcf_30", carrier_form_code="OPCF 30"),
            _item("opcf_38", carrier_form_code="OPCF 38", limit_range={"min": 1_500, "max": 3_000}, notes="Max $3,000 agreed limit."),
            _item("opcf_40", carrier_form_code="OPCF 40"),
            _item("opcf_47r", carrier_form_code="OPCF 47R", scope="policy"),
            _item("opcf48", carrier_form_code="OPCF 48"),
            _item("opcf_49", carrier_form_code="OPCF 49"),
            _item("accident_forgiveness", "unavailable", notes="Explicitly no accident forgiveness."),
        ],
        bundles=[
            _bundle(
                "PLUS_PAK",
                "Plus Pak - Physical Damage Extension Package",
                "fixed_package",
                [
                    {"coverage_code": "loss_of_use", "fixed_limit": 1_500},
                    {"coverage_code": "opcf27", "fixed_limit": 75_000},
                ],
                carrier_form_code="Plus Pak",
                applied_pak_codes=["PAK6"],
                notes="$140/yr bundle combining OPCF 20 ($1,500) and OPCF 27 ($75,000, $500 AP ded, 30 days).",
            ),
        ],
    ),
    "Pafco": _build_profile(
        market_segment="non_standard",
        policy_terms_months=[6, 12],
        ab_scope="policy",
        ab_death_funeral_coupled=False,
        notes=(
            "Pafco ON Auto Underwriting Manual (non-standard market). Max $2M Liability; "
            "OPCF 20 capped at $1,200; OPCF 27 capped at $50,000; OPCF 43/43A 24 months (CLEAR RG <= 50). "
            "No proprietary protections or bundles."
        ),
        entries=[
            _item("tpl", allowed_limits=_JEVCO_LIAB),
            _item("accident_benefits", "built_in", scope="policy", notes="Applied to highest-rated / highest AB RG vehicle."),
            _item("dcpd", allowed_deductibles=[0, 300, 500]),
            _item("uninsured", "built_in"),
            _item("all_perils", allowed_deductibles=_PAFCO_COLL_DED, deductible_range={"min": 500, "max": None, "increment": 250}),
            _item("collision", allowed_deductibles=_PAFCO_COLL_DED, deductible_range={"min": 500, "max": None, "increment": 250}),
            _item("comprehensive", allowed_deductibles=_ECHELON_PD_DED, deductible_range={"min": 300, "max": None, "increment": 250}),
            _item("specified_perils", allowed_deductibles=_ECHELON_PD_DED, deductible_range={"min": 300, "max": None, "increment": 250}),
            _item("loss_of_use", carrier_form_code="OPCF 20", allowed_limits=[900, 1_200]),
            _item("opcf27", carrier_form_code="OPCF 27", allowed_limits=[40_000, 50_000], notes="30-day max rental."),
            _item("opcf_44", carrier_form_code="OPCF 44R", allowed_limits=_JEVCO_LIAB),
            _item("opcf_43", carrier_form_code="OPCF 43", allowed_durations_months=[24], notes="CLEAR Collision RG <= 50."),
            _item("opcf_43a", carrier_form_code="OPCF 43A", allowed_durations_months=[24], notes="CLEAR Collision RG <= 50."),
            _item("opcf_3", carrier_form_code="OPCF 3"),
            _item("opcf_5", carrier_form_code="OPCF 5"),
            _item("opcf_6a", carrier_form_code="OPCF 6A"),
            _item("opcf_13c", carrier_form_code="OPCF 13C", notes="Not permitted with All Perils."),
            _item("opcf_16", carrier_form_code="OPCF 16 / 17"),
            _item("opcf_19", carrier_form_code="OPCF 19"),
            _item("opcf_23a", carrier_form_code="OPCF 23A"),
            _item("opcf_25a", carrier_form_code="OPCF 25A"),
            _item("opcf_28a", carrier_form_code="OPCF 28A"),
            _item("opcf_30", carrier_form_code="OPCF 30"),
            _item("opcf_38", carrier_form_code="OPCF 38"),
            _item("opcf_40", carrier_form_code="OPCF 40"),
            _item("opcf_47r", carrier_form_code="OPCF 47 / 47R", scope="policy"),
            _item("opcf48", carrier_form_code="OPCF 48"),
            _item("opcf_49", carrier_form_code="OPCF 49"),
        ],
    ),
    "Pembridge": _build_profile(
        market_segment="standard",
        policy_terms_months=[6, 12],
        ab_scope="policy",
        ab_death_funeral_coupled=False,
        notes=(
            "Pembridge Ontario Auto Manual. Liability $1M-$2M; 36-month OPCF 43/43A; "
            "built-in Claims Forgiveness Program; standalone OPCF 20 ($1,200-$5,000) & OPCF 27 ($40k-$100k); "
            "no Conviction Protection or endorsement bundles."
        ),
        entries=[
            _item("tpl", allowed_limits=[1_000_000, 2_000_000], notes="$1M-$2M PPA offering; OPCF 44R also lists $200k/$300k/$500k/$750k."),
            _item("accident_benefits", "built_in", scope="policy", notes="Optional AB applied to highest-rated vehicle."),
            _item("dcpd", deductible_range={"min": 0, "max": 2_000}),
            _item("uninsured", "built_in"),
            _item("all_perils", deductible_range={"min": 500, "max": 5_000}, notes="Glass repair $0 deductible if Comp/AP deductible <= $500."),
            _item("collision", deductible_range={"min": 500, "max": 5_000}),
            _item("comprehensive", deductible_range={"min": 500, "max": 5_000}, notes="Glass repair $0 deductible if Comp/AP deductible <= $500."),
            _item("specified_perils", deductible_range={"min": 500, "max": 5_000}),
            _item("loss_of_use", carrier_form_code="OPCF 20", allowed_limits=[1_200, 1_500, 1_800, 2_000, 2_500, 5_000]),
            _item("opcf27", carrier_form_code="OPCF 27", allowed_limits=[40_000, 50_000, 75_000, 100_000], notes="30-day max per occurrence."),
            _item("opcf_44", carrier_form_code="OPCF 44R", allowed_limits=[200_000, 300_000, 500_000, 750_000, 1_000_000, 2_000_000]),
            _item("opcf_43", carrier_form_code="OPCF 43", allowed_durations_months=[36]),
            _item("opcf_43a", carrier_form_code="OPCF 43A", allowed_durations_months=[36]),
            _item("opcf_3", carrier_form_code="OPCF 3"),
            _item("opcf_5", carrier_form_code="OPCF 5"),
            _item("opcf_6a", carrier_form_code="OPCF 6A"),
            _item("opcf_13c", carrier_form_code="OPCF 13C"),
            _item("opcf_16", carrier_form_code="OPCF 16 / 17"),
            _item("opcf_19", carrier_form_code="OPCF 19"),
            _item("opcf_23a", carrier_form_code="OPCF 23A"),
            _item("opcf_25a", carrier_form_code="OPCF 25A", notes="Guidewire only."),
            _item("opcf_28a", carrier_form_code="OPCF 28A"),
            _item("opcf_30", carrier_form_code="OPCF 30"),
            _item("opcf_35", carrier_form_code="OPCF 35", allowed_limits=[50], notes="$50 for PPA; $500 for Motorhomes."),
            _item("opcf_38", carrier_form_code="OPCF 38"),
            _item("opcf_40", carrier_form_code="OPCF 40"),
            _item("opcf_47r", carrier_form_code="OPCF 47 / 47R", scope="policy"),
            _item("opcf48", carrier_form_code="OPCF 48"),
            _item("opcf_49", carrier_form_code="OPCF 49"),
            _item("accident_forgiveness", "built_in", carrier_label="Claims Forgiveness Program", notes="Built-in vehicle-level forgiveness program when qualified."),
            _item("rideshare", carrier_form_code="NPCF 6U", carrier_label="Transportation Network Activity (NPCF 6U)", notes="Guidewire only."),
            _item("telematics", carrier_label="My_BRIDGE", notes="10% enrolment discount; earned renewal discount."),
        ],
    ),
    "SGI": _build_profile(
        market_segment="standard",
        policy_terms_months=[12],
        ab_scope="vehicle",
        ab_death_funeral_coupled=False,
        notes=(
            "SGI CANADA ON Personal Auto Manual. 12-month term only; Liability $1M/$2M standard "
            "($200k/$300k/$500k/$3M/$4M/$5M referral); 2-stage paid Accident Forgiveness (NPCF 1 -> NPCF 2); "
            "Additional Physical Damage Bundles 1-3 (25%/33% discount)."
        ),
        entries=[
            _item("tpl", allowed_limits=_AVIVA_LIAB, notes="$1M/$2M broker-bindable; $200k/$300k/$500k/$3M/$4M/$5M referral."),
            _item("accident_benefits", "built_in", scope="vehicle", notes="Guidewire offers a 1-click Basic AB Bundle restoring pre-reform benefits."),
            _item("dcpd", deductible_range={"min": 0, "max": 10_000}),
            _item("uninsured", "built_in"),
            _item("all_perils", deductible_range={"min": 500, "max": 10_000}),
            _item("collision", deductible_range={"min": 500, "max": 10_000}),
            _item("comprehensive", deductible_range={"min": 300, "max": 10_000}, notes="$500 standard."),
            _item("specified_perils", deductible_range={"min": 300, "max": 10_000}, notes="$500 standard."),
            _item("loss_of_use", carrier_form_code="OPCF 20", allowed_limits=[1_000, 1_200, 1_500, 2_000, 3_000]),
            _item("opcf27", carrier_form_code="OPCF 27", allowed_limits=[50_000, 75_000], allowed_deductibles=[500], notes="30 days/year."),
            _item("opcf_44", carrier_form_code="OPCF 44R", allowed_limits=_AVIVA_LIAB),
            _item("opcf_43", carrier_form_code="OPCF 43", allowed_durations_months=[24, 48]),
            _item("opcf_43a", carrier_form_code="OPCF 43A", allowed_durations_months=[24, 48]),
            _item("opcf_3", carrier_form_code="OPCF 3", scope="policy", allowed_limits=[40_000]),
            _item("opcf_5", carrier_form_code="OPCF 5"),
            _item("opcf_6a", carrier_form_code="OPCF 6A"),
            _item("opcf_13c", carrier_form_code="OPCF 13C", notes="Only with deductible <= $1,000."),
            _item("opcf_16", carrier_form_code="OPCF 16 / 17"),
            _item("opcf_19", carrier_form_code="OPCF 19"),
            _item("opcf_23a", carrier_form_code="OPCF 23A"),
            _item("opcf_28a", carrier_form_code="OPCF 28A"),
            _item("opcf_38", carrier_form_code="OPCF 38", limit_range={"min": 1_500, "max": 10_000}),
            _item("opcf_40", carrier_form_code="OPCF 40"),
            _item("opcf_47r", carrier_form_code="OPCF 47R", scope="policy"),
            _item("opcf48", carrier_form_code="OPCF 48"),
            _item("opcf_49", carrier_form_code="OPCF 49"),
            _item("accident_forgiveness", carrier_form_code="NPCF 1 / NPCF 2", carrier_label="Accident Forgiveness (NPCF 1 -> NPCF 2)", notes="NPCF 1 pre-loss ($75 / $105 w/ 05-06) transitions to NPCF 2 post-loss for 6 years."),
        ],
        bundles=[
            _bundle(
                "PHYS_DAM_BUNDLE_1",
                "Additional Physical Damage Bundle 1 (25% off)",
                "discount_bundle",
                [
                    {"coverage_code": "loss_of_use", "allowed_limits": [1_000, 1_200, 1_500, 2_000, 3_000]},
                    {"coverage_code": "opcf27", "allowed_limits": [50_000, 75_000]},
                ],
                carrier_form_code="Bundle 1",
                applied_pak_codes=["PAK6"],
                notes="Priced at 75% of unbundled OPCF 20 + OPCF 27 premiums.",
            ),
            _bundle(
                "PHYS_DAM_BUNDLE_2",
                "Additional Physical Damage Bundle 2 - Owned (33% off)",
                "discount_bundle",
                [
                    {"coverage_code": "loss_of_use", "allowed_limits": [1_000, 1_200, 1_500, 2_000, 3_000]},
                    {"coverage_code": "opcf27", "allowed_limits": [50_000, 75_000]},
                    {"coverage_code": "opcf_43", "allowed_durations_months": [24, 48]},
                ],
                carrier_form_code="Bundle 2",
                applied_pak_codes=["PAK5"],
                notes="Priced at 67% of unbundled OPCF 20 + OPCF 27 + OPCF 43 premiums.",
            ),
            _bundle(
                "PHYS_DAM_BUNDLE_3",
                "Additional Physical Damage Bundle 3 - Leased (33% off)",
                "discount_bundle",
                [
                    {"coverage_code": "loss_of_use", "allowed_limits": [1_000, 1_200, 1_500, 2_000, 3_000]},
                    {"coverage_code": "opcf27", "allowed_limits": [50_000, 75_000]},
                    {"coverage_code": "opcf_43a", "allowed_durations_months": [24, 48]},
                ],
                carrier_form_code="Bundle 3",
                applied_pak_codes=["PAK5"],
                notes="Priced at 67% of unbundled OPCF 20 + OPCF 27 + OPCF 43A premiums.",
            ),
        ],
    ),
    "Unica": _build_profile(
        market_segment="standard",
        policy_terms_months=[12],
        ab_scope="hybrid",
        ab_death_funeral_coupled=True,
        notes=(
            "Unica ON Personal Insurance Auto Manual. 12-month term only; OPCF 20 up to $8,000; "
            "OPCF 27 covers up to 45 consecutive days; OPCF 43/43A offers 24 or 60 months standalone "
            "(24 months in Packages B/C); Increased Death & Funeral optional AB are combined."
        ),
        entries=[
            _item("tpl", limit_range={"min": 200_000, "max": 2_000_000}, notes="OPCF 44R schedule lists $500k/$1M/$2M."),
            _item("accident_benefits", "built_in", scope="policy", notes="Hybrid scope: major upgrades policy-level; others vehicle-level."),
            _item("dcpd", notes="Removable via OPCF 49."),
            _item("uninsured", "built_in"),
            _item("all_perils", deductible_range={"min": 300, "max": None}, notes="Value/experience minimums: $300/$500/$1,000/$2,500/$5,000."),
            _item("collision", deductible_range={"min": 300, "max": None}, notes="Value/experience minimums: $300/$500/$1,000/$2,500/$5,000."),
            _item("comprehensive", deductible_range={"min": 300, "max": None}),
            _item("specified_perils", deductible_range={"min": 300, "max": None}),
            _item("loss_of_use", carrier_form_code="OPCF 20", allowed_limits=[1_000, 1_200, 1_500, 2_000, 2_500, 3_000, 3_500, 5_000, 7_500, 8_000]),
            _item("opcf27", carrier_form_code="OPCF 27", allowed_limits=[45_000, 46_000, 47_000, 48_000, 49_000, 50_000, 75_000, 100_000], notes="45 consecutive days."),
            _item("opcf_44", carrier_form_code="OPCF 44R", allowed_limits=[500_000, 1_000_000, 2_000_000]),
            _item("opcf_43", carrier_form_code="OPCF 43", allowed_durations_months=[24, 60], notes="24 or 60 months standalone; 24 months in Package C."),
            _item("opcf_43a", carrier_form_code="OPCF 43A", allowed_durations_months=[24, 60], notes="24 or 60 months standalone; 24 months in Package B."),
            _item("opcf_3", carrier_form_code="OPCF 3", allowed_limits=[50_000]),
            _item("opcf_5", carrier_form_code="OPCF 5", notes="Lease term >= 2 years."),
            _item("opcf_6a", carrier_form_code="OPCF 6A"),
            _item("opcf_13c", carrier_form_code="OPCF 13C"),
            _item("opcf_16", carrier_form_code="OPCF 16 / 17"),
            _item("opcf_19", carrier_form_code="OPCF 19"),
            _item("opcf_19a", "unavailable", notes="Collector Car Program only."),
            _item("opcf_23a", carrier_form_code="OPCF 23A"),
            _item("opcf_28a", carrier_form_code="OPCF 28A"),
            _item("opcf_38", carrier_form_code="OPCF 38", allowed_limits=[3_500, 5_000], notes="Bands $1,501-$3,500 and $3,501-$5,000."),
            _item("opcf_40", carrier_form_code="OPCF 40"),
            _item("opcf_47r", carrier_form_code="OPCF 47R", scope="policy"),
            _item("opcf48", carrier_form_code="OPCF 48"),
            _item("opcf_49", carrier_form_code="OPCF 49"),
            _item("accident_forgiveness", carrier_label="Accident Protection Endorsement (APE)", notes="$90/yr per vehicle; PO 25+."),
        ],
        bundles=[
            _bundle(
                "PACKAGE_A",
                "Package A",
                "fixed_package",
                [
                    {"coverage_code": "loss_of_use", "fixed_limit": 1_000},
                    {"coverage_code": "opcf27", "fixed_limit": 45_000},
                ],
                carrier_form_code="Package A",
                applied_pak_codes=["PAK6"],
                notes="$60/vehicle combining OPCF 20 ($1,000) and OPCF 27 ($45,000).",
            ),
            _bundle(
                "PACKAGE_B",
                "Package B - Leased Vehicles",
                "fixed_package",
                [
                    {"coverage_code": "loss_of_use", "fixed_limit": 1_000},
                    {"coverage_code": "opcf27", "fixed_limit": 45_000},
                    {"coverage_code": "opcf_43a", "fixed_duration_months": 24},
                ],
                carrier_form_code="Package B",
                applied_pak_codes=["PAK5"],
                notes="Combines OPCF 20 ($1,000), OPCF 27 ($45,000), and 24-month OPCF 43A.",
            ),
            _bundle(
                "PACKAGE_C",
                "Package C - Owned Vehicles",
                "fixed_package",
                [
                    {"coverage_code": "loss_of_use", "fixed_limit": 1_000},
                    {"coverage_code": "opcf27", "fixed_limit": 45_000},
                    {"coverage_code": "opcf_43", "fixed_duration_months": 24},
                ],
                carrier_form_code="Package C",
                applied_pak_codes=["PAK5"],
                notes="Combines OPCF 20 ($1,000), OPCF 27 ($45,000), and 24-month OPCF 43.",
            ),
        ],
    ),
    "Wawanesa": _build_profile(
        market_segment="standard",
        policy_terms_months=[6, 12],
        ab_scope="policy",
        ab_death_funeral_coupled=False,
        notes=(
            "Wawanesa ON Private Passenger Vehicle Manual. All endorsements sold standalone (no bundles). "
            "Bindable up to $2M Liability (up to $5M referral); OPCF 43/43A 36 months plus 60-month Form 18W "
            "(owned only); per-operator Form 39W & W39b; EV-friendly OPCF 20, Form 35W & Form OEM1; Form PAWS pet coverage."
        ),
        entries=[
            _item("tpl", allowed_limits=_WAWANESA_LIAB, notes="Bindable up to $2M; $3M-$5M by referral."),
            _item("accident_benefits", "built_in", scope="policy", notes="Rated per risk; identical optional AB selections across policy."),
            _item("dcpd", notes="No DCPD deductible schedule printed; removable via OPCF 49."),
            _item("uninsured", "built_in"),
            _item("all_perils", deductible_range={"min": 300, "max": None}, notes="Min $300 standard; high-value mins $7,500/$10,000."),
            _item("collision", deductible_range={"min": 300, "max": None}),
            _item("comprehensive", deductible_range={"min": 300, "max": None}),
            _item("specified_perils", deductible_range={"min": 300, "max": None}),
            _item("loss_of_use", carrier_form_code="OPCF 20", allowed_limits=[1_500, 2_500, 3_500], notes="+$500 bonus limit when renting an EV or PHEV."),
            _item("opcf27", carrier_form_code="OPCF 27", scope="policy", allowed_limits=[40_000, 50_000, 75_000], allowed_deductibles=[300], notes="$300 All Perils deductible; 30-day limit."),
            _item("opcf_44", carrier_form_code="OPCF 44", allowed_limits=_WAWANESA_LIAB),
            _item("opcf_43", carrier_form_code="OPCF 43", allowed_durations_months=[36]),
            _item("opcf_43a", carrier_form_code="OPCF 43A", allowed_durations_months=[36]),
            _item(
                "replacement_cost_extension",
                carrier_form_code="Form 18W",
                carrier_label="Replacement Cost Endorsement (Form 18W)",
                allowed_durations_months=[60],
                notes="Owned vehicles & 12-month term only; waives deductible on total/constructive loss.",
            ),
            _item("opcf_2", "built_in", carrier_form_code="OPCF 2", scope="policy"),
            _item("opcf_3", carrier_form_code="OPCF 3"),
            _item("opcf_5", carrier_form_code="OPCF 5"),
            _item("opcf_6a", carrier_form_code="OPCF 6A"),
            _item("opcf_13c", carrier_form_code="OPCF 13C"),
            _item("opcf_16", carrier_form_code="Form 16W", carrier_label="Suspension of Coverage (Form 16W)"),
            _item("opcf_19", carrier_form_code="OPCF 19"),
            _item("opcf_19a", "unavailable", notes="Explicitly not written."),
            _item("opcf_23a", carrier_form_code="OPCF 23A"),
            _item("opcf_28a", carrier_form_code="OPCF 28A"),
            _item("opcf_35", carrier_form_code="OPCF 35", allowed_limits=[50], notes="Cannot combine with Form 35W."),
            _item("opcf_38", carrier_form_code="OPCF 38"),
            _item("opcf_40", carrier_form_code="OPCF 40"),
            _item("opcf_47r", carrier_form_code="OPCF 47R", scope="policy"),
            _item("opcf48", carrier_form_code="OPCF 48"),
            _item("opcf_49", carrier_form_code="OPCF 49"),
            _item("accident_forgiveness", carrier_form_code="Form 39W", carrier_label="Accident Waiver Endorsement (Form 39W)", scope="operator", notes="12-month term only; $65 per eligible listed operator."),
            _item("conviction_protection", carrier_form_code="Form W39b", carrier_label="Minor Conviction Waiver (Form W39b)", scope="operator", notes="12-month term only."),
            _item("roadside_assistance", carrier_form_code="Form 35W", carrier_label="Enhanced Roadside Protection (Form 35W)", notes="3/yr; 150km gas / 250km EV tow, $300 lockout, $150 public transit."),
            _item("oem_parts", carrier_form_code="Form OEM1", carrier_label="OEM Advantage (Form OEM1)", notes="Select EV-primary manufacturers, <= 10 yrs; +$2,500 OEM accessories."),
            _item("pet_coverage", carrier_form_code="Form PAWS", carrier_label="Pet Accident Wording (Form PAWS)", scope="policy", allowed_limits=[2_000], notes="$20/policy, $0 deductible, up to $2,000/pet + boarding."),
            _item("telematics", carrier_label="Drive Change", notes="12-month MAC policies; -25% to +25% quarterly adjustment."),
        ],
    ),
}

_PRESET_ALIASES: dict[str, str] = {
    "aviva": "Aviva",
    "aviva insurance": "Aviva",
    "aviva insurance company of canada": "Aviva",
    "caa": "CAA",
    "caa insurance": "CAA",
    "echelon": "Echelon",
    "echelon insurance": "Echelon",
    "economical": "Economical Insurance",
    "economical insurance": "Economical Insurance",
    "definity": "Economical Insurance",
    "definity insurance": "Economical Insurance",
    "intact": "Intact",
    "intact insurance": "Intact",
    "jevco": "Jevco",
    "jevco insurance": "Jevco",
    "pafco": "Pafco",
    "pafco insurance": "Pafco",
    "pembridge": "Pembridge",
    "pembridge insurance": "Pembridge",
    "sgi": "SGI",
    "sgi canada": "SGI",
    "unica": "Unica",
    "unica insurance": "Unica",
    "wawanesa": "Wawanesa",
    "wawanesa mutual": "Wawanesa",
}


def resolve_preset_key(company_name: str | None) -> str | None:
    if not company_name:
        return None
    normalized = " ".join(company_name.strip().lower().split())
    return _PRESET_ALIASES.get(normalized)


def get_carrier_preset(company_name: str | None) -> dict[str, Any] | None:
    key = resolve_preset_key(company_name)
    if key is None:
        return None
    return deepcopy(CARRIER_PRESETS_BY_NAME[key])
