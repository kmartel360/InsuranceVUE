"""Pydantic v2 API contracts for Accounts and Test Account Reset (/api/accounts/*, /api/test-account-resets/*)."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import ConfigDict, Field, field_validator

from app.validation import LenientModel, PositiveStrictInt, StrictModel

_SIX_DIGIT_RE = re.compile(r"^[0-9]{6}$")
_SHA256_RE = re.compile(r"^[a-f0-9]{64}$")


# ---------------------------------------------------------------------------
# Account Core Records & Paginated Lists
# ---------------------------------------------------------------------------


class AccountRecordResponse(LenientModel):
    """Account wire record supporting dynamic field projections (``include=...``)."""

    model_config = ConfigDict(extra="allow", from_attributes=True)

    customer_code: str
    name: str
    customer_type: str | None = None
    contact: str | None = None
    primary_phone: str | None = None
    primary_email: str | None = None
    phones: list[dict[str, Any]] | None = None
    emails: list[dict[str, Any]] | None = None
    address1: str | None = None
    address2: str | None = None
    city: str | None = None
    province: str | None = None
    postal_code: str | None = None
    active: bool | None = None
    is_prospect: bool | None = None
    lifecycle_status: str | None = None
    source: str | None = None
    prospect_stage: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    version: int | None = None
    notes: str | None = None
    brokerage_id: int | None = None
    branch_id: int | None = None
    writing_user_id: int | None = None
    follow_up_date: str | None = None
    do_not_solicit: bool | None = None
    estimated_annual_premium: float | None = None
    converted_from_prospect_id: int | None = None
    policy_rewrite_enabled: bool | None = None
    policy_rewrite_available: bool | None = None
    policy_rewrite_global_enabled: bool | None = None
    is_test_data: bool | None = None
    policies: list[dict[str, Any]] | None = None
    quotes: list[dict[str, Any]] | None = None
    account_members: list[dict[str, Any]] | None = None
    total_premium: float | None = None
    total_premium_formatted: str | None = None
    total_commission: float | None = None
    total_commission_formatted: str | None = None


class AccountPaginationMeta(LenientModel):
    total: int
    page: int
    limit: int
    pages: int


class AccountListResponse(LenientModel):
    data: list[AccountRecordResponse]
    total: int
    page: int | None = None
    per_page: int | None = None
    pagination: AccountPaginationMeta | None = None


# ---------------------------------------------------------------------------
# Accounts Search & Code Generation
# ---------------------------------------------------------------------------


class AccountSearchResultResponse(LenientModel):
    customer_code: str
    customer_type: str | None
    name: str
    email: str | None
    phone: str | None
    city: str | None
    province: str | None
    matching_policy: str | None


class GeneratedCustomerCodeData(LenientModel):
    customer_code: str


class GeneratedCustomerCodeResponse(LenientModel):
    success: bool = True
    data: GeneratedCustomerCodeData


# ---------------------------------------------------------------------------
# Account Policy Rewrite Enrollment
# ---------------------------------------------------------------------------


class AccountPolicyRewriteEnrollmentRequest(StrictModel):
    enabled: bool
    version: PositiveStrictInt


class AccountPolicyRewriteEnrollmentData(LenientModel):
    policy_rewrite_enabled: bool
    policy_rewrite_available: bool
    policy_rewrite_global_enabled: bool
    version: int


class AccountPolicyRewriteEnrollmentResponse(LenientModel):
    success: bool = True
    data: AccountPolicyRewriteEnrollmentData


# ---------------------------------------------------------------------------
# Account Merge & Customer Code Change
# ---------------------------------------------------------------------------


class AccountMergeRequest(StrictModel):
    dry_run: bool = False
    preview_token: str | None = None
    target_version: PositiveStrictInt | None = None
    source_version: PositiveStrictInt | None = None

    @field_validator("preview_token")
    @classmethod
    def _validate_token(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not _SHA256_RE.fullmatch(value):
            raise ValueError("preview_token must be a 64-character lowercase hex SHA-256 digest.")
        return value


class AccountMergePreviewResponse(LenientModel):
    dry_run: Literal[True] = True
    preview: dict[str, Any]


class AccountMergeResultResponse(LenientModel):
    status: Literal["merged"] = "merged"
    message: str
    details: dict[str, Any]


class ChangeCustomerCodeRequest(StrictModel):
    version: PositiveStrictInt
    new_customer_code: str = Field(min_length=6, max_length=6)

    @field_validator("new_customer_code")
    @classmethod
    def _validate_code(cls, value: str) -> str:
        if not _SIX_DIGIT_RE.fullmatch(value):
            raise ValueError("new_customer_code must be exactly 6 digits.")
        return value


class ChangeCustomerCodeResponse(LenientModel):
    message: str
    old_code: str
    new_code: str
    affected_records: dict[str, int]


# ---------------------------------------------------------------------------
# Account Financials
# ---------------------------------------------------------------------------


class FinancialYearlySummaryResponse(LenientModel):
    year: int
    new_biz_commission: float
    renewal_commission: float
    total_commission: float
    total_premium: float


class FinancialPolicySummaryResponse(LenientModel):
    policy_number: str
    line_of_business: str | None
    insurance_company: str | None
    total_premium: float
    total_commission: float
    first_date: str | None
    last_date: str | None


class FinancialTransactionResponse(LenientModel):
    id: int
    date: str
    policy_number: str | None
    type: str | None
    lob: str | None
    insurer: str | None
    premium: float
    commission: float
    statement_month: str | None


class AccountFinancialsData(LenientModel):
    yearly_summary: list[FinancialYearlySummaryResponse]
    policy_summary: list[FinancialPolicySummaryResponse]
    transactions: list[FinancialTransactionResponse]
    lifetime_commission: float
    lifetime_premium: float


class AccountFinancialsResponse(LenientModel):
    success: bool = True
    data: AccountFinancialsData


# ---------------------------------------------------------------------------
# Test Account Reset (/api/accounts/{code}/test-reset & /api/test-account-resets/*)
# ---------------------------------------------------------------------------


class TestAccountResetPreviewResponse(LenientModel):
    customer_code: str
    account_name: str
    version: int
    preview_token: str
    counts: dict[str, int]
    preserved_member_ids: list[int]
    file_count: int
    file_bytes: int


class TestAccountResetStateData(LenientModel):
    enabled: bool
    is_test_data: bool
    version: int
    preview: TestAccountResetPreviewResponse | None


class TestAccountResetStateResponse(LenientModel):
    success: bool = True
    data: TestAccountResetStateData


class TestAccountMarkRequest(StrictModel):
    version: PositiveStrictInt
    confirmation_code: str = Field(min_length=6, max_length=6)
    is_test_data: bool

    @field_validator("confirmation_code")
    @classmethod
    def _validate_code(cls, value: str) -> str:
        if not _SIX_DIGIT_RE.fullmatch(value):
            raise ValueError("confirmation_code must be a 6-digit customer code.")
        return value


class TestAccountMarkData(LenientModel):
    is_test_data: bool
    version: int


class TestAccountMarkResponse(LenientModel):
    success: bool = True
    data: TestAccountMarkData


class TestAccountDeleteRequest(StrictModel):
    version: PositiveStrictInt
    confirmation_code: str = Field(min_length=6, max_length=6)
    preview_token: str = Field(min_length=64, max_length=64)

    @field_validator("confirmation_code")
    @classmethod
    def _validate_code(cls, value: str) -> str:
        if not _SIX_DIGIT_RE.fullmatch(value):
            raise ValueError("confirmation_code must be a 6-digit customer code.")
        return value

    @field_validator("preview_token")
    @classmethod
    def _validate_token(cls, value: str) -> str:
        if not _SHA256_RE.fullmatch(value):
            raise ValueError("preview_token must be a 64-character lowercase hex SHA-256 digest.")
        return value


class TestAccountResetResultData(LenientModel):
    reset_id: str
    cleanup_pending: bool


class TestAccountResetResultResponse(LenientModel):
    success: bool = True
    data: TestAccountResetResultData
    message: str | None = None


class PendingTestAccountResetItem(LenientModel):
    reset_id: str
    customer_code: str
    created_at: str


class PendingTestAccountResetsResponse(LenientModel):
    success: bool = True
    data: list[PendingTestAccountResetItem]
