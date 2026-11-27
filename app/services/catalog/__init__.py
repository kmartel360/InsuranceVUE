"""Reference catalogue domain services (Insurance Companies, Lines of Business, Short-Rate Tables)."""

from .auto_offerings_service import (
    apply_carrier_auto_offerings_preset,
    get_auto_offerings_catalogue,
    get_carrier_auto_offerings,
    serialize_carrier_auto_offering,
    upsert_carrier_auto_offerings,
)
from .errors import CatalogError
from .insurance_company_service import (
    create_insurance_company,
    delete_insurance_company,
    get_insurance_company,
    list_insurance_companies,
    serialize_insurance_company,
    update_insurance_company,
)
from .line_of_business_service import (
    create_line_of_business,
    delete_line_of_business,
    get_line_of_business,
    list_lines_of_business,
    serialize_line_of_business,
    update_line_of_business,
)
from .short_rate_service import (
    calculate_short_rate,
    create_short_rate_table,
    deactivate_short_rate_table,
    get_short_rate_table,
    list_short_rate_tables,
    serialize_short_rate_table,
    update_short_rate_table,
    validate_and_normalize_tiers,
)

__all__ = [
    "CatalogError",
    "apply_carrier_auto_offerings_preset",
    "calculate_short_rate",
    "create_insurance_company",
    "create_line_of_business",
    "create_short_rate_table",
    "deactivate_short_rate_table",
    "delete_insurance_company",
    "delete_line_of_business",
    "get_auto_offerings_catalogue",
    "get_carrier_auto_offerings",
    "get_insurance_company",
    "get_line_of_business",
    "get_short_rate_table",
    "list_insurance_companies",
    "list_lines_of_business",
    "list_short_rate_tables",
    "serialize_carrier_auto_offering",
    "serialize_insurance_company",
    "serialize_line_of_business",
    "serialize_short_rate_table",
    "update_insurance_company",
    "update_line_of_business",
    "update_short_rate_table",
    "upsert_carrier_auto_offerings",
    "validate_and_normalize_tiers",
]
