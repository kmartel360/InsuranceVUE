"""Pydantic v2 API contracts for Client Activities (/api/activities/*)."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import Field, field_validator

from app.validation import LenientModel, StrictModel

ActivityTypeLiteral = Literal[
    "manual",
    "policy_change",
    "policy_renewal",
    "policy_cancellation",
    "document_generated",
    "document_uploaded",
    "email_sent",
    "certificate_issued",
    "follow_up",
    "call",
    "meeting",
    "note",
]
ActivitySourceLiteral = Literal["manual", "system"]
ActivityStatusLiteral = Literal["open", "closed"]
ActivityPriorityLiteral = Literal["low", "medium", "high", "urgent"]


def _empty_str_to_none(value: Any) -> Any:
    if isinstance(value, str) and value.strip() == "":
        return None
    return value


class ActivityResponse(LenientModel):
    id: int
    activity_type: ActivityTypeLiteral
    source: ActivitySourceLiteral
    title: str
    description: str | None
    notes: str | None
    status: ActivityStatusLiteral
    priority: ActivityPriorityLiteral
    client_customer_code: str | None
    google_event_id: str | None
    related_policy_id: int | None
    related_document_id: int | None
    created_by_user_id: int | None
    assigned_to_user_id: int | None
    closed_by_user_id: int | None
    closed_at: str | None
    follow_up_date: str | None
    reminder_sent: bool
    created_at: str
    updated_at: str | None
    client_name: str | None
    related_policy_number: str | None
    related_document_name: str | None
    related_document_category: str | None
    created_by_username: str | None
    closed_by_username: str | None


class ActivityPaginationMeta(LenientModel):
    total: int
    page: int
    limit: int
    pages: int


class ActivitiesPaginatedResponse(LenientModel):
    data: list[ActivityResponse]
    total: int
    page: int
    per_page: int
    pages: int
    pagination: ActivityPaginationMeta


class ActivityCreateRequest(StrictModel):
    activity_type: ActivityTypeLiteral
    title: str = Field(min_length=1, max_length=256)
    source: ActivitySourceLiteral = "manual"
    description: str | None = Field(default=None, max_length=5000)
    notes: str | None = Field(default=None, max_length=5000)
    status: ActivityStatusLiteral = "open"
    priority: ActivityPriorityLiteral = "medium"
    client_customer_code: str | None = Field(default=None, max_length=10)
    related_policy_id: int | None = Field(default=None, ge=1)
    related_document_id: int | None = Field(default=None, ge=1)
    assigned_to_user_id: int | None = Field(default=None, ge=1)
    follow_up_date: date | None = None
    reminder_sent: bool = False
    sync_to_google: bool | None = None

    @field_validator("client_customer_code", "follow_up_date", mode="before")
    @classmethod
    def _clean_empty(cls, value: Any) -> Any:
        return _empty_str_to_none(value)


class ActivityUpdateRequest(StrictModel):
    activity_type: ActivityTypeLiteral | None = None
    title: str | None = Field(default=None, min_length=1, max_length=256)
    source: ActivitySourceLiteral | None = None
    description: str | None = Field(default=None, max_length=5000)
    notes: str | None = Field(default=None, max_length=5000)
    status: ActivityStatusLiteral | None = None
    priority: ActivityPriorityLiteral | None = None
    client_customer_code: str | None = Field(default=None, max_length=10)
    related_policy_id: int | None = Field(default=None, ge=1)
    related_document_id: int | None = Field(default=None, ge=1)
    assigned_to_user_id: int | None = Field(default=None, ge=1)
    follow_up_date: date | None = None
    reminder_sent: bool | None = None
    sync_to_google: bool | None = None

    @field_validator("client_customer_code", "follow_up_date", mode="before")
    @classmethod
    def _clean_empty(cls, value: Any) -> Any:
        return _empty_str_to_none(value)


class ActivityBulkIdsRequest(StrictModel):
    activity_ids: list[int] = Field(min_length=1)


class ActivityBulkCloseResponse(LenientModel):
    message: str
    closed_count: int


class ActivityBulkOpenResponse(LenientModel):
    message: str
    opened_count: int


class ActivityTypeStat(LenientModel):
    activity_type: str
    count: int


class ActivityPriorityStat(LenientModel):
    priority: str
    count: int


class ActivityStatisticsResponse(LenientModel):
    total_activities: int
    open_activities: int
    closed_activities: int
    overdue_followups: int
    upcoming_followups: int
    by_type: list[ActivityTypeStat]
    by_priority: list[ActivityPriorityStat]
