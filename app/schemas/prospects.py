"""Pydantic v2 API contracts for Prospects and Rewrite X-Dates (/api/prospects/*)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Literal

from pydantic import Field, field_validator

from app.validation import LenientModel, PositiveStrictInt, StrictModel

ProspectStatusLiteral = Literal["new", "contacted", "quoted", "won", "lost"]
ProspectSourceLiteral = Literal["referral", "cold_call", "web", "walk_in", "other"]
CustomerTypeLiteral = Literal["personal", "commercial"]
XDateActionLiteral = Literal["next_year", "ignore"]


def _empty_str_to_none(value: Any) -> Any:
    if isinstance(value, str) and value.strip() == "":
        return None
    return value


class ProspectQuoteSummaryResponse(LenientModel):
    id: int
    version: int
    client_customer_code: str
    status: str
    policy_number: str | None
    insurance_company_name: str
    line_of_business_name: str
    coverage_type: str | None
    contract_type: str | None
    start_date: str
    expiry_date: str
    premium: float | None


class ProspectResponse(LenientModel):
    id: str
    version: int
    customer_code: str
    customer_type: CustomerTypeLiteral
    first_name: str | None
    last_name: str | None
    company_name: str | None
    display_name: str
    phones: list[dict[str, Any]]
    emails: list[dict[str, Any]]
    address: str | None
    city: str | None
    province: str | None
    postal_code: str | None
    source: str | None
    status: str
    lifecycle_status: str | None
    prospect_stage: str | None
    is_prospect: bool
    do_not_solicit: bool
    notes: str | None
    follow_up_date: str | None
    estimated_annual_premium: float | None
    lines_of_business_interest: list[str]
    brokerage_id: int | None
    branch_id: int | None
    assigned_user_id: int | None
    assigned_user_name: str | None
    created_at: str | None
    updated_at: str | None
    quotes: list[ProspectQuoteSummaryResponse]


class ProspectsMetaResponse(LenientModel):
    page: int
    per_page: int
    total: int
    pages: int


class ProspectsListResponse(LenientModel):
    success: bool = True
    data: list[ProspectResponse]
    meta: ProspectsMetaResponse | None = None


class ProspectDetailResponse(LenientModel):
    success: bool = True
    data: ProspectResponse


class ProspectDeleteResponse(LenientModel):
    success: bool = True
    message: str


class ProspectCreateRequest(StrictModel):
    name: str | None = Field(default=None, max_length=256)
    first_name: str | None = Field(default=None, max_length=128)
    last_name: str | None = Field(default=None, max_length=128)
    company_name: str | None = Field(default=None, max_length=256)
    contact: str | None = Field(default=None, max_length=256)
    customer_type: CustomerTypeLiteral = "personal"
    phones: list[dict[str, Any]] | None = None
    emails: list[dict[str, Any]] | None = None
    address: str | None = Field(default=None, max_length=512)
    city: str | None = Field(default=None, max_length=128)
    province: str | None = Field(default=None, max_length=64)
    postal_code: str | None = Field(default=None, max_length=32)
    notes: str | None = None
    active: bool = True
    status: str | None = Field(default=None, max_length=64)
    lifecycle_status: str | None = Field(default=None, max_length=64)
    source: str | None = Field(default=None, max_length=64)
    prospect_stage: str | None = Field(default=None, max_length=64)
    do_not_solicit: bool = False
    follow_up_date: date | None = None
    estimated_annual_premium: Decimal | None = Field(default=None, ge=Decimal("0"))
    brokerage_id: PositiveStrictInt | None = None
    branch_id: PositiveStrictInt | None = None
    writing_user_id: PositiveStrictInt | None = None
    assigned_user_id: PositiveStrictInt | None = None

    @field_validator("follow_up_date", "estimated_annual_premium", mode="before")
    @classmethod
    def _clean_empty(cls, value: Any) -> Any:
        return _empty_str_to_none(value)


class ProspectUpdateRequest(StrictModel):
    version: PositiveStrictInt | None = None
    name: str | None = Field(default=None, max_length=256)
    first_name: str | None = Field(default=None, max_length=128)
    last_name: str | None = Field(default=None, max_length=128)
    company_name: str | None = Field(default=None, max_length=256)
    contact: str | None = Field(default=None, max_length=256)
    customer_type: CustomerTypeLiteral | None = None
    phones: list[dict[str, Any]] | None = None
    emails: list[dict[str, Any]] | None = None
    address: str | None = Field(default=None, max_length=512)
    city: str | None = Field(default=None, max_length=128)
    province: str | None = Field(default=None, max_length=64)
    postal_code: str | None = Field(default=None, max_length=32)
    notes: str | None = None
    active: bool | None = None
    status: str | None = Field(default=None, max_length=64)
    lifecycle_status: str | None = Field(default=None, max_length=64)
    source: str | None = Field(default=None, max_length=64)
    prospect_stage: str | None = Field(default=None, max_length=64)
    do_not_solicit: bool | None = None
    follow_up_date: date | None = None
    estimated_annual_premium: Decimal | None = Field(default=None, ge=Decimal("0"))
    brokerage_id: PositiveStrictInt | None = None
    branch_id: PositiveStrictInt | None = None
    writing_user_id: PositiveStrictInt | None = None
    assigned_user_id: PositiveStrictInt | None = None

    @field_validator("follow_up_date", "estimated_annual_premium", mode="before")
    @classmethod
    def _clean_empty(cls, value: Any) -> Any:
        return _empty_str_to_none(value)


class ProspectConvertRequest(StrictModel):
    version: PositiveStrictInt


class ProspectConvertResponse(LenientModel):
    success: bool = True
    message: str
    customer_code: str
    version: int
    data: ProspectResponse


class ProspectEmailLogRequest(StrictModel):
    version: PositiveStrictInt
    quote_id: PositiveStrictInt
    quote_version: PositiveStrictInt
    subject: str = Field(default="", max_length=1000)
    schedule_follow_up: bool = False


class ProspectEmailLogResponse(LenientModel):
    success: bool = True
    notes: str | None
    version: int
    follow_up_date: str | None


class XDateProspectInfoResponse(LenientModel):
    id: str
    version: int
    display_name: str
    status: str | None
    do_not_solicit: bool
    emails: list[dict[str, Any]]
    phones: list[dict[str, Any]]


class XDateRecordResponse(ProspectQuoteSummaryResponse):
    x_date: str
    x_date_follow_up_date: str | None
    days_remaining: int
    overdue: bool
    prospect: XDateProspectInfoResponse


class XDatesListResponse(LenientModel):
    success: bool = True
    data: list[XDateRecordResponse]


class XDateActionRequest(StrictModel):
    action: XDateActionLiteral
    version: PositiveStrictInt


class XDateActionResultResponse(LenientModel):
    id: int
    version: int
    action: XDateActionLiteral
    x_date: str
    x_date_follow_up_date: str | None
    x_date_dismissed_at: str | None


class XDateActionEnvelope(LenientModel):
    success: bool = True
    data: XDateActionResultResponse
