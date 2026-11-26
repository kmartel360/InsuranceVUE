"""Pydantic v2 API contracts for Policy Rewrite Work Queue & Template Lines."""

from __future__ import annotations

from typing import Any, Literal

from app.validation import LenientModel

WorkQueueKindLiteral = Literal["pending_financial", "activity", "renewal", "x_date"]
WorkQueueUrgencyLiteral = Literal["overdue", "due_soon", "open"]


class WorkQueueRulesResponse(LenientModel):
    renewal_window_days: int
    pending_financial_overdue_days: int
    x_date_window_days: int


class WorkQueueCountsResponse(LenientModel):
    total: int
    overdue: int
    due_soon: int
    open: int
    by_kind: dict[WorkQueueKindLiteral, int]


class WorkQueueItemResponse(LenientModel):
    id: str
    kind: WorkQueueKindLiteral
    urgency: WorkQueueUrgencyLiteral
    due_date: str | None
    days_delta: int | None
    title: str
    subtitle: str
    customer_code: str | None
    client_name: str | None
    policy_number: str | None
    quote_id: int | None
    coverage_type: str | None
    contract_type: str | None
    meta: dict[str, Any]


class WorkQueueDataResponse(LenientModel):
    as_of: str
    rules: WorkQueueRulesResponse
    counts: WorkQueueCountsResponse
    items: list[WorkQueueItemResponse]


class WorkQueueEnvelopeResponse(LenientModel):
    success: bool = True
    data: WorkQueueDataResponse


# ---------------------------------------------------------------------------
# Policy Rewrite Template Lines (/api/policy-rewrite/template-versions/* & /lines/*/template)
# ---------------------------------------------------------------------------


class RewriteTemplateVersionData(LenientModel):
    id: int
    structure: dict[str, Any]


class RewriteTemplateVersionEnvelope(LenientModel):
    success: bool = True
    data: RewriteTemplateVersionData


class RewriteLineTemplateData(LenientModel):
    structure: dict[str, Any]
    specialty_catalogue: list[dict[str, Any]]


class RewriteLineTemplateEnvelope(LenientModel):
    success: bool = True
    data: RewriteLineTemplateData
