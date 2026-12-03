"""Pydantic v2 API contracts for Account Members, Merge/Audit & Relationship Types.

Serves ``/api/members/*``, ``/api/accounts/{customer_code}/members/*``, and
``/api/member-relationship-types/*``.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Annotated, Any, Literal

from pydantic import Field, StrictInt, field_validator

from app.validation import LenientModel, PositiveStrictInt, StrictModel

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

NonNegativeStrictInt = Annotated[StrictInt, Field(ge=0)]
MemberLinkTypeLiteral = Literal["insured", "contact", "entity"]
RelationshipMemberTypeLiteral = Literal["insured", "contact", "both"]
AuditLinkStatusLiteral = Literal["any", "linked", "unlinked"]
MergeContactFieldLiteral = Literal["phones", "emails", "addresses"]
MergeDiffFieldLiteral = Literal["company_name", "first_name", "last_name", "dob", "notes"]


# ---------------------------------------------------------------------------
# Member Relationship Types (/api/member-relationship-types/*)
# ---------------------------------------------------------------------------


class MemberRelationshipTypeResponse(LenientModel):
    id: int
    code: str
    label: str
    member_type: RelationshipMemberTypeLiteral
    is_active: bool
    sort_order: int


class MemberRelationshipTypesListResponse(LenientModel):
    success: bool = True
    data: list[MemberRelationshipTypeResponse]


class MemberRelationshipTypeDetailResponse(LenientModel):
    success: bool = True
    data: MemberRelationshipTypeResponse


class MemberRelationshipTypeCreateRequest(StrictModel):
    code: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=128)
    member_type: RelationshipMemberTypeLiteral
    is_active: bool = True
    sort_order: int = 0


class MemberRelationshipTypeUpdateRequest(StrictModel):
    code: str | None = Field(default=None, min_length=1, max_length=64)
    label: str | None = Field(default=None, min_length=1, max_length=128)
    member_type: RelationshipMemberTypeLiteral | None = None
    is_active: bool | None = None
    sort_order: int | None = None


# ---------------------------------------------------------------------------
# Member Search, Detail & Audit
# ---------------------------------------------------------------------------


class MemberSearchResultAccountResponse(LenientModel):
    customer_code: str
    name: str
    customer_type: str | None
    active: bool
    member_type: MemberLinkTypeLiteral
    relationship: str | None
    is_primary: bool


class MemberDetailAccountResponse(MemberSearchResultAccountResponse):
    link_id: int
    end_date: str | None


class MemberPolicyRoleResponse(LenientModel):
    policy_id: int | None
    policy_kind: Literal["policy_rewrite", "policy_term", "auto_policy"]
    auto_policy_id: int | None
    removed_date: str | None
    policy_number: str | None
    customer_code: str | None
    client_name: str | None
    line_of_business: str | None
    role_type: Literal["insured", "driver"]
    role: str
    is_active: bool


class MemberProfileResponse(LenientModel):
    id: int
    version: int
    member_type: MemberLinkTypeLiteral
    relationship: str | None = None
    company_name: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    dob: str | None = None
    phones: list[dict[str, Any]] | None = None
    emails: list[dict[str, Any]] | None = None
    addresses: list[dict[str, Any]] | None = None
    is_primary: bool = False
    notes: str | None = None
    google_contact_id: int | None = None
    created_at: str | None = None
    updated_at: str | None = None


class MemberSearchResultResponse(MemberProfileResponse):
    accounts: list[MemberSearchResultAccountResponse]


class MemberSearchEnvelopeResponse(LenientModel):
    success: bool = True
    data: list[MemberSearchResultResponse]


class MemberDetailResponse(MemberProfileResponse):
    accounts: list[MemberDetailAccountResponse]
    policy_roles: list[MemberPolicyRoleResponse]


class MemberDetailEnvelopeResponse(LenientModel):
    success: bool = True
    data: MemberDetailResponse


class AuditMemberRowResponse(LenientModel):
    id: int
    name: str
    is_entity: bool
    phones: list[dict[str, Any]]
    emails: list[dict[str, Any]]
    addresses: list[dict[str, Any]]
    created_at: str | None
    account_count: int
    has_google_contact: bool
    has_phone: bool
    has_email: bool
    has_address: bool
    has_dob: bool
    is_driver_only: bool


class AuditMembersPageData(LenientModel):
    members: list[AuditMemberRowResponse]
    total: int
    page: int
    per_page: int


class AuditMembersResponse(LenientModel):
    success: bool = True
    data: AuditMembersPageData


# ---------------------------------------------------------------------------
# Member Merge Preview & Execution
# ---------------------------------------------------------------------------


class MergeFieldDiffResponse(LenientModel):
    field: MergeDiffFieldLiteral
    survivor_value: str | None
    duplicate_value: str | None


class MergeRoleCollisionResponse(LenientModel):
    policy_id: int
    policy_number: str | None
    duplicate_role: str
    survivor_role: str


class MergeAccountSummaryResponse(LenientModel):
    customer_code: str
    name: str
    member_type: str


class MergeContactPlanResponse(LenientModel):
    field: MergeContactFieldLiteral
    entries: list[dict[str, Any]]
    primary_indices: list[int]
    requires_primary_choice: bool


class MergePreviewData(LenientModel):
    survivor: dict[str, Any]
    duplicate: dict[str, Any]
    field_diffs: list[MergeFieldDiffResponse]
    duplicate_accounts: list[MergeAccountSummaryResponse]
    overlapping_account_codes: list[str]
    duplicate_policy_insured_count: int
    duplicate_policy_driver_count: int
    role_collisions: list[MergeRoleCollisionResponse]
    duplicate_has_google_contact: bool
    survivor_has_google_contact: bool
    contact_merge: list[MergeContactPlanResponse]
    preview_token: str


class MergePreviewResponse(LenientModel):
    success: bool = True
    data: MergePreviewData


class MemberMergeOverrides(StrictModel):
    company_name: str | None = Field(default=None, max_length=128)
    first_name: str | None = Field(default=None, max_length=64)
    last_name: str | None = Field(default=None, max_length=64)
    dob: date | None = None
    notes: str | None = None


class MemberMergeRequest(StrictModel):
    duplicate_id: PositiveStrictInt
    survivor_version: PositiveStrictInt
    duplicate_version: PositiveStrictInt
    overrides: MemberMergeOverrides = Field(default_factory=MemberMergeOverrides)
    primary_choices: dict[MergeContactFieldLiteral, NonNegativeStrictInt] = Field(
        default_factory=dict
    )
    preview_token: str | None = None

    @field_validator("preview_token")
    @classmethod
    def _validate_preview_token(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not _SHA256_RE.fullmatch(value):
            raise ValueError("preview_token must be a 64-character lowercase hex SHA-256 digest.")
        return value


# ---------------------------------------------------------------------------
# Generic Member Envelopes
# ---------------------------------------------------------------------------


class MemberEnvelopeResponse(LenientModel):
    success: bool = True
    data: dict[str, Any]


class MembersListEnvelopeResponse(LenientModel):
    success: bool = True
    data: list[dict[str, Any]]
