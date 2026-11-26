"""Pydantic v2 API contracts for Track A CRM Slice A1 (Search, Dashboard, Additional Interests, Referrals)."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

from app.validation import LenientModel, StrictModel

ReferralStatusLiteral = Literal["new", "contacted", "scheduled", "quoted", "converted", "lost"]


# ---------------------------------------------------------------------------
# Global Search (/api/search)
# ---------------------------------------------------------------------------


class SearchClientHit(LenientModel):
    type: Literal["client"] = "client"
    customer_code: str
    name: str
    phone: str | None
    city: str | None
    province: str | None


class SearchMemberHit(LenientModel):
    type: Literal["member"] = "member"
    id: int
    name: str
    member_type: str | None
    phone: str | None
    email: str | None
    account_names: list[str]


class SearchPolicyHit(LenientModel):
    type: Literal["policy"] = "policy"
    id: int
    policy_number: str
    customer_code: str
    client_name: str | None
    line_of_business: str | None
    insurance_company: str | None
    is_active: bool


class GlobalSearchResponse(LenientModel):
    clients: list[SearchClientHit]
    members: list[SearchMemberHit]
    policies: list[SearchPolicyHit]


# ---------------------------------------------------------------------------
# Dashboard Card Stats (/api/dashboard/card-stats)
# ---------------------------------------------------------------------------


class DashboardCardStatsResponse(LenientModel):
    totalClients: int
    activeClients: int
    totalPolicies: int
    activePolicies: int
    openActivities: int
    overdueFollowups: int


# ---------------------------------------------------------------------------
# Additional Interests (/api/additional-interests/*)
# ---------------------------------------------------------------------------


class AdditionalInterestResponse(LenientModel):
    id: int
    name: str
    address1: str | None
    address2: str | None
    city: str | None
    province: str | None
    postal_code: str | None
    created_at: str | None


class AdditionalInterestPagination(LenientModel):
    page: int
    per_page: int
    total: int
    pages: int


class AdditionalInterestsListResponse(LenientModel):
    data: list[AdditionalInterestResponse]
    pagination: AdditionalInterestPagination


class AdditionalInterestCreateRequest(StrictModel):
    name: str = Field(min_length=1, max_length=256)
    address1: str | None = Field(default=None, max_length=512)
    address2: str | None = Field(default=None, max_length=512)
    city: str | None = Field(default=None, max_length=128)
    province: str | None = Field(default=None, max_length=2)
    postal_code: str | None = Field(default=None, max_length=32)

    @field_validator("province")
    @classmethod
    def _upper_province(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip().upper()
        return stripped or None


class AdditionalInterestUpdateRequest(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=256)
    address1: str | None = Field(default=None, max_length=512)
    address2: str | None = Field(default=None, max_length=512)
    city: str | None = Field(default=None, max_length=128)
    province: str | None = Field(default=None, max_length=2)
    postal_code: str | None = Field(default=None, max_length=32)

    @field_validator("province")
    @classmethod
    def _upper_province(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip().upper()
        return stripped or None


# ---------------------------------------------------------------------------
# Referrals (/api/referrals/*)
# ---------------------------------------------------------------------------


class ReferralResponse(LenientModel):
    id: int
    referrer_customer_code: str | None
    referrer_name: str | None
    prospect_name: str
    prospect_phone: str | None
    prospect_email: str | None
    status: str
    notes: str | None
    created_at: str | None
    updated_at: str | None
    converted_customer_code: str | None


class ReferralsListResponse(LenientModel):
    data: list[ReferralResponse]
    total: int
    page: int
    per_page: int


class ReferralCreateRequest(StrictModel):
    prospect_name: str = Field(min_length=1, max_length=256)
    referrer_customer_code: str | None = Field(default=None, max_length=10)
    prospect_phone: str | None = Field(default=None, max_length=32)
    prospect_email: str | None = Field(default=None, max_length=256)
    status: ReferralStatusLiteral = "new"
    notes: str | None = Field(default=None, max_length=4000)
    converted_customer_code: str | None = Field(default=None, max_length=10)


class ReferralUpdateRequest(StrictModel):
    prospect_name: str | None = Field(default=None, min_length=1, max_length=256)
    referrer_customer_code: str | None = Field(default=None, max_length=10)
    prospect_phone: str | None = Field(default=None, max_length=32)
    prospect_email: str | None = Field(default=None, max_length=256)
    status: ReferralStatusLiteral | None = None
    notes: str | None = Field(default=None, max_length=4000)
    converted_customer_code: str | None = Field(default=None, max_length=10)


class ReferralDeleteResponse(LenientModel):
    message: str
