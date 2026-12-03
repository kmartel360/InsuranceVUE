"""Pydantic v2 API contracts for Email Templates, Unified Email Delivery, Signatures, and History."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field

from app.validation import LenientModel, PositiveStrictInt, StrictModel


def _strip_str(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


EmailCategory = Literal[
    "general",
    "renewal",
    "quote_proposal",
    "prospect_xdate",
    "policy_servicing",
    "cross_sell",
]

ExternalDeliveryMethod = Literal[
    "outlook_web",
    "outlook_desktop",
    "outlook_eml",
    "mailto",
    "copied",
]

EmailAiMode = Literal["draft", "polish", "shorten", "friendlier", "template"]
EmailAiTone = Literal["professional", "warm", "concise", "urgent"]


class EmailQuoteProposalAttachment(StrictModel):
    quote_id: PositiveStrictInt
    kind: Literal["auto", "home"] | None = None
    revision_id: PositiveStrictInt | None = None
    saved_quote: bool = True
    version: PositiveStrictInt | None = None


class EmailTemplateCreateRequest(StrictModel):
    key: Annotated[str, BeforeValidator(_strip_str), Field(min_length=1, max_length=100)]
    name: Annotated[str, BeforeValidator(_strip_str), Field(min_length=1, max_length=200)]
    category: EmailCategory = "general"
    subject: str = ""
    body: str = ""


class EmailTemplateUpdateRequest(LenientModel):
    """Partial update for an existing email template (``key`` / ``is_system`` are ignored)."""

    name: Annotated[str, BeforeValidator(_strip_str), Field(min_length=1, max_length=200)] | None = None
    category: EmailCategory | None = None
    subject: str | None = None
    body: str | None = None


class EmailTemplatePreviewRequest(LenientModel):
    customer_code: str | None = None
    policy_id: PositiveStrictInt | None = None
    use_sample_data: bool = True
    extra_context: dict[str, Any] | None = None
    use_branded_html: bool = True


class EmailAdHocRenderRequest(LenientModel):
    subject: str = ""
    body: str = ""
    customer_code: str | None = None
    policy_id: PositiveStrictInt | None = None
    use_sample_data: bool = False
    extra_context: dict[str, Any] | None = None
    use_branded_html: bool = True


class EmailSendRequest(StrictModel):
    to_email: Annotated[str, BeforeValidator(_strip_str), Field(min_length=1, max_length=254)]
    subject: Annotated[str, BeforeValidator(_strip_str), Field(min_length=1, max_length=500)]
    body: Annotated[str, BeforeValidator(_strip_str), Field(min_length=1)]
    customer_code: str | None = Field(default=None, max_length=32)
    policy_id: PositiveStrictInt | None = None
    template_key: str | None = Field(default=None, max_length=100)
    cc_emails: list[str] = Field(default_factory=list)
    bcc_emails: list[str] = Field(default_factory=list)
    document_ids: list[PositiveStrictInt] = Field(default_factory=list)
    quote_proposal: EmailQuoteProposalAttachment | None = None
    use_branded_html: bool = True
    log_activity: bool = True


class EmailExportEmlRequest(StrictModel):
    to_email: Annotated[str, BeforeValidator(_strip_str), Field(max_length=254)] = ""
    subject: Annotated[str, BeforeValidator(_strip_str), Field(min_length=1, max_length=500)]
    body: str = ""
    customer_code: str | None = Field(default=None, max_length=32)
    policy_id: PositiveStrictInt | None = None
    template_key: str | None = Field(default=None, max_length=100)
    cc_emails: list[str] = Field(default_factory=list)
    bcc_emails: list[str] = Field(default_factory=list)
    document_ids: list[PositiveStrictInt] = Field(default_factory=list)
    quote_proposal: EmailQuoteProposalAttachment | None = None
    use_branded_html: bool = True
    log_activity: bool = False


class EmailLogExternalRequest(StrictModel):
    delivery_method: ExternalDeliveryMethod
    to_email: Annotated[str, BeforeValidator(_strip_str), Field(max_length=254)] = ""
    cc_emails: list[str] = Field(default_factory=list)
    bcc_emails: list[str] = Field(default_factory=list)
    subject: Annotated[str, BeforeValidator(_strip_str), Field(min_length=1, max_length=500)]
    body: str = ""
    customer_code: str | None = Field(default=None, max_length=32)
    policy_id: PositiveStrictInt | None = None
    template_key: str | None = Field(default=None, max_length=100)
    attachments: list[dict[str, Any]] = Field(default_factory=list)
    log_activity: bool = True


class EmailSignatureUpdateRequest(StrictModel):
    signature: str | None = Field(default=None, max_length=4000)


class EmailAiAssistRequest(StrictModel):
    mode: EmailAiMode = "polish"
    instruction: str = Field(default="", max_length=2000)
    subject: str = Field(default="", max_length=500)
    body: str = Field(default="", max_length=20000)
    category: EmailCategory = "general"
    tone: EmailAiTone = "professional"
    customer_code: str | None = Field(default=None, max_length=32)
    policy_id: PositiveStrictInt | None = None
    preserve_variables: bool = False


class EmailTemplateResponse(LenientModel):
    id: int
    key: str
    name: str
    category: str = "general"
    subject: str
    body: str
    is_system: bool
    created_at: str | None = None
    updated_at: str | None = None


class EmailTemplateListResponse(LenientModel):
    data: list[EmailTemplateResponse]
    total: int
    page: int
    per_page: int


class TemplateVariableResponse(LenientModel):
    variable: str
    field_name: str
    description: str
    type: str


class AvailableVariablesEnvelope(LenientModel):
    data: dict[str, list[TemplateVariableResponse]]


class EmailTemplatePreviewResponse(LenientModel):
    subject: str
    body: str
    html_body: str = ""
    unresolved_variables: list[str] = Field(default_factory=list)
    using_sample_data: bool


class EmailMessageResponse(LenientModel):
    message: str
    email_log_id: int | None = None
    activity_id: int | None = None


class EmailCategoryOption(LenientModel):
    value: str
    label: str


class EmailDeliveryCapabilitiesResponse(LenientModel):
    smtp_configured: bool
    gemini_connected: bool
    broker_name: str
    broker_email: str
    brokerage_name: str
    has_custom_signature: bool
    categories: list[EmailCategoryOption]


class EmailSignatureResponse(LenientModel):
    signature: str
    is_custom: bool
    default_signature: str
    broker_name: str
    broker_email: str


class EmailLogItemResponse(LenientModel):
    id: int
    user_id: int | None = None
    customer_code: str | None = None
    policy_id: int | None = None
    activity_id: int | None = None
    direction: str = "outbound"
    from_email: str | None = None
    from_name: str | None = None
    sent_at: str | None = None
    raw_filename: str | None = None
    has_raw_file: bool = False
    template_key: str | None = None
    delivery_method: str
    status: str
    to_email: str
    cc_emails: list[str] = Field(default_factory=list)
    bcc_emails: list[str] = Field(default_factory=list)
    subject: str
    body_text: str
    attachments: list[dict[str, Any]] = Field(default_factory=list)
    error_message: str | None = None
    created_at: str | None = None


class EmailLogListResponse(LenientModel):
    data: list[EmailLogItemResponse]
    total: int


class EmailAiAssistResponse(LenientModel):
    subject: str
    body: str
