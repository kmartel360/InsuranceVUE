"""Pydantic v2 schemas for the Gemini Broker AI Assistant endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class BrokerAssistantManualInfo(BaseModel):
    manual_id: int | None = None
    carrier: str
    line_category: str = "personal_auto"
    line_category_label: str = "Personal Auto"
    title: str = ""
    edition: str | None = None
    filename: str
    page_count: int


class BrokerAssistantStatusData(BaseModel):
    configured: bool
    key_source: Literal["user", "server", "none"]
    model: str
    manuals: list[BrokerAssistantManualInfo]


class BrokerAssistantStatusEnvelope(BaseModel):
    success: bool = True
    data: BrokerAssistantStatusData


class BrokerAssistantMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=6000)


class BrokerAssistantPageContextInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    route_name: str | None = Field(default=None, max_length=120)
    route_path: str | None = Field(default=None, max_length=300)
    customer_code: str | None = Field(default=None, max_length=16)
    quote_id: int | None = Field(default=None, ge=1)


class BrokerAssistantChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    messages: list[BrokerAssistantMessage] = Field(..., min_length=1, max_length=24)
    mode: Literal["auto", "underwriting", "page_context", "general"] = "auto"
    carriers: list[str] = Field(default_factory=list, max_length=20)
    line_categories: list[str] = Field(default_factory=list, max_length=10)
    include_page_context: bool = True
    include_correspondence: bool = True
    page_context: BrokerAssistantPageContextInput | None = None


class BrokerAssistantCitation(BaseModel):
    manual_id: int | None = None
    carrier: str
    line_category: str = "personal_auto"
    line_category_label: str = "Personal Auto"
    title: str = ""
    filename: str
    page: int
    excerpt: str
    score: float


class BrokerAssistantCorrespondenceCitation(BaseModel):
    kind: Literal["inbound_email", "outbound_email", "activity"]
    id: int
    activity_id: int | None = None
    date: str | None = None
    title: str
    excerpt: str
    score: float = 0.0


class BrokerAssistantPageContextSummary(BaseModel):
    customer_code: str
    customer_type: str | None = None
    quote_id: int | None = None
    active_policy_label: str | None = None
    active_insurer: str | None = None
    pii_redacted: bool = True


class BrokerAssistantUsage(BaseModel):
    prompt_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None


class BrokerAssistantChatData(BaseModel):
    reply: str
    model: str
    key_source: Literal["user", "server", "none"]
    citations: list[BrokerAssistantCitation]
    correspondence_citations: list[BrokerAssistantCorrespondenceCitation] = Field(
        default_factory=list
    )
    correspondence_searched: bool = False
    page_context_used: BrokerAssistantPageContextSummary | None = None
    manuals_searched: bool
    usage: BrokerAssistantUsage


class BrokerAssistantChatEnvelope(BaseModel):
    success: bool = True
    data: BrokerAssistantChatData
