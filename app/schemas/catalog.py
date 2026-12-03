"""Pydantic v2 request and response contracts for Reference Catalogues.

Covers:
- Insurance Companies (`/api/insurance-companies`)
- Lines of Business (`/api/line-of-business`)
- Short-Rate Cancellation Tables & Calculator (`/api/short-rate/*`)
- Per-Insurer Auto Offerings Matrix (`/api/auto-offerings/*`)
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import Field, field_validator

from app.validation import LenientModel

BusinessSegmentLiteral = Literal["personal", "commercial"]
CoverageTypeLiteral = Literal["auto", "home", "commercial", "garage_auto"]
ShortRateTableTypeLiteral = Literal["lookup", "formula"]
ShortRateFormulaLiteral = Literal["pro_rata", "pro_rata_plus_penalty"]


def _empty_str_to_none(value: Any) -> Any:
    if isinstance(value, str) and value.strip() == "":
        return None
    return value


# ---------------------------------------------------------------------------
# Insurance Companies
# ---------------------------------------------------------------------------


class PhoneEntry(LenientModel):
    type: Annotated[str, Field(min_length=1, max_length=64)]
    number: Annotated[str, Field(min_length=1, max_length=64)]


class EmailEntry(LenientModel):
    type: Annotated[str, Field(min_length=1, max_length=64)]
    email: Annotated[str, Field(min_length=1, max_length=255)]


class InsuranceCompanyCreateRequest(LenientModel):
    name: Annotated[str, Field(min_length=1, max_length=200)]
    address1: Annotated[str | None, Field(default=None, max_length=512)] = None
    address2: Annotated[str | None, Field(default=None, max_length=512)] = None
    city: Annotated[str | None, Field(default=None, max_length=128)] = None
    province: Annotated[str | None, Field(default=None, max_length=2)] = None
    postal_code: Annotated[str | None, Field(default=None, max_length=32)] = None
    phones: Annotated[list[PhoneEntry] | None, Field(default=None, max_length=50)] = None
    emails: Annotated[list[EmailEntry] | None, Field(default=None, max_length=50)] = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Company name cannot be blank.")
        return cleaned

    @field_validator("province", mode="before")
    @classmethod
    def normalize_province(cls, value: Any) -> Any:
        cleaned = _empty_str_to_none(value)
        return cleaned.strip().upper() if isinstance(cleaned, str) else cleaned


class InsuranceCompanyUpdateRequest(LenientModel):
    name: Annotated[str | None, Field(default=None, min_length=1, max_length=200)] = None
    address1: Annotated[str | None, Field(default=None, max_length=512)] = None
    address2: Annotated[str | None, Field(default=None, max_length=512)] = None
    city: Annotated[str | None, Field(default=None, max_length=128)] = None
    province: Annotated[str | None, Field(default=None, max_length=2)] = None
    postal_code: Annotated[str | None, Field(default=None, max_length=32)] = None
    phones: Annotated[list[PhoneEntry] | None, Field(default=None, max_length=50)] = None
    emails: Annotated[list[EmailEntry] | None, Field(default=None, max_length=50)] = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Company name cannot be blank.")
        return cleaned

    @field_validator("province", mode="before")
    @classmethod
    def normalize_province(cls, value: Any) -> Any:
        cleaned = _empty_str_to_none(value)
        return cleaned.strip().upper() if isinstance(cleaned, str) else cleaned


class InsuranceCompanyResponse(LenientModel):
    id: int
    name: str
    address1: str | None = None
    address2: str | None = None
    city: str | None = None
    province: str | None = None
    postal_code: str | None = None
    phones: list[PhoneEntry] = Field(default_factory=list)
    emails: list[EmailEntry] = Field(default_factory=list)
    created_at: str | None = None
    google_contact_id: int | None = None
    active_agreements_count: int = 0
    short_rate_tables_count: int = 0
    auto_offerings_configured: bool = False


class InsuranceCompaniesListResponse(LenientModel):
    data: list[InsuranceCompanyResponse]
    total: int
    page: int
    per_page: int


# ---------------------------------------------------------------------------
# Lines of Business
# ---------------------------------------------------------------------------


class LineOfBusinessCreateRequest(LenientModel):
    name: Annotated[str, Field(min_length=1, max_length=128)]
    commission_rate: Decimal | None = None
    raw_lobs: Annotated[str | None, Field(default=None, max_length=512)] = None
    is_active: bool = True
    business_segment: BusinessSegmentLiteral | None = None
    coverage_type: CoverageTypeLiteral | None = None
    coverage_builder_rewrite_form_id: Annotated[int | None, Field(default=None, ge=1)] = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Line of business name cannot be blank.")
        return cleaned

    @field_validator("commission_rate", "business_segment", "coverage_type", mode="before")
    @classmethod
    def coerce_empty_to_none(cls, value: Any) -> Any:
        return _empty_str_to_none(value)

    @field_validator("commission_rate")
    @classmethod
    def check_rate_bounds(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and (not value.is_finite() or value < Decimal("0") or value > Decimal("1")):
            raise ValueError("commission_rate must be a finite decimal between 0 and 1.")
        return value


class LineOfBusinessUpdateRequest(LenientModel):
    name: Annotated[str | None, Field(default=None, min_length=1, max_length=128)] = None
    commission_rate: Decimal | None = None
    raw_lobs: Annotated[str | None, Field(default=None, max_length=512)] = None
    is_active: bool | None = None
    business_segment: BusinessSegmentLiteral | None = None
    coverage_type: CoverageTypeLiteral | None = None
    coverage_builder_rewrite_form_id: Annotated[int | None, Field(default=None, ge=1)] = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Line of business name cannot be blank.")
        return cleaned

    @field_validator("commission_rate", "business_segment", "coverage_type", mode="before")
    @classmethod
    def coerce_empty_to_none(cls, value: Any) -> Any:
        return _empty_str_to_none(value)

    @field_validator("commission_rate")
    @classmethod
    def check_rate_bounds(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and (not value.is_finite() or value < Decimal("0") or value > Decimal("1")):
            raise ValueError("commission_rate must be a finite decimal between 0 and 1.")
        return value


class LineOfBusinessResponse(LenientModel):
    id: int
    name: str
    commission_rate: float | None
    raw_lobs: str | None
    is_active: bool
    business_segment: BusinessSegmentLiteral | None
    coverage_type: CoverageTypeLiteral | None
    coverage_builder_rewrite_form_id: int | None = None
    coverage_builder_rewrite_form_name: str | None = None


# ---------------------------------------------------------------------------
# Short-Rate Cancellation Tables
# ---------------------------------------------------------------------------


class ShortRateLookupTier(LenientModel):
    day_from: int
    day_to: int
    retained_pct: float


class ShortRateFormulaTier(LenientModel):
    day_from: int
    day_to: int
    formula: ShortRateFormulaLiteral
    penalty_pct: float | None = None


ShortRateTier = ShortRateLookupTier | ShortRateFormulaTier


class ShortRateTableCreateRequest(LenientModel):
    insurance_company_id: Annotated[int, Field(ge=1)]
    line_of_business_id: Annotated[int | None, Field(default=None, ge=1)] = None
    name: Annotated[str, Field(min_length=1, max_length=200)]
    table_type: ShortRateTableTypeLiteral = "lookup"
    tiers: Annotated[list[dict[str, Any]], Field(min_length=1, max_length=400)]
    is_active: bool = True
    notes: Annotated[str | None, Field(default=None, max_length=2000)] = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Table name cannot be blank.")
        return cleaned


class ShortRateTableUpdateRequest(LenientModel):
    insurance_company_id: Annotated[int | None, Field(default=None, ge=1)] = None
    line_of_business_id: Annotated[int | None, Field(default=None, ge=1)] = None
    name: Annotated[str | None, Field(default=None, min_length=1, max_length=200)] = None
    table_type: ShortRateTableTypeLiteral | None = None
    tiers: Annotated[list[dict[str, Any]] | None, Field(default=None, max_length=400)] = None
    is_active: bool | None = None
    notes: Annotated[str | None, Field(default=None, max_length=2000)] = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Table name cannot be blank.")
        return cleaned


class ShortRateTableResponse(LenientModel):
    id: int
    insurance_company_id: int
    insurance_company_name: str | None = None
    line_of_business_id: int | None = None
    line_of_business_name: str | None = None
    name: str
    table_type: ShortRateTableTypeLiteral
    tiers: list[ShortRateTier] = Field(default_factory=list)
    is_active: bool
    notes: str | None = None
    created_at: str | None = None


class ShortRateTablesListResponse(LenientModel):
    data: list[ShortRateTableResponse]


class ShortRateTableEnvelope(LenientModel):
    data: ShortRateTableResponse


class ShortRateCalculateRequest(LenientModel):
    table_id: Annotated[int, Field(ge=1)]
    annual_premium: Decimal
    start_date: date
    expiry_date: date | None = None
    cancellation_date: date
    amount_paid: Decimal | None = None

    @field_validator("annual_premium")
    @classmethod
    def validate_finite_premium(cls, value: Decimal) -> Decimal:
        if not value.is_finite():
            raise ValueError("annual_premium must be a finite number.")
        return value

    @field_validator("amount_paid")
    @classmethod
    def validate_finite_amount_paid(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and not value.is_finite():
            raise ValueError("amount_paid must be a finite number.")
        return value


class ShortRateCalculateResultResponse(LenientModel):
    table_id: int
    table_name: str
    table_type: ShortRateTableTypeLiteral
    days_in_force: int
    term_days: int = 365
    annual_premium: str
    tier: ShortRateTier
    retained_pct: str
    retained_amount: str
    refund_amount: str
    pro_rata_earned: str | None = None
    penalty_pct: str | None = None
    penalty_amount: str | None = None
    amount_paid: str | None = None
    balance_due: str | None = None
    net_refund_amount: str | None = None


class ShortRateCalculateEnvelope(LenientModel):
    data: ShortRateCalculateResultResponse


# ---------------------------------------------------------------------------
# Per-Insurer Auto Offerings Matrix
# ---------------------------------------------------------------------------

AutoMarketSegmentLiteral = Literal["standard", "non_standard"]
AutoAbScopeLiteral = Literal["vehicle", "policy", "hybrid", "unverified"]
AutoOfferingAvailabilityLiteral = Literal[
    "available",
    "bundled_only",
    "built_in",
    "grandfathered",
    "unavailable",
    "unverified",
]
AutoOfferingGroupLiteral = Literal["core", "physical_damage", "endorsement", "protection"]
AutoOfferingScopeLiteral = Literal["vehicle", "policy", "operator"]
AutoLimitUnitLiteral = Literal["cad", "days"]
AutoBundleKindLiteral = Literal["mandatory_bundle", "fixed_package", "discount_bundle"]


class NumericRange(LenientModel):
    min: int | None = None
    max: int | None = None
    increment: int | None = None


class AutoOfferingCatalogueDefinition(LenientModel):
    code: str
    label: str
    group: AutoOfferingGroupLiteral
    default_scope: AutoOfferingScopeLiteral
    supports_limits: bool = False
    limit_unit: AutoLimitUnitLiteral = "cad"
    limit_presets: list[int] = Field(default_factory=list)
    supports_day_limits: bool = False
    day_limit_presets: list[int] = Field(default_factory=list)
    supports_deductibles: bool = False
    deductible_presets: list[int] = Field(default_factory=list)
    supports_durations: bool = False
    duration_month_presets: list[int] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)


class AutoOfferingCatalogueResponse(LenientModel):
    schema_version: int
    jurisdiction: str
    product: str
    market_segments: list[AutoMarketSegmentLiteral]
    policy_term_options: list[int]
    ab_scopes: list[AutoAbScopeLiteral]
    availability_statuses: list[AutoOfferingAvailabilityLiteral]
    groups: list[AutoOfferingGroupLiteral]
    scopes: list[AutoOfferingScopeLiteral]
    limit_units: list[AutoLimitUnitLiteral]
    bundle_kinds: list[AutoBundleKindLiteral]
    pak_codes: list[str]
    definitions: list[AutoOfferingCatalogueDefinition]


class AutoOfferingCatalogueEnvelope(LenientModel):
    data: AutoOfferingCatalogueResponse


class AutoCarrierOfferingItem(LenientModel):
    code: str
    availability: AutoOfferingAvailabilityLiteral = "unverified"
    scope: AutoOfferingScopeLiteral = "vehicle"
    carrier_form_code: str | None = None
    carrier_label: str | None = None
    limit_unit: AutoLimitUnitLiteral = "cad"
    allowed_limits: list[int] = Field(default_factory=list)
    limit_range: NumericRange | None = None
    allowed_deductibles: list[int] = Field(default_factory=list)
    deductible_range: NumericRange | None = None
    allowed_durations_months: list[int] = Field(default_factory=list)
    notes: str | None = None


class AutoCarrierBundleItem(LenientModel):
    coverage_code: str
    fixed_limit: int | None = None
    allowed_limits: list[int] = Field(default_factory=list)
    limit_unit: AutoLimitUnitLiteral | None = None
    fixed_duration_months: int | None = None
    allowed_durations_months: list[int] = Field(default_factory=list)
    notes: str | None = None


class AutoCarrierBundle(LenientModel):
    code: Annotated[str, Field(min_length=1, max_length=64)]
    carrier_form_code: str | None = None
    label: Annotated[str, Field(min_length=1, max_length=160)]
    bundle_kind: AutoBundleKindLiteral = "fixed_package"
    applied_pak_codes: list[str] = Field(default_factory=list)
    included_items: list[AutoCarrierBundleItem] = Field(default_factory=list)
    notes: str | None = None


class AutoCarrierOfferingUpsertRequest(LenientModel):
    market_segment: AutoMarketSegmentLiteral = "standard"
    policy_terms_months: Annotated[list[int], Field(default_factory=lambda: [12], max_length=10)]
    ab_scope: AutoAbScopeLiteral = "unverified"
    ab_death_funeral_coupled: bool = False
    offerings: Annotated[list[AutoCarrierOfferingItem], Field(default_factory=list, max_length=100)]
    bundles: Annotated[list[AutoCarrierBundle], Field(default_factory=list, max_length=50)]
    notes: Annotated[str | None, Field(default=None, max_length=2000)] = None


class AutoCarrierOfferingResponse(LenientModel):
    insurance_company_id: int
    insurance_company_name: str
    is_configured: bool
    has_preset: bool
    preset_key: str | None = None
    schema_version: int
    jurisdiction: str
    product: str
    market_segment: AutoMarketSegmentLiteral
    policy_terms_months: list[int]
    ab_scope: AutoAbScopeLiteral
    ab_death_funeral_coupled: bool
    offerings: list[AutoCarrierOfferingItem] = Field(default_factory=list)
    bundles: list[AutoCarrierBundle] = Field(default_factory=list)
    notes: str | None = None
    updated_by: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class AutoCarrierOfferingEnvelope(LenientModel):
    data: AutoCarrierOfferingResponse
