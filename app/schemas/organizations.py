"""Pydantic v2 request and response contracts for Organizations (Brokerages, Branches & Split Agreements)."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import Field, field_validator, model_validator

from app.validation import LenientModel

TransactionTypeLiteral = Literal["NBS", "RWL"]
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_OFFICE_CODE_RE = re.compile(r"^[A-Za-z0-9_-]{2,20}$")
_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _empty_to_none(value: Any) -> Any:
    if isinstance(value, str) and value.strip() == "":
        return None
    return value


def _validate_optional_email(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if not _EMAIL_RE.fullmatch(cleaned):
        raise ValueError("Not a valid email address.")
    return cleaned


def _normalize_province(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip().upper()
    if not cleaned:
        return None
    if len(cleaned) != 2 or not cleaned.isalpha():
        raise ValueError("Province must be a 2-letter code (e.g. ON, AB).")
    return cleaned


def _validate_office_code(value: str) -> str:
    cleaned = value.strip().upper()
    if not _OFFICE_CODE_RE.fullmatch(cleaned):
        raise ValueError("Office code must be 2–20 alphanumeric, hyphen, or underscore characters.")
    return cleaned


# ---------------------------------------------------------------------------
# Brokerage Requests & Responses
# ---------------------------------------------------------------------------


class BrokerageCreateRequest(LenientModel):
    name: Annotated[str, Field(min_length=1, max_length=255)]
    legal_name: Annotated[str | None, Field(default=None, max_length=255)] = None
    tax_id: Annotated[str | None, Field(default=None, max_length=50)] = None
    address_line1: Annotated[str | None, Field(default=None, max_length=255)] = None
    address: Annotated[str | None, Field(default=None, max_length=255)] = None
    address_line2: Annotated[str | None, Field(default=None, max_length=255)] = None
    city: Annotated[str | None, Field(default=None, max_length=100)] = None
    province: Annotated[str | None, Field(default=None, max_length=2)] = None
    postal_code: Annotated[str | None, Field(default=None, max_length=10)] = None
    country: Annotated[str, Field(default="CA", min_length=2, max_length=2)] = "CA"
    phone: Annotated[str | None, Field(default=None, max_length=20)] = None
    email: Annotated[str | None, Field(default=None, max_length=255)] = None
    website: Annotated[str | None, Field(default=None, max_length=255)] = None
    logo_url: Annotated[str | None, Field(default=None, max_length=500)] = None
    primary_color: Annotated[str | None, Field(default=None, max_length=7)] = None
    default_commission_structure_id: int | None = None
    is_active: bool = True

    @field_validator(
        "legal_name",
        "tax_id",
        "address_line1",
        "address",
        "address_line2",
        "city",
        "province",
        "postal_code",
        "phone",
        "email",
        "website",
        "logo_url",
        "primary_color",
        mode="before",
    )
    @classmethod
    def coerce_empty(cls, v: Any) -> Any:
        return _empty_to_none(v)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Brokerage name is required.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str | None) -> str | None:
        return _validate_optional_email(v)

    @field_validator("province")
    @classmethod
    def validate_province(cls, v: str | None) -> str | None:
        return _normalize_province(v)

    @field_validator("country")
    @classmethod
    def validate_country(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("primary_color")
    @classmethod
    def validate_color(cls, v: str | None) -> str | None:
        if v is not None and not _HEX_COLOR_RE.fullmatch(v):
            raise ValueError("Primary color must be a 6-digit hex code like #1E40AF.")
        return v


class BrokerageUpdateRequest(LenientModel):
    name: Annotated[str | None, Field(default=None, min_length=1, max_length=255)] = None
    legal_name: Annotated[str | None, Field(default=None, max_length=255)] = None
    tax_id: Annotated[str | None, Field(default=None, max_length=50)] = None
    address_line1: Annotated[str | None, Field(default=None, max_length=255)] = None
    address: Annotated[str | None, Field(default=None, max_length=255)] = None
    address_line2: Annotated[str | None, Field(default=None, max_length=255)] = None
    city: Annotated[str | None, Field(default=None, max_length=100)] = None
    province: Annotated[str | None, Field(default=None, max_length=2)] = None
    postal_code: Annotated[str | None, Field(default=None, max_length=10)] = None
    country: Annotated[str | None, Field(default=None, min_length=2, max_length=2)] = None
    phone: Annotated[str | None, Field(default=None, max_length=20)] = None
    email: Annotated[str | None, Field(default=None, max_length=255)] = None
    website: Annotated[str | None, Field(default=None, max_length=255)] = None
    logo_url: Annotated[str | None, Field(default=None, max_length=500)] = None
    primary_color: Annotated[str | None, Field(default=None, max_length=7)] = None
    default_commission_structure_id: int | None = None
    is_active: bool | None = None

    @field_validator(
        "legal_name",
        "tax_id",
        "address_line1",
        "address",
        "address_line2",
        "city",
        "province",
        "postal_code",
        "phone",
        "email",
        "website",
        "logo_url",
        "primary_color",
        mode="before",
    )
    @classmethod
    def coerce_empty(cls, v: Any) -> Any:
        return _empty_to_none(v)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Brokerage name cannot be blank.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str | None) -> str | None:
        return _validate_optional_email(v)

    @field_validator("province")
    @classmethod
    def validate_province(cls, v: str | None) -> str | None:
        return _normalize_province(v)

    @field_validator("country")
    @classmethod
    def validate_country(cls, v: str | None) -> str | None:
        return v.strip().upper() if v else None

    @field_validator("primary_color")
    @classmethod
    def validate_color(cls, v: str | None) -> str | None:
        if v is not None and not _HEX_COLOR_RE.fullmatch(v):
            raise ValueError("Primary color must be a 6-digit hex code like #1E40AF.")
        return v


class BrokerageResponse(LenientModel):
    id: int
    name: str
    legal_name: str | None
    tax_id: str | None
    address_line1: str | None
    address_line2: str | None
    city: str | None
    province: str | None
    postal_code: str | None
    country: str
    phone: str | None
    email: str | None
    website: str | None
    logo_url: str | None
    primary_color: str | None
    default_commission_structure_id: int | None
    is_active: bool
    created_at: str | None
    updated_at: str | None
    total_branches: int = 0
    active_users: int = 0


class BrokerageStatsResponse(LenientModel):
    total_branches: int
    active_branches: int
    total_users: int
    active_users: int


class BrokeragesListResponse(LenientModel):
    success: bool = True
    brokerages: list[BrokerageResponse]
    count: int


class BrokerageDetailResponse(LenientModel):
    success: bool = True
    brokerage: BrokerageResponse
    stats: BrokerageStatsResponse


class BrokerageMutationResponse(LenientModel):
    success: bool = True
    brokerage: BrokerageResponse
    message: str


# ---------------------------------------------------------------------------
# Branch Requests & Responses
# ---------------------------------------------------------------------------


class BranchCreateRequest(LenientModel):
    brokerage_id: int
    office_code: Annotated[str, Field(min_length=2, max_length=20)]
    name: Annotated[str, Field(min_length=1, max_length=255)]
    address1: Annotated[str | None, Field(default=None, max_length=255)] = None
    address2: Annotated[str | None, Field(default=None, max_length=255)] = None
    city: Annotated[str | None, Field(default=None, max_length=100)] = None
    province: Annotated[str | None, Field(default=None, max_length=2)] = None
    postal_code: Annotated[str | None, Field(default=None, max_length=10)] = None
    phone: Annotated[str | None, Field(default=None, max_length=20)] = None
    email: Annotated[str | None, Field(default=None, max_length=255)] = None
    manager_user_id: int | None = None
    commission_structure_id: int | None = None
    branch_type: Annotated[str, Field(default="standard", max_length=20)] = "standard"
    parent_branch_id: int | None = None
    cost_center_code: Annotated[str | None, Field(default=None, max_length=50)] = None
    region: Annotated[str | None, Field(default=None, max_length=100)] = None
    separate_accounting: bool = False
    target_monthly_revenue: Decimal | None = None
    target_monthly_policies: int | None = None
    is_active: bool = True

    @field_validator(
        "address1",
        "address2",
        "city",
        "province",
        "postal_code",
        "phone",
        "email",
        "cost_center_code",
        "region",
        "target_monthly_revenue",
        mode="before",
    )
    @classmethod
    def coerce_empty(cls, v: Any) -> Any:
        return _empty_to_none(v)

    @field_validator("office_code")
    @classmethod
    def check_office_code(cls, v: str) -> str:
        return _validate_office_code(v)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Branch name is required.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str | None) -> str | None:
        return _validate_optional_email(v)

    @field_validator("province")
    @classmethod
    def validate_province(cls, v: str | None) -> str | None:
        return _normalize_province(v)


class BranchUpdateRequest(LenientModel):
    brokerage_id: int | None = None
    office_code: Annotated[str | None, Field(default=None, min_length=2, max_length=20)] = None
    name: Annotated[str | None, Field(default=None, min_length=1, max_length=255)] = None
    address1: Annotated[str | None, Field(default=None, max_length=255)] = None
    address2: Annotated[str | None, Field(default=None, max_length=255)] = None
    city: Annotated[str | None, Field(default=None, max_length=100)] = None
    province: Annotated[str | None, Field(default=None, max_length=2)] = None
    postal_code: Annotated[str | None, Field(default=None, max_length=10)] = None
    phone: Annotated[str | None, Field(default=None, max_length=20)] = None
    email: Annotated[str | None, Field(default=None, max_length=255)] = None
    manager_user_id: int | None = None
    commission_structure_id: int | None = None
    branch_type: Annotated[str | None, Field(default=None, max_length=20)] = None
    parent_branch_id: int | None = None
    cost_center_code: Annotated[str | None, Field(default=None, max_length=50)] = None
    region: Annotated[str | None, Field(default=None, max_length=100)] = None
    separate_accounting: bool | None = None
    target_monthly_revenue: Decimal | None = None
    target_monthly_policies: int | None = None
    is_active: bool | None = None

    @field_validator(
        "office_code",
        "address1",
        "address2",
        "city",
        "province",
        "postal_code",
        "phone",
        "email",
        "cost_center_code",
        "region",
        "target_monthly_revenue",
        mode="before",
    )
    @classmethod
    def coerce_empty(cls, v: Any) -> Any:
        return _empty_to_none(v)

    @field_validator("office_code")
    @classmethod
    def check_office_code(cls, v: str | None) -> str | None:
        return _validate_office_code(v) if v is not None else None

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Branch name cannot be blank.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str | None) -> str | None:
        return _validate_optional_email(v)

    @field_validator("province")
    @classmethod
    def validate_province(cls, v: str | None) -> str | None:
        return _normalize_province(v)


class BranchResponse(LenientModel):
    id: int
    brokerage_id: int
    brokerage_name: str | None
    office_code: str
    name: str
    address1: str | None
    address2: str | None
    city: str | None
    province: str | None
    postal_code: str | None
    phone: str | None
    email: str | None
    manager_user_id: int | None
    commission_structure_id: int | None
    branch_type: str
    parent_branch_id: int | None
    cost_center_code: str | None
    region: str | None
    separate_accounting: bool
    target_monthly_revenue: float | None
    target_monthly_policies: int | None
    is_active: bool
    created_at: str | None
    updated_at: str | None


class BranchUserSummary(LenientModel):
    id: int
    username: str | None
    email: str
    first_name: str | None
    last_name: str | None
    full_name: str
    role: str
    is_active: bool
    employee_number: str | None
    license_number: str | None
    license_expiry: str | None


class BranchStatsResponse(LenientModel):
    total_users: int
    active_users: int
    total_policies: int
    monthly_premium: float


class BranchesListResponse(LenientModel):
    success: bool = True
    branches: list[BranchResponse]
    count: int


class BranchMutationResponse(LenientModel):
    success: bool = True
    branch: BranchResponse
    message: str


# ---------------------------------------------------------------------------
# Split Agreements (Brokerage <-> Branch and Branch <-> User)
# ---------------------------------------------------------------------------


class BrokerageAgreementCreateRequest(LenientModel):
    transaction_type: TransactionTypeLiteral
    brokerage_percentage: Annotated[Decimal, Field(ge=Decimal("0"), le=Decimal("100"))]
    effective_date: date | None = None
    end_date: date | None = None
    is_active: bool = True
    notes: Annotated[str | None, Field(default=None, max_length=512)] = None
    auto_close_previous: bool = False

    @field_validator("effective_date", "end_date", "notes", mode="before")
    @classmethod
    def coerce_empty(cls, v: Any) -> Any:
        return _empty_to_none(v)

    @model_validator(mode="after")
    def validate_dates(self) -> BrokerageAgreementCreateRequest:
        if self.effective_date and self.end_date and self.end_date < self.effective_date:
            raise ValueError("End date must be on or after effective date.")
        return self


class BrokerageAgreementUpdateRequest(LenientModel):
    transaction_type: TransactionTypeLiteral | None = None
    brokerage_percentage: Annotated[Decimal | None, Field(default=None, ge=Decimal("0"), le=Decimal("100"))] = None
    effective_date: date | None = None
    end_date: date | None = None
    is_active: bool | None = None
    notes: Annotated[str | None, Field(default=None, max_length=512)] = None

    @field_validator("effective_date", "end_date", "notes", mode="before")
    @classmethod
    def coerce_empty(cls, v: Any) -> Any:
        return _empty_to_none(v)


class BrokerageAgreementResponse(LenientModel):
    id: int
    brokerage_id: int
    branch_id: int
    transaction_type: TransactionTypeLiteral
    brokerage_percentage: float
    branch_percentage: float
    effective_date: str | None
    end_date: str | None
    is_active: bool
    notes: str | None
    created_at: str | None


class BrokerageAgreementsListResponse(LenientModel):
    success: bool = True
    agreements: list[BrokerageAgreementResponse]
    branch_id: int


class BrokerageAgreementMutationResponse(LenientModel):
    success: bool = True
    agreement: BrokerageAgreementResponse
    auto_closed_agreement_id: int | None = None


class AgreementUserSummary(LenientModel):
    id: int
    username: str | None
    email: str
    first_name: str | None
    last_name: str | None
    full_name: str


class UserAgreementCreateRequest(LenientModel):
    user_id: int
    transaction_type: TransactionTypeLiteral
    user_percentage: Annotated[Decimal, Field(ge=Decimal("0"), le=Decimal("100"))]
    effective_date: date | None = None
    end_date: date | None = None
    is_active: bool = True
    allow_chargeback: bool = True
    notes: Annotated[str | None, Field(default=None, max_length=512)] = None
    auto_close_previous: bool = False

    @field_validator("effective_date", "end_date", "notes", mode="before")
    @classmethod
    def coerce_empty(cls, v: Any) -> Any:
        return _empty_to_none(v)

    @model_validator(mode="after")
    def validate_dates(self) -> UserAgreementCreateRequest:
        if self.effective_date and self.end_date and self.end_date < self.effective_date:
            raise ValueError("End date must be on or after effective date.")
        return self


class UserAgreementUpdateRequest(LenientModel):
    transaction_type: TransactionTypeLiteral | None = None
    user_percentage: Annotated[Decimal | None, Field(default=None, ge=Decimal("0"), le=Decimal("100"))] = None
    effective_date: date | None = None
    end_date: date | None = None
    is_active: bool | None = None
    allow_chargeback: bool | None = None
    notes: Annotated[str | None, Field(default=None, max_length=512)] = None

    @field_validator("effective_date", "end_date", "notes", mode="before")
    @classmethod
    def coerce_empty(cls, v: Any) -> Any:
        return _empty_to_none(v)


class UserAgreementResponse(LenientModel):
    id: int
    branch_id: int
    branch_name: str | None
    user_id: int
    transaction_type: TransactionTypeLiteral
    user_percentage: float
    effective_date: str | None
    end_date: str | None
    is_active: bool
    allow_chargeback: bool
    notes: str | None
    created_at: str | None
    user: AgreementUserSummary | None = None


class UserAgreementsListResponse(LenientModel):
    success: bool = True
    agreements: list[UserAgreementResponse]
    branch_id: int | None = None


class UserAgreementMutationResponse(LenientModel):
    success: bool = True
    agreement: UserAgreementResponse
    auto_closed_agreement_id: int | None = None


class BranchDetailResponse(LenientModel):
    success: bool = True
    branch: BranchResponse
    brokerage: BrokerageResponse
    users: list[BranchUserSummary]
    stats: BranchStatsResponse
    brokerage_agreements: list[BrokerageAgreementResponse]
    user_agreements: list[UserAgreementResponse]


# ---------------------------------------------------------------------------
# User Assignment & Branch Performance Responses
# ---------------------------------------------------------------------------


class UnassignedUserSummary(LenientModel):
    id: int
    username: str | None
    email: str
    full_name: str


class UnassignedUsersResponse(LenientModel):
    success: bool = True
    users: list[UnassignedUserSummary]


class AssignUserResponse(LenientModel):
    success: bool = True
    message: str
    user_id: int
    branch_id: int
    brokerage_id: int


class RemoveUserResponse(LenientModel):
    success: bool = True
    message: str
    user_id: int


class OrganizationDeleteResponse(LenientModel):
    success: bool = True
    message: str


class BranchPerformanceMetrics(LenientModel):
    total_policies: int
    new_business: int
    renewals: int
    cancellations: int
    total_premium: float
    total_commission: float
    brokerage_share: float
    branch_share: float
    agents_share: float


class TopAgentMetric(LenientModel):
    user_id: int
    username: str | None
    full_name: str
    policies: int
    premium: float
    commission: float


class BranchPerformanceResponse(LenientModel):
    success: bool = True
    branch_id: int
    period: str
    metrics: BranchPerformanceMetrics
    top_agents: list[TopAgentMetric]
