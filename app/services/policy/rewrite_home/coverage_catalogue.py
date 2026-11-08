"""Home/Condo/Tenant coverage definitions for the isolated policy rewrite."""

from copy import deepcopy


POLICY_TYPES = (
    {"value": "homeowner", "label": "Homeowner"},
    {"value": "condo", "label": "Condo"},
    {"value": "tenant", "label": "Tenant"},
)

_ALL_TYPES = ("homeowner", "condo", "tenant")

PROPERTY_FIELDS = (
    {"key": "risk_address", "label": "Risk Address", "kind": "text", "required": True},
    {"key": "risk_city", "label": "City", "kind": "text", "required": True},
    {"key": "risk_province", "label": "Province", "kind": "text", "required": True},
    {"key": "risk_postal_code", "label": "Postal Code", "kind": "text", "required": True},
    {"key": "year_built", "label": "Year Built", "kind": "year", "required": False},
    {"key": "construction_type", "label": "Construction", "kind": "text", "required": False},
    {"key": "roof_type", "label": "Roof Type", "kind": "text", "required": False},
    {"key": "roof_year", "label": "Roof Updated", "kind": "year", "required": False},
    {"key": "square_footage", "label": "Square Footage", "kind": "integer", "required": False},
    {
        "key": "occupancy_type", "label": "Occupancy", "kind": "enum", "required": False,
        "options": ["owner_occupied", "tenant_occupied", "seasonal"],
    },
)

COVERAGES = (
    {"key": "dwelling_limit", "source_code": "dwelling", "label": "Dwelling", "kind": "limit", "applies_to": ["homeowner"]},
    {"key": "detached_structures", "source_code": "detached_structures", "label": "Detached Structures", "kind": "limit", "applies_to": ["homeowner"]},
    {"key": "improvements_limit", "source_code": "improvements", "label": "Improvements & Betterments", "kind": "limit", "applies_to": ["condo"]},
    {"key": "loss_assessment", "source_code": "loss_assessment", "label": "Loss Assessment", "kind": "limit", "applies_to": ["condo"]},
    {"key": "unit_owners_protection", "source_code": "unit_owners_protection", "label": "Unit Owner's Protection", "kind": "boolean", "applies_to": ["condo"]},
    {"key": "contingent_liability", "source_code": "contingent_liability", "label": "Contingent Liability", "kind": "limit", "applies_to": ["condo"]},
    {"key": "contents_limit", "source_code": "contents", "label": "Contents", "kind": "limit", "applies_to": list(_ALL_TYPES)},
    {"key": "contents_deductible", "source_code": "contents_deductible", "label": "Contents Deductible", "kind": "deductible", "applies_to": list(_ALL_TYPES)},
    {"key": "additional_living", "source_code": "additional_living", "label": "Additional Living Expenses", "kind": "limit", "applies_to": list(_ALL_TYPES)},
    {"key": "liability_limit", "source_code": "liability", "label": "Personal Liability", "kind": "limit", "applies_to": list(_ALL_TYPES)},
    {"key": "all_risk_contents", "source_code": "all_risk_contents", "label": "All Risk Contents", "kind": "boolean", "applies_to": list(_ALL_TYPES)},
    {
        "key": "all_peril_deductible", "label": "All-Peril Deductible", "kind": "deductible",
        "applies_to": list(_ALL_TYPES), "placement_by_type": {"homeowner": "dwelling", "condo": "contents", "tenant": "contents"},
    },
)

ENDORSEMENTS = (
    {"code": "SEWER_BU", "source_code": "sewer_backup", "label": "Sewer Backup", "applies_to": list(_ALL_TYPES), "value_fields": ["limit", "deductible"]},
    {"code": "OVERLAND", "source_code": "overland_water", "label": "Overland Water", "applies_to": list(_ALL_TYPES), "value_fields": ["limit", "deductible"]},
    {"code": "GROUND_WATER", "source_code": "ground_water", "label": "Ground Water", "applies_to": list(_ALL_TYPES), "value_fields": ["limit", "deductible"]},
    {"code": "ABOVE_GROUND", "source_code": "above_ground_water", "label": "Above Ground Water Damage", "applies_to": list(_ALL_TYPES), "value_fields": ["limit", "deductible"]},
    {
        "code": "SERVICE_LINE", "source_code": "service_line", "label": "Service Line Coverage",
        "applies_to": ["homeowner", "condo"], "value_fields": ["limit", "deductible"],
        "suggested_limits": [10000, 15000, 20000],
    },
    {"code": "BYLAWS", "source_code": "bylaws", "label": "By-Laws", "applies_to": ["homeowner", "condo"], "value_fields": ["limit"]},
    {"code": "CLAIMS_FORGIVE", "source_code": "claim_free_protection", "label": "Claims Forgiveness", "applies_to": list(_ALL_TYPES), "value_fields": []},
)


def get_home_coverage_catalogue(policy_type=None):
    """Return applicable fields and coverages without inventing selections/defaults."""
    if policy_type is not None and policy_type not in {item["value"] for item in POLICY_TYPES}:
        raise ValueError("Policy type must be homeowner, condo, or tenant.")
    return {
        "schema_version": 1,
        "policy_types": deepcopy(POLICY_TYPES),
        "selected_policy_type": policy_type,
        "property_fields": deepcopy(PROPERTY_FIELDS),
        "coverages": deepcopy([
            item for item in COVERAGES
            if policy_type is None or policy_type in item["applies_to"]
        ]),
        "endorsements": deepcopy([
            item for item in ENDORSEMENTS
            if policy_type is None or policy_type in item["applies_to"]
        ]),
    }