"""Pydantic v2 API contracts for Google Calendar (/api/google-calendar/*)."""

from __future__ import annotations

from typing import Literal

from app.validation import LenientModel


class GoogleCalendarAuthUrlResponse(LenientModel):
    success: bool = True
    auth_url: str


class GoogleCalendarStatusData(LenientModel):
    connected: bool
    email: str | None


class GoogleCalendarStatusResponse(LenientModel):
    success: bool = True
    data: GoogleCalendarStatusData


class GoogleCalendarEventExtendedProps(LenientModel):
    source: Literal["google"] = "google"
    gcal_id: str
    description: str
    location: str
    html_link: str


class GoogleCalendarEventItem(LenientModel):
    id: str
    title: str
    start: str
    end: str | None = None
    allDay: bool
    color: str
    contrastColor: str
    extendedProps: GoogleCalendarEventExtendedProps


class GoogleCalendarEventListResponse(LenientModel):
    success: bool = True
    data: list[GoogleCalendarEventItem]


class GoogleCalendarEventCreateRequest(LenientModel):
    title: str | None = None
    start: str | None = None
    end: str | None = None
    allDay: bool = False
    description: str | None = None
    location: str | None = None
    timeZone: str | None = None


class GoogleCalendarEventUpdateRequest(LenientModel):
    title: str | None = None
    start: str | None = None
    end: str | None = None
    allDay: bool = False
    description: str | None = None
    location: str | None = None
    timeZone: str | None = None


class GoogleCalendarEventMutationData(LenientModel):
    gcal_id: str
    html_link: str


class GoogleCalendarEventMutationResponse(LenientModel):
    success: bool = True
    data: GoogleCalendarEventMutationData


class GoogleCalendarSuccessResponse(LenientModel):
    success: bool = True
    message: str | None = None
