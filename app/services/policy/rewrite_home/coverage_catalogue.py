"""Home/Condo/Tenant coverage definitions for the isolated policy rewrite."""

from copy import deepcopy


POLICY_TYPES = (
    {"value": "homeowner", "label": "Homeowner"},
    {"value": "condo", "label": "Condo"},
    {"value": "tenant", "label": "Tenant"},
)

_ALL_TYPES = ("homeowner", "condo", "tenant")
_DEDUCTIBLE_VALUES = (500, 1000, 1500, 2000, 2500, 5000)
_LIABILITY_LIMIT_VALUES = (1000000, 2000000, 3000000, 4000000, 5000000)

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
    {"key": "num_stories", "label": "Number of Stories", "kind": "integer", "required": False},
    {"key": "num_full_baths", "label": "Full Bathrooms", "kind": "integer", "required": False},
    {"key": "num_half_baths", "label": "Half Bathrooms", "kind": "integer", "required": False},
    {
        "key": "occupancy_type", "label": "Occupancy", "kind": "enum", "required": False,
        "options": ["owner_occupied", "tenant_occupied", "seasonal", "rental_property"],
    },
    {"key": "structure_type", "label": "Structure Type", "kind": "text", "required": False},
    {"key": "dwelling_occupied_since", "label": "Dwelling Occupied Since", "kind": "date", "required": False},
    {"key": "mortgage_count", "label": "Number of Mortgages", "kind": "integer", "required": False},
    {"key": "family_count", "label": "Number of Families", "kind": "integer", "required": False},
    {"key": "number_of_units", "label": "Number of Units", "kind": "integer", "required": False},
    {"key": "in_law_suite", "label": "In-Law Suite", "kind": "boolean", "required": False},
    {"key": "basement_present", "label": "Basement", "kind": "boolean", "required": False},
    {"key": "garage_type", "label": "Garage Type", "kind": "text", "required": False},
    {"key": "garage_spaces", "label": "Garage Spaces", "kind": "integer", "required": False},
    {"key": "basement_area_sqft", "label": "Basement Area (sq. ft.)", "kind": "integer", "required": False},
    {"key": "finished_basement_percent", "label": "Finished Basement (%)", "kind": "integer", "required": False},
    {"key": "metres_to_hydrant", "label": "Distance to Hydrant (m)", "kind": "decimal", "required": False},
    {"key": "kilometres_to_firehall", "label": "Distance to Fire Hall (km)", "kind": "decimal", "required": False},
    {"key": "coverage_type", "label": "Coverage Type", "kind": "text", "required": False},
    {"key": "single_limit", "label": "Single Limit", "kind": "boolean", "required": False},
    {"key": "replacement_cost_guaranteed", "label": "Guaranteed Replacement Cost", "kind": "boolean", "required": False},
)

POLICY_FIELDS = (
    {
        "key": "base_deductible",
        "label": "Base Deductible",
        "kind": "choice",
        "values": list(_DEDUCTIBLE_VALUES),
        "empty_label": "Not recorded",
    },
    {
        "key": "water_damage_deductible",
        "label": "Water Damage Deductible",
        "kind": "choice",
        "values": list(_DEDUCTIBLE_VALUES),
        "empty_label": "Not used / not recorded",
    },
)

COVERAGES = (
    {"key": "dwelling_limit", "source_code": "dwelling", "label": "Dwelling", "kind": "limit", "applies_to": ["homeowner"], "required": True},
    {"key": "detached_structures", "source_code": "detached_structures", "label": "Detached Private Structures", "kind": "limit", "applies_to": ["homeowner"], "required": True},
    {"key": "contents_limit", "source_code": "contents", "label": "Contents", "kind": "limit", "applies_to": list(_ALL_TYPES), "required": True},
    {"key": "additional_living", "source_code": "additional_living", "label": "Additional Living Expenses", "kind": "limit", "applies_to": list(_ALL_TYPES), "required": True},
    {"key": "liability_limit", "source_code": "liability", "label": "Personal Liability", "kind": "limit", "applies_to": list(_ALL_TYPES), "required": True, "limit_presets": list(_LIABILITY_LIMIT_VALUES)},
    {"key": "improvements_limit", "source_code": "improvements", "label": "Improvements & Betterments", "kind": "limit", "applies_to": ["condo"], "required": True},
    {"key": "loss_assessment", "source_code": "loss_assessment", "label": "Loss Assessment", "kind": "limit", "applies_to": ["condo"], "required": True},
    {"key": "contingent_liability", "source_code": "contingent_liability", "label": "Contingent Liability", "kind": "limit", "applies_to": ["condo"], "required": False},
    {"key": "unit_owners_protection", "source_code": "unit_owners_protection", "label": "Unit Owner's Protection", "kind": "boolean", "applies_to": ["condo"], "required": False},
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
    {"code": "BYLAWS", "source_code": "bylaws", "label": "By-Laws", "applies_to": ["homeowner", "condo"], "value_fields": ["limit", "deductible"]},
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
        "policy_fields": deepcopy(POLICY_FIELDS),
        "coverages": deepcopy([
            item for item in COVERAGES
            if policy_type is None or policy_type in item["applies_to"]
        ]),
        "endorsements": deepcopy([
            item for item in ENDORSEMENTS
            if policy_type is None or policy_type in item["applies_to"]
        ]),
    }