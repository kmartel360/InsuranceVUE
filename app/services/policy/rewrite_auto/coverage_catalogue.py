"""Backend-owned catalogue for new Ontario private-passenger and commercial (IRCA) auto quote drafts.

This is not a claims calculator or a replacement for recorded coverage. Carrier
availability and unverified statutory combinations are deliberately separate.
"""

from datetime import date


SCHEMA_VERSION = 1
MINIMUM_EFFECTIVE_DATE = date(2016, 6, 1)
REFORM_DATE = date(2026, 7, 1)
OWNERSHIPS = ("owned", "leased", "financed")
DCPD_DEDUCTIBLES = (0, 500, 1000, 1500, 2000, 2500, 5000)
PHYSICAL_DAMAGE_DEDUCTIBLES = (500, 1000, 1500, 2000, 2500, 5000)
DEDUCTIBLES = DCPD_DEDUCTIBLES
PHYSICAL_DAMAGE = ("all_perils", "collision", "comprehensive", "specified_perils")

SOURCES = {
    "benefits": "https://www.fsrao.ca/consumers/auto-insurance/purchasing-your-policy/customize-your-liability-and-accident-benefits-coverage",
    "reform": "https://www.fsrao.ca/media/29826/download",
    "medical_amendment": "https://www.ontario.ca/laws/regulation/r15251",
    "opcf49": "https://www.fsrao.ca/media/15011/download",
    "opcf28a": "https://www.fsrao.ca/media/6261/download",
    "opcf44r": "https://www.fsrao.ca/media/28621/download",
}


def _coverage(code, label, group, *, required=False, included=False,
              limit=None, limits=(), deductible=None, deductibles=(),
              duration_months=(), limit_basis=None, aliases=()):
    return {
        "code": code,
        "label": label,
        "group": group,
        "required": required,
        "limit_presets": list(limits),
        "deductible_presets": list(deductibles),
        "duration_month_presets": list(duration_months),
        "aliases": list(aliases),
        "new_draft_selection": {
            "included": included,
            "limit_amount": limit,
            "limit_basis": limit_basis,
            "deductible": deductible,
            "duration_months": None,
        },
    }


def _option(code, label, *, amounts=None, condition=None):
    return {
        "code": code, "label": label,
        "amounts": dict(amounts or {}), "condition": condition,
    }


def _benefit(code, label, options, *, included, option, required=False):
    return {
        "code": code, "label": label, "required": required,
        "options": options,
        "new_draft_selection": {"included": included, "option_code": option},
    }


def get_coverage_catalogue(
    effective_date: date,
    ownership: str = "owned",
    *,
    commercial: bool = False,
) -> dict:
    """Return fresh definitions/defaults; never accept or normalize saved assets."""
    if type(effective_date) is not date:
        raise ValueError("Coverage effective date must be a date without a time.")
    if effective_date < MINIMUM_EFFECTIVE_DATE:
        raise ValueError("This catalogue supports coverage effective June 1, 2016 onward.")
    if ownership not in OWNERSHIPS:
        raise ValueError("Ownership must be owned, leased or financed.")
    historical = effective_date < REFORM_DATE
    period = "2016-06" if historical else "2026-07"
    coverages = [
        _coverage("tpl", "Third-party liability", "core", required=True, included=True,
                  limit=2000000, limit_basis="fixed",
                  limits=(200000, 500000, 1000000, 2000000, 3000000, 4000000, 5000000),
                  aliases=("Bodily Injury", "Property Damage")),
        _coverage("accident_benefits", "Accident Benefits", "core",
                  required=True, included=True),
        _coverage("dcpd", "Direct Compensation - Property Damage", "core",
                  included=True, deductible=0, deductibles=DCPD_DEDUCTIBLES,
                  aliases=("Direct Compensation",)),
        _coverage("uninsured", "Uninsured automobile", "core",
                  required=True, included=True),
        *[
            _coverage(code, label, "physical_damage", deductible=1000,
                      deductibles=PHYSICAL_DAMAGE_DEDUCTIBLES)
            for code, label in (
                ("all_perils", "All Perils"), ("collision", "Collision"),
                ("comprehensive", "Comprehensive"), ("specified_perils", "Specified Perils"),
            )
        ],
        _coverage("loss_of_use", "Loss of Use (OPCF 20)", "endorsement",
                  limit=1500, limit_basis="fixed", limits=(1000, 1500, 2000, 2500, 3000, 5000),
                  aliases=("OPCF 20", "#20 Loss of Use")),
        _coverage("opcf27", "OPCF 27 - Non-Owned Automobile", "endorsement",
                  limit=50000, limit_basis="fixed", limits=(50000, 60000, 75000, 100000),
                  aliases=("OPCF 27", "#27 Liab to Unowned Veh.")),
        _coverage("opcf_44", "OPCF 44R - Family Protection", "endorsement",
                  included=True, limit_basis="liability",
                  limits=(200000, 500000, 1000000, 2000000, 3000000, 4000000, 5000000),
                  aliases=("opcf44", "OPCF 44", "OPCF 44R", "#44 Family Protection")),
        _coverage("opcf_5a", "OPCF 5A - Permission to Rent or Lease", "endorsement",
                  included=ownership == "leased"),
        _coverage("opcf_23a", "OPCF 23A - Lienholder Protection", "endorsement",
                  included=ownership == "financed" and not commercial),
        _coverage("opcf_43", "OPCF 43 - Waiver of Depreciation", "endorsement",
                  duration_months=(24, 36, 48, 60)),
        _coverage("opcf_28a", "OPCF 28A - Excluded Driver", "endorsement"),
        _coverage("accident_forgiveness", "Accident Forgiveness", "protection",
                  included=not commercial, aliases=("Accident Waiver", "Forgive & Forget")),
        _coverage("conviction_protection", "Conviction Protection", "protection",
                  included=not commercial, aliases=("Minor Conviction Protection", "Conviction Free")),
        _coverage("opcf48", "OPCF 48 - Offset Tort Deductibles", "endorsement",
                  aliases=("OPCF 48",)),
    ]
    if commercial:
        coverages.extend([
            _coverage("opcf_19", "OPCF 19 - Limiting the Amount Paid for Loss or Damage", "endorsement",
                      limit_basis="fixed", aliases=("OPCF 19",)),
            _coverage("opcf_19a", "OPCF 19A - Valued Automobile(s)", "endorsement",
                      limit_basis="fixed", aliases=("OPCF 19A",)),
            _coverage("opcf_21a", "OPCF 21A - Monthly Reporting Basis Fleet", "endorsement",
                      aliases=("OPCF 21A",)),
            _coverage("opcf_21b", "OPCF 21B - Blanket Basis Fleet", "endorsement",
                      aliases=("OPCF 21B",)),
            _coverage("opcf_23b", "OPCF 23B - Standard Mortgage Endorsement (Commercial)", "endorsement",
                      included=ownership == "financed", aliases=("OPCF 23B",)),
            _coverage("opcf_25a", "OPCF 25A - Alteration", "endorsement",
                      aliases=("OPCF 25A",)),
            _coverage("opcf_27b", "OPCF 27B - Business Operations (Non-Owned Auto)", "endorsement",
                      limit=50000, limit_basis="fixed", limits=(50000, 75000, 100000, 250000),
                      aliases=("OPCF 27B",)),
            _coverage("opcf_30", "OPCF 30 - Removing Coverage for Attached Machinery", "endorsement",
                      aliases=("OPCF 30",)),
            _coverage("opcf_40", "OPCF 40 - Fire & Theft Deductible", "endorsement",
                      deductible=1000, deductibles=PHYSICAL_DAMAGE_DEDUCTIBLES, aliases=("OPCF 40",)),
        ])
    benefits = [
        _benefit("medical_rehab", "Medical, rehabilitation and attendant care", [
            _option("base", "Base coverage", amounts={
                "non_catastrophic_limit": 65000, "catastrophic_limit": 1000000,
            }),
            _option("130k", "$130,000 non-catastrophic", amounts={
                "non_catastrophic_limit": 130000,
            }),
            _option("1m_all_injuries", "$1,000,000 all-injuries option", amounts={
                "non_catastrophic_limit": 1000000,
            }),
        ], included=True, option="base", required=True),
        _benefit("additional_catastrophic", "Additional catastrophic upgrade", [
            _option("additional_1m", "Additional catastrophic upgrade",
                    amounts={"additional_catastrophic_limit": 1000000}),
        ], included=False, option="additional_1m"),
        _benefit("income_replacement", "Income Replacement", [
            _option(str(amount), f"${amount:,}/week", amounts={"weekly_limit": amount})
            for amount in (400, 600, 800, 1000)
        ], included=True, option="400", required=historical),
        _benefit("non_earner", "Non-Earner", [
            _option("185", "$185/week", amounts={"weekly_limit": 185}),
        ], included=True, option="185", required=historical),
        _benefit("caregiver", "Caregiver", [
            _option(condition, label, amounts={
                "first_person_weekly_limit": 250, "additional_person_weekly_limit": 50,
            }, condition=condition)
            for condition, label in (
                ("catastrophic_only", "Catastrophic Only"),
                ("impairment", "All Impairments"),
            )
        ], included=historical, option="catastrophic_only", required=historical),
        _benefit("housekeeping", "Housekeeping and Home Maintenance", [
            _option(condition, label, amounts={"weekly_limit": 100}, condition=condition)
            for condition, label in (
                ("catastrophic_only", "Catastrophic Only"),
                ("impairment", "All Impairments"),
            )
        ], included=historical, option="catastrophic_only", required=historical),
        _benefit("dependant_care", "Dependant Care", [
            _option("standard", "Standard dependant-care option", amounts={
                "first_dependant_weekly_limit": 75,
                "additional_dependant_weekly_limit": 25, "total_weekly_limit": 150,
            }),
        ], included=False, option="standard"),
        _benefit("death", "Death benefit", [
            _option("25k_10k", "$25,000 spouse / $10,000 each dependant", amounts={
                "spouse_limit": 25000, "each_dependant_limit": 10000,
            }),
            _option("50k_20k", "$50,000 spouse / $20,000 each dependant", amounts={
                "spouse_limit": 50000, "each_dependant_limit": 20000,
            }),
        ], included=True, option="25k_10k", required=historical),
        _benefit("funeral", "Funeral", [
            _option(str(amount), f"${amount:,}", amounts={"limit": amount})
            for amount in (6000, 8000)
        ], included=True, option="6000", required=historical),
        *[
            _benefit(code, label, [_option("standard", "Standard benefit")],
                     included=True, option="standard", required=historical)
            for code, label in (
                ("lost_education", "Lost Education Expenses"),
                ("visitors_expenses", "Expenses of Visitors"),
                ("personal_items", "Damage to Personal Items"),
            )
        ],
        _benefit("indexation", "Indexation", [_option("included", "Included")],
                 included=False, option="included"),
    ]
    return {
        "schema_version": SCHEMA_VERSION,
        "catalogue_version": (
            f"on-commercial-auto-irca-{period}-v1"
            if commercial
            else f"on-private-passenger-{period}-v1"
        ),
        "jurisdiction": "ON",
        "product": "commercial_auto_irca" if commercial else "private_passenger_auto",
        "coverage_effective_date": effective_date.isoformat(),
        "ownership": ownership,
        "rule_period": {
            "id": period,
            "start_date": MINIMUM_EFFECTIVE_DATE.isoformat() if historical else REFORM_DATE.isoformat(),
            "end_date_exclusive": REFORM_DATE.isoformat() if historical else None,
        },
        "purpose": "new_quote_draft",
        "editor_rollout": "quote_editors",
        "coverages": coverages,
        "benefits": benefits,
        "rules": {
            "all_perils_excludes": ["collision", "comprehensive", "specified_perils"],
            "mutually_exclusive": [["comprehensive", "specified_perils"]],
            "opcf49": {
                "trigger": "dcpd_declined",
                "excludes": ["collision", "all_perils", "loss_of_use"],
                "retain_deductibles": True,
                "restore_physical_damage_automatically": False,
            },
            "loss_of_use": {
                "requires_any": list(PHYSICAL_DAMAGE),
                "requires_included": ["dcpd"],
                "default_when_eligible": True,
                "restore_previous_selection": True,
            },
            "ownership_required": {
                "leased": ["opcf_5a"],
                "financed": ["opcf_23b"] if commercial else ["opcf_23a"],
            },
            "duration_required_when_included": ["opcf_43"],
            "derived_from_driver_assignments": ["opcf_28a"],
            "driver_assignment_roles": ["principal", "secondary", "occasional", "excluded"],
            "multiple_principal_vehicles_per_driver": True,
            "family_protection_default_limit_basis": "liability",
        },
        "preservation": {
            "apply_defaults_to_existing": False,
            "renewal_copies_recorded_selections": True,
            "unknown_imported_values": "preserve_for_review",
            "missing_extraction_means_declined": False,
            "legacy_death_options": ["20k_10k", "50k_10k"],
            "carrier_availability": "not_determined_by_catalogue",
        },
        "verification": {
            "preset_authority": "broker_catalogue_not_universal_carrier_offering",
            "pending": [
                "medical_upgrade_combination_limits",
                "historical_transition_and_optional_benefit_insured_person_scope",
                "expense_benefit_limits_and_conditions",
                "remaining_endorsement_form_dependencies",
            ],
            "computed_medical_upgrade_limits": False,
        },
        "sources": dict(SOURCES),
    }
