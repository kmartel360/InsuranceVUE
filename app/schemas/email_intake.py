"""Pydantic v2 schemas for Inbound Email Intake (.eml/.msg drop-anywhere & contact enrichment)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class EmailParsedAttachmentInfo(BaseModel):
    index: int
    filename: str
    content_type: str
    size: int
    is_inline_signature_image: bool
    allowed_for_documents: bool


class EmailAccountPolicyOption(BaseModel):
    id: int
    policy_number: str | None = None
    status: str
    label: str


class EmailAccountMemberOption(BaseModel):
    id: int
    name: str
    member_type: str
    is_primary: bool
    emails: list[str] = Field(default_factory=list)


class EmailAccountEnrichmentContext(BaseModel):
    customer_code: str
    account_name: str
    existing_emails: list[str] = Field(default_factory=list)
    policies: list[EmailAccountPolicyOption] = Field(default_factory=list)
    members: list[EmailAccountMemberOption] = Field(default_factory=list)
    missing_emails: list[str] = Field(default_factory=list)
    missing_phones: list[str] = Field(default_factory=list)
    duplicate_log_id: int | None = None
    duplicate_logged_at: str | None = None


class EmailAccountMatchCandidate(EmailAccountEnrichmentContext):
    confidence: Literal["high", "medium", "context"]
    score: int
    match_reasons: list[str] = Field(default_factory=list)
    matched_policy_id: int | None = None
    matched_policy_number: str | None = None


class ParsedEmailPayload(BaseModel):
    from_name: str = ""
    from_email: str = ""
    to_emails: list[str] = Field(default_factory=list)
    cc_emails: list[str] = Field(default_factory=list)
    subject: str
    sent_at: str | None = None
    body_text: str = ""
    message_id: str | None = None
    content_hash: str
    signature_phones: list[str] = Field(default_factory=list)
    attachments: list[EmailParsedAttachmentInfo] = Field(default_factory=list)


class EmailParseResponse(BaseModel):
    success: bool = True
    parsed: ParsedEmailPayload
    matches: list[EmailAccountMatchCandidate] = Field(default_factory=list)


class EmailAccountEnrichmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_code: str = Field(..., min_length=6, max_length=6)
    candidate_emails: list[str] = Field(default_factory=list, max_length=25)
    candidate_phones: list[str] = Field(default_factory=list, max_length=10)
    message_id: str | None = Field(default=None, max_length=512)
    content_hash: str | None = Field(default=None, max_length=64)


class EmailAccountEnrichmentResponse(BaseModel):
    success: bool = True
    data: EmailAccountEnrichmentContext


class EmailSelectedAttachmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    index: int = Field(..., ge=0)
    document_category_id: int = Field(..., ge=1)


class EmailContactUpdateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    member_id: int | None = Field(default=None, ge=1)
    add_email: str | None = Field(default=None, max_length=256)
    email_type: Literal["primary", "personal", "work", "other"] = "personal"
    add_phone: str | None = Field(default=None, max_length=32)
    phone_type: Literal["primary", "mobile", "work", "home", "other"] = "mobile"


class EmailIngestMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_code: str = Field(..., min_length=6, max_length=6)
    policy_id: int | None = Field(default=None, ge=1)
    activity_title: str | None = Field(default=None, max_length=256)
    activity_status: Literal["closed", "open"] = "closed"
    activity_priority: Literal["low", "medium", "high", "urgent"] = "medium"
    follow_up_date: str | None = Field(default=None, max_length=32)
    broker_notes: str | None = Field(default=None, max_length=4000)
    selected_attachments: list[EmailSelectedAttachmentInput] = Field(default_factory=list)
    contact_update: EmailContactUpdateInput | None = None
    # Manual quick-paste fields (used when no .eml/.msg file is uploaded)
    manual_from_email: str | None = Field(default=None, max_length=256)
    manual_from_name: str | None = Field(default=None, max_length=256)
    manual_to_email: str | None = Field(default=None, max_length=256)
    manual_subject: str | None = Field(default=None, max_length=500)
    manual_body_text: str | None = Field(default=None, max_length=100_000)
    manual_sent_at: str | None = Field(default=None, max_length=64)


class EmailContactEnrichmentResult(BaseModel):
    updated: bool = False
    target: str | None = None
    added_email: str | None = None
    added_phone: str | None = None


class EmailIngestResponse(BaseModel):
    success: bool = True
    email_log: dict[str, Any]
    activity_id: int
    saved_documents: list[dict[str, Any]] = Field(default_factory=list)
    contact_enrichment: EmailContactEnrichmentResult


class EmailByActivityResponse(BaseModel):
    success: bool = True
    email_log: dict[str, Any] | None = None
