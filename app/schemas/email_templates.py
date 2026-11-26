"""Pydantic v2 API contracts for Email Templates & Client Email Delivery (Track C, Slice C1)."""

from __future__ import annotations

from typing import Annotated

from pydantic import BeforeValidator, Field

from app.validation import LenientModel, PositiveStrictInt, StrictModel


def _strip_str(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


class EmailTemplateCreateRequest(StrictModel):
    key: Annotated[str, BeforeValidator(_strip_str), Field(min_length=1, max_length=100)]
    name: Annotated[str, BeforeValidator(_strip_str), Field(min_length=1, max_length=200)]
    subject: str = ""
    body: str = ""


class EmailTemplateUpdateRequest(LenientModel):
    """Partial update for an existing email template (``key`` / ``is_system`` are ignored)."""

    name: Annotated[str, BeforeValidator(_strip_str), Field(min_length=1, max_length=200)] | None = None
    subject: str | None = None
    body: str | None = None


class EmailTemplatePreviewRequest(LenientModel):
    customer_code: str | None = None
    policy_id: PositiveStrictInt | None = None
    use_sample_data: bool = True


class EmailSendRequest(StrictModel):
    to_email: Annotated[str, BeforeValidator(_strip_str), Field(min_length=1, max_length=254)]
    subject: Annotated[str, BeforeValidator(_strip_str), Field(min_length=1, max_length=500)]
    body: Annotated[str, BeforeValidator(_strip_str), Field(min_length=1)]
    customer_code: str | None = Field(default=None, max_length=32)


class EmailTemplateResponse(LenientModel):
    id: int
    key: str
    name: str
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
    using_sample_data: bool


class EmailMessageResponse(LenientModel):
    message: str
