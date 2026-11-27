"""Pydantic v2 request and response contracts for Reference Catalogues.

Covers:
- Insurance Companies (`/api/insurance-companies`)
- Lines of Business (`/api/line-of-business` & legacy `/api/policy-types` alias)
- Short-Rate Cancellation Tables & Calculator (`/api/short-rate/*`)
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
    phone: Annotated[str | None, Field(default=None, max_length=32)] = None
    phones: list[PhoneEntry] | None = None
    emails: list[EmailEntry] | None = None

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
    phone: Annotated[str | None, Field(default=None, max_length=32)] = None
    phones: list[PhoneEntry] | None = None
    emails: list[EmailEntry] | None = None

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
    phone: str | None = None
    phones: list[PhoneEntry] = Field(default_factory=list)
    emails: list[EmailEntry] = Field(default_factory=list)
    created_at: str | None = None
    google_contact_id: int | None = None
    active_agreements_count: int = 0
    short_rate_tables_count: int = 0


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
    coverage_template_id: int | None = None
    coverage_builder_rewrite_form_id: int | None = None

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
        if value is not None and (value < Decimal("0") or value > Decimal("1")):
            raise ValueError("commission_rate must be between 0 and 1.")
        return value


class LineOfBusinessUpdateRequest(LenientModel):
    name: Annotated[str | None, Field(default=None, min_length=1, max_length=128)] = None
    commission_rate: Decimal | None = None
    raw_lobs: Annotated[str | None, Field(default=None, max_length=512)] = None
    is_active: bool | None = None
    business_segment: BusinessSegmentLiteral | None = None
    coverage_type: CoverageTypeLiteral | None = None
    coverage_template_id: int | None = None
    coverage_builder_rewrite_form_id: int | None = None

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
        if value is not None and (value < Decimal("0") or value > Decimal("1")):
            raise ValueError("commission_rate must be between 0 and 1.")
        return value


class LineOfBusinessResponse(LenientModel):
    id: int
    name: str
    commission_rate: float | None
    raw_lobs: str | None
    is_active: bool
    business_segment: BusinessSegmentLiteral | None
    coverage_type: CoverageTypeLiteral | None
    coverage_template_id: int | None
    coverage_template_name: str | None = None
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
    insurance_company_id: int
    line_of_business_id: int | None = None
    name: Annotated[str, Field(min_length=1, max_length=200)]
    table_type: ShortRateTableTypeLiteral = "lookup"
    tiers: list[dict[str, Any]]
    is_active: bool = True
    notes: str | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Table name cannot be blank.")
        return cleaned


class ShortRateTableUpdateRequest(LenientModel):
    insurance_company_id: int | None = None
    line_of_business_id: int | None = None
    name: Annotated[str | None, Field(default=None, min_length=1, max_length=200)] = None
    table_type: ShortRateTableTypeLiteral | None = None
    tiers: list[dict[str, Any]] | None = None
    is_active: bool | None = None
    notes: str | None = None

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
    table_id: int
    annual_premium: Decimal
    start_date: date
    cancellation_date: date


class ShortRateCalculateResultResponse(LenientModel):
    table_id: int
    table_name: str
    table_type: ShortRateTableTypeLiteral
    days_in_force: int
    annual_premium: str
    tier: ShortRateTier
    retained_pct: str
    retained_amount: str
    refund_amount: str
    pro_rata_earned: str | None = None
    penalty_pct: str | None = None
    penalty_amount: str | None = None


class ShortRateCalculateEnvelope(LenientModel):
    data: ShortRateCalculateResultResponse
