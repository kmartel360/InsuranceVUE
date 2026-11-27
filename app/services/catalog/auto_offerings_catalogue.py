"""Canonical Ontario Private Passenger Auto offering definitions for per-carrier matrices.

Defines the shared vocabulary of coverages, endorsements, protections, option presets,
and bundle kinds used by per-insurer Auto Offerings profiles. Intentionally decoupled
from ``app.services.policy.rewrite_auto.coverage_catalogue`` so carrier matrices can
be curated and verified independently before wiring into quote editors or import parsers.
"""

from __future__ import annotations

from typing import Any

from app.services.policy.rewrite_auto.pak_catalogue import PAK_CODES

SCHEMA_VERSION = 1
JURISDICTION = "ON"
PRODUCT = "private_passenger_auto"

MARKET_SEGMENTS: tuple[str, ...] = ("standard", "non_standard")
POLICY_TERM_OPTIONS: tuple[int, ...] = (6, 12)
AB_SCOPES: tuple[str, ...] = ("vehicle", "policy", "hybrid", "unverified")

AVAILABILITY_STATUSES: tuple[str, ...] = (
    "available",
    "bundled_only",
    "built_in",
    "grandfathered",
    "unavailable",
    "unverified",
)

OFFERING_GROUPS: tuple[str, ...] = (
    "core",
    "physical_damage",
    "endorsement",
    "protection",
)

OFFERING_SCOPES: tuple[str, ...] = ("vehicle", "policy", "operator")
LIMIT_UNITS: tuple[str, ...] = ("cad", "days")
BUNDLE_KINDS: tuple[str, ...] = ("mandatory_bundle", "fixed_package", "discount_bundle")

# Shared option presets spanning all observed Ontario carrier values.
LIABILITY_LIMIT_PRESETS: tuple[int, ...] = (
    200_000,
    300_000,
    500_000,
    750_000,
    1_000_000,
    2_000_000,
    3_000_000,
    4_000_000,
    5_000_000,
)

DCPD_DEDUCTIBLE_PRESETS: tuple[int, ...] = (
    0,
    300,
    500,
    1_000,
    1_500,
    2_000,
    2_500,
    5_000,
    10_000,
)

PHYSICAL_DAMAGE_DEDUCTIBLE_PRESETS: tuple[int, ...] = (
    300,
    500,
    750,
    1_000,
    1_250,
    1_500,
    1_750,
    2_000,
    2_250,
    2_500,
    5_000,
    7_500,
    10_000,
    15_000,
    20_000,
    25_000,
    50_000,
    100_000,
)

LOSS_OF_USE_CAD_PRESETS: tuple[int, ...] = (
    900,
    1_000,
    1_200,
    1_500,
    1_800,
    2_000,
    2_500,
    3_000,
    3_500,
    4_000,
    5_000,
    7_500,
    8_000,
)

LOSS_OF_USE_DAY_PRESETS: tuple[int, ...] = (30, 45, 60)

OPCF27_LIMIT_PRESETS: tuple[int, ...] = (
    40_000,
    45_000,
    46_000,
    47_000,
    48_000,
    49_000,
    50_000,
    60_000,
    75_000,
    100_000,
)

DEPRECIATION_DURATION_PRESETS: tuple[int, ...] = (24, 36, 48, 60)


def _definition(
    code: str,
    label: str,
    group: str,
    *,
    default_scope: str = "vehicle",
    supports_limits: bool = False,
    limit_unit: str = "cad",
    limit_presets: tuple[int, ...] = (),
    supports_day_limits: bool = False,
    day_limit_presets: tuple[int, ...] = (),
    supports_deductibles: bool = False,
    deductible_presets: tuple[int, ...] = (),
    supports_durations: bool = False,
    duration_month_presets: tuple[int, ...] = (),
    aliases: tuple[str, ...] = (),
) -> dict[str, Any]:
    return {
        "code": code,
        "label": label,
        "group": group,
        "default_scope": default_scope,
        "supports_limits": supports_limits,
        "limit_unit": limit_unit,
        "limit_presets": list(limit_presets),
        "supports_day_limits": supports_day_limits,
        "day_limit_presets": list(day_limit_presets),
        "supports_deductibles": supports_deductibles,
        "deductible_presets": list(deductible_presets),
        "supports_durations": supports_durations,
        "duration_month_presets": list(duration_month_presets),
        "aliases": list(aliases),
    }


CANONICAL_OFFERING_DEFINITIONS: tuple[dict[str, Any], ...] = (
    # ── Core coverages ────────────────────────────────────────────────────────
    _definition(
        "tpl",
        "Third-Party Liability (BI/PD)",
        "core",
        supports_limits=True,
        limit_presets=LIABILITY_LIMIT_PRESETS,
        aliases=("Bodily Injury", "Property Damage", "Liability"),
    ),
    _definition(
        "accident_benefits",
        "Accident Benefits (Statutory / Optional)",
        "core",
        aliases=("SABS", "AB"),
    ),
    _definition(
        "dcpd",
        "Direct Compensation - Property Damage (DCPD)",
        "core",
        supports_deductibles=True,
        deductible_presets=DCPD_DEDUCTIBLE_PRESETS,
        aliases=("Direct Compensation", "DC-PD"),
    ),
    _definition(
        "uninsured",
        "Uninsured Automobile",
        "core",
        aliases=("Uninsured Motorist", "UA"),
    ),
    # ── Optional physical damage coverages ────────────────────────────────────
    _definition(
        "all_perils",
        "All Perils",
        "physical_damage",
        supports_deductibles=True,
        deductible_presets=PHYSICAL_DAMAGE_DEDUCTIBLE_PRESETS,
        aliases=("AP",),
    ),
    _definition(
        "collision",
        "Collision or Upset",
        "physical_damage",
        supports_deductibles=True,
        deductible_presets=PHYSICAL_DAMAGE_DEDUCTIBLE_PRESETS,
        aliases=("Collision", "COLL"),
    ),
    _definition(
        "comprehensive",
        "Comprehensive",
        "physical_damage",
        supports_deductibles=True,
        deductible_presets=PHYSICAL_DAMAGE_DEDUCTIBLE_PRESETS,
        aliases=("COMP",),
    ),
    _definition(
        "specified_perils",
        "Specified Perils",
        "physical_damage",
        supports_deductibles=True,
        deductible_presets=PHYSICAL_DAMAGE_DEDUCTIBLE_PRESETS,
        aliases=("SP",),
    ),
    # ── Standard & carrier-mapped endorsements ────────────────────────────────
    _definition(
        "loss_of_use",
        "OPCF 20 - Loss of Use / Transportation Replacement",
        "endorsement",
        supports_limits=True,
        limit_presets=LOSS_OF_USE_CAD_PRESETS,
        supports_day_limits=True,
        day_limit_presets=LOSS_OF_USE_DAY_PRESETS,
        aliases=("OPCF 20", "NPCF 20/27", "NPCF TR", "#20 Loss of Use"),
    ),
    _definition(
        "opcf27",
        "OPCF 27 - Non-Owned Automobile Liability",
        "endorsement",
        supports_limits=True,
        limit_presets=OPCF27_LIMIT_PRESETS,
        supports_deductibles=True,
        deductible_presets=(300, 500, 1_000),
        aliases=("OPCF 27", "NPCF 20/27", "NPCF DN", "#27 Liab to Unowned Veh."),
    ),
    _definition(
        "opcf_44",
        "OPCF 44R - Family Protection",
        "endorsement",
        supports_limits=True,
        limit_presets=LIABILITY_LIMIT_PRESETS,
        aliases=("OPCF 44", "OPCF 44R", "opcf44", "#44 Family Protection"),
    ),
    _definition(
        "opcf_43",
        "OPCF 43 - Waiver of Depreciation (Owned)",
        "endorsement",
        supports_durations=True,
        duration_month_presets=DEPRECIATION_DURATION_PRESETS,
        aliases=("OPCF 43", "NPCF DW", "Removing Depreciation Deduction"),
    ),
    _definition(
        "opcf_43a",
        "OPCF 43A - Waiver of Depreciation (Leased)",
        "endorsement",
        supports_durations=True,
        duration_month_presets=DEPRECIATION_DURATION_PRESETS,
        aliases=("OPCF 43A", "NPCF DW(L)", "Removing Depreciation Deduction for Specified Lessee"),
    ),
    _definition(
        "opcf_5",
        "OPCF 5 - Permission to Rent or Lease",
        "endorsement",
        aliases=("OPCF 5", "OPCF 5A", "opcf_5a"),
    ),
    _definition(
        "opcf_23a",
        "OPCF 23A - Lienholder Protection",
        "endorsement",
        aliases=("OPCF 23A", "NPCF 23A"),
    ),
    _definition(
        "opcf_28a",
        "OPCF 28A - Excluded Driver",
        "endorsement",
        aliases=("OPCF 28A",),
    ),
    _definition(
        "opcf48",
        "OPCF 48 - Offset Tort Deductibles",
        "endorsement",
        aliases=("OPCF 48",),
    ),
    _definition(
        "opcf_49",
        "OPCF 49 - Agreement Not to Recover (DCPD Opt-Out)",
        "endorsement",
        aliases=("OPCF 49",),
    ),
    _definition(
        "opcf_47r",
        "OPCF 47R - Optional Accident Benefits & Priority of Payment",
        "endorsement",
        default_scope="policy",
        aliases=("OPCF 47R", "OPCF 47"),
    ),
    _definition(
        "opcf_13c",
        "OPCF 13C - Restricting Glass Coverage",
        "endorsement",
        aliases=("OPCF 13C", "Limited Glass"),
    ),
    _definition(
        "opcf_16",
        "OPCF 16 / 17 - Suspension & Reinstatement of Coverage",
        "endorsement",
        aliases=("OPCF 16", "OPCF 17", "NPCF CS", "Form 16W"),
    ),
    _definition(
        "opcf_19",
        "OPCF 19 - Limitation of Amount",
        "endorsement",
        aliases=("OPCF 19",),
    ),
    _definition(
        "opcf_19a",
        "OPCF 19A - Agreed Value of Automobiles",
        "endorsement",
        aliases=("OPCF 19A", "Agreed Value Plus"),
    ),
    _definition(
        "opcf_38",
        "OPCF 38 - Electronic Accessories & Equipment",
        "endorsement",
        supports_limits=True,
        limit_presets=(1_500, 2_500, 3_000, 3_500, 5_000, 10_000),
        aliases=("OPCF 38",),
    ),
    _definition(
        "opcf_40",
        "OPCF 40 - Fire Deductible",
        "endorsement",
        aliases=("OPCF 40",),
    ),
    _definition(
        "opcf_35",
        "OPCF 35 - Emergency Road Service",
        "endorsement",
        supports_limits=True,
        limit_presets=(50,),
        aliases=("OPCF 35",),
    ),
    _definition(
        "opcf_2",
        "OPCF 2 - Named Persons Driving Other Automobiles",
        "endorsement",
        default_scope="policy",
        aliases=("OPCF 2",),
    ),
    _definition(
        "opcf_3",
        "OPCF 3 - Drive Government Automobiles",
        "endorsement",
        supports_limits=True,
        limit_presets=(30_000, 40_000, 50_000),
        aliases=("OPCF 3",),
    ),
    _definition(
        "opcf_6a",
        "OPCF 6A - Carrying Paying Passengers (Carpool)",
        "endorsement",
        aliases=("OPCF 6A",),
    ),
    _definition(
        "opcf_8",
        "OPCF 8 - Property Damage Reimbursement",
        "endorsement",
        aliases=("OPCF 8",),
    ),
    _definition(
        "opcf_25a",
        "OPCF 25A - Alteration",
        "endorsement",
        aliases=("OPCF 25A",),
    ),
    _definition(
        "opcf_28",
        "OPCF 28 - Reducing Coverage for Named Persons",
        "endorsement",
        aliases=("OPCF 28",),
    ),
    _definition(
        "opcf_30",
        "OPCF 30 - Removing Coverage for Attached Machinery",
        "endorsement",
        aliases=("OPCF 30",),
    ),
    _definition(
        "opcf_31",
        "OPCF 31 - Non-Owned Equipment",
        "endorsement",
        aliases=("OPCF 31",),
    ),
    _definition(
        "opcf_46",
        "OPCF 46 - Pre-Determined Self-Employment Income",
        "endorsement",
        default_scope="operator",
        aliases=("OPCF 46",),
    ),
    # ── Optional carrier protections & specialty add-ons ──────────────────────
    _definition(
        "accident_forgiveness",
        "Accident Forgiveness / Rating Waiver",
        "protection",
        aliases=(
            "NPCF ARW",
            "CAA1",
            "Forgive & Forget",
            "Responsible Driver Guarantee",
            "Claims Forgiveness Program",
            "Driving Record Protector",
            "NPCF 1",
            "Accident Protection Endorsement",
            "Form 39W",
            "ECH APE",
        ),
    ),
    _definition(
        "conviction_protection",
        "Conviction Protection / Minor Conviction Waiver",
        "protection",
        aliases=(
            "NPCF CPE",
            "CAA MCP",
            "NPCF CRP",
            "Minor Conviction Protection",
            "Form W39b",
            "ECH CPE",
        ),
    ),
    _definition(
        "disappearing_deductible",
        "Disappearing Deductible",
        "protection",
        aliases=("NPCF DDE", "Vanishing Deductible"),
    ),
    _definition(
        "deductible_waiver",
        "Conditional / Hit & Run Deductible Waiver",
        "protection",
        supports_limits=True,
        limit_presets=(1_000,),
        aliases=("NPCF HRD", "Claims Advantage"),
    ),
    _definition(
        "roadside_assistance",
        "Enhanced Roadside Assistance",
        "protection",
        aliases=("NPCF RPP", "Satellite Roadside Assistance", "Form 35W", "Roadside Assistance"),
    ),
    _definition(
        "replacement_cost_extension",
        "Extended / Used Vehicle Replacement Cost Waiver",
        "protection",
        supports_durations=True,
        duration_month_presets=(24, 60),
        aliases=("Form 18W", "NPCF EDW", "NPCF EDW(L)"),
    ),
    _definition(
        "rideshare",
        "Rideshare / Transportation Network (TNC)",
        "protection",
        aliases=("NPCF 6U", "NPCF RW"),
    ),
    _definition(
        "goods_delivery",
        "App-Based Goods Delivery",
        "protection",
        aliases=("NPCF GDW",),
    ),
    _definition(
        "car_sharing",
        "Peer-to-Peer Vehicle Sharing",
        "protection",
        aliases=("NPCF 5S",),
    ),
    _definition(
        "oem_parts",
        "OEM Parts Replacement",
        "protection",
        aliases=("Form OEM1", "OEM Advantage"),
    ),
    _definition(
        "pet_coverage",
        "Pet Accident Coverage",
        "protection",
        default_scope="policy",
        supports_limits=True,
        limit_presets=(2_000,),
        aliases=("Form PAWS",),
    ),
    _definition(
        "telematics",
        "Telematics / Usage-Based Insurance (UBI)",
        "protection",
        aliases=("Aviva Journey", "CAA Connect", "CAA MyPace", "my Drive", "My_BRIDGE", "Drive Change"),
    ),
)

CANONICAL_OFFERING_BY_CODE: dict[str, dict[str, Any]] = {
    item["code"]: item for item in CANONICAL_OFFERING_DEFINITIONS
}

CANONICAL_OFFERING_ORDER: tuple[str, ...] = tuple(
    item["code"] for item in CANONICAL_OFFERING_DEFINITIONS
)


def get_auto_offerings_catalogue() -> dict[str, Any]:
    """Return the canonical Ontario PPA offerings catalogue for admin configuration."""
    return {
        "schema_version": SCHEMA_VERSION,
        "jurisdiction": JURISDICTION,
        "product": PRODUCT,
        "market_segments": list(MARKET_SEGMENTS),
        "policy_term_options": list(POLICY_TERM_OPTIONS),
        "ab_scopes": list(AB_SCOPES),
        "availability_statuses": list(AVAILABILITY_STATUSES),
        "groups": list(OFFERING_GROUPS),
        "scopes": list(OFFERING_SCOPES),
        "limit_units": list(LIMIT_UNITS),
        "bundle_kinds": list(BUNDLE_KINDS),
        "pak_codes": list(PAK_CODES),
        "definitions": [dict(defn) for defn in CANONICAL_OFFERING_DEFINITIONS],
    }
