"""Pydantic v2 API contracts for Google Contacts (/api/google-contacts/*)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from app.validation import LenientModel


class GoogleContactEmail(LenientModel):
    value: str
    type: str


class GoogleContactPhone(LenientModel):
    value: str
    type: str


class GoogleContactResponse(LenientModel):
    id: int
    google_resource_name: str
    display_name: str | None
    given_name: str | None
    family_name: str | None
    organization: str | None
    photo_url: str | None
    emails: list[GoogleContactEmail]
    phone_numbers: list[GoogleContactPhone]
    google_address1: str | None
    google_city: str | None
    google_province: str | None
    google_postal_code: str | None
    google_dob: str | None
    synced_at: str | None
    match_status: Literal["pending", "approved", "rejected"]
    match_score: float | None
    matched_client_id: str | None
    matched_client_name: str | None
    matched_member_id: int | None
    best_candidate_id: str | None
    best_candidate_name: str | None
    matched_insurance_company_id: int | None
    matched_insurance_company_name: str | None


class ClientLinkedGoogleContactResponse(GoogleContactResponse):
    linked_member_id: int | None
    linked_member_name: str | None


class GoogleContactEnvelopeResponse(LenientModel):
    success: bool = True
    data: GoogleContactResponse


class GoogleContactOptionalEnvelopeResponse(LenientModel):
    success: bool = True
    data: GoogleContactResponse | None


class ClientLinkedGoogleContactsResponse(LenientModel):
    success: bool = True
    data: list[ClientLinkedGoogleContactResponse]


class GoogleContactsListData(LenientModel):
    contacts: list[GoogleContactResponse]
    total: int
    page: int
    per_page: int


class GoogleContactsListResponse(LenientModel):
    success: bool = True
    data: GoogleContactsListData


class GoogleContactsSyncData(LenientModel):
    created: int
    updated: int
    deleted: int
    unlinked_members: int
    total: int


class GoogleContactsSyncResponse(LenientModel):
    success: bool = True
    data: GoogleContactsSyncData


class ContactMatchCandidate(LenientModel):
    customer_code: str
    name: str
    company_name: str | None
    email: str | None
    phone: str | None
    customer_type: str | None
    score: float
    reasons: list[str]


class ContactMatchesResponse(LenientModel):
    success: bool = True
    data: list[ContactMatchCandidate]


class ApproveContactRequest(LenientModel):
    customer_code: str | None = None
    member_id: int | None = None


class LinkMemberRequest(LenientModel):
    member_id: int | None = None


class LinkCompanyRequest(LenientModel):
    company_id: int | None = None


class SyncUpdateRequest(LenientModel):
    update_app: bool = True
    update_google: bool = False
    app: dict[str, Any] = Field(default_factory=dict)
    google: dict[str, Any] = Field(default_factory=dict)


class SyncUpdateResultData(LenientModel):
    app_updated: bool
    google_updated: bool
    contact: GoogleContactResponse


class SyncUpdateResponse(LenientModel):
    success: bool = True
    data: SyncUpdateResultData


class CreateAndLinkMemberRequest(LenientModel):
    member_id: int | None = None
    given_name: str | None = None
    family_name: str | None = None
    phones: list[GoogleContactPhone] = Field(default_factory=list)
    emails: list[GoogleContactEmail] = Field(default_factory=list)


class CreateAndLinkCompanyRequest(LenientModel):
    company_id: int | None = None
    phones: list[GoogleContactPhone] = Field(default_factory=list)
    emails: list[GoogleContactEmail] = Field(default_factory=list)


class GoogleContactDeleteResponse(LenientModel):
    success: bool = True
