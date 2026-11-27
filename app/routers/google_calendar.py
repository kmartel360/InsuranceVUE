"""FastAPI router for Google Calendar integration (Track C, Slice C2).

Replaces ``app/api/google_calendar.py`` with native FastAPI routes, Pydantic v2
validation, ``get_config`` lookup, structured logging, explicit
``GoogleReauthRequired`` / ``RefreshError`` handling, and ``AuditLog`` on
disconnect.
"""

from __future__ import annotations

from typing import Any

import requests
import structlog
from fastapi import Body, Depends, Query, status
from fastapi.responses import JSONResponse
from google.auth.exceptions import RefreshError
from sqlalchemy.orm import Session

import models
from app.config import get_config
from app.extensions import db
from app.fastapi_deps import get_current_user, get_db
from app.routers.base import create_router
from app.schemas.google_calendar import (
    GoogleCalendarAuthUrlResponse,
    GoogleCalendarEventCreateRequest,
    GoogleCalendarEventListResponse,
    GoogleCalendarEventMutationResponse,
    GoogleCalendarEventUpdateRequest,
    GoogleCalendarStatusResponse,
    GoogleCalendarSuccessResponse,
)
from app.services.google import calendar_service, oauth_service
from app.services.google.oauth_service import GoogleReauthRequired
from app.utils.core.audit import create_audit_log

logger = structlog.get_logger(__name__)

router = create_router(prefix="/api/google-calendar", tags=["google-calendar"])


def _reauth_response(exc: GoogleReauthRequired) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_403_FORBIDDEN,
        content={"success": False, "error": "REAUTH_REQUIRED", "message": str(exc)},
    )


def _rfc3339(value: str) -> str:
    """Ensure RFC 3339 format; append ``Z`` only when no timezone offset is present."""
    if not value:
        return value
    if value.endswith("Z") or (len(value) > 19 and value[-6] in ("+", "-")):
        return value
    return value + "Z"


@router.get("/auth-url", response_model=GoogleCalendarAuthUrlResponse)
def get_auth_url(
    user: models.User = Depends(get_current_user),
) -> Any:
    """Return Google OAuth authorization URL for the current user."""
    if not get_config("GOOGLE_CLIENT_ID"):
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"error": "Google Calendar integration not configured"},
        )

    state = oauth_service.make_state_token(user.id, purpose="connect")
    state_payload = oauth_service.verify_state_token(state) or {}
    code_verifier = oauth_service.make_pkce_verifier()
    auth_url = oauth_service.build_auth_url(state, code_verifier=code_verifier)
    resp = JSONResponse(content={"success": True, "auth_url": auth_url})
    oauth_service.set_oauth_state_cookie(
        resp,
        str(state_payload.get("nonce") or ""),
        code_verifier=code_verifier,
    )
    return resp


@router.get("/status", response_model=GoogleCalendarStatusResponse)
def get_status(
    user: models.User = Depends(get_current_user),
) -> Any:
    """Return whether the current user has connected Google Calendar."""
    return {
        "success": True,
        "data": {
            "connected": bool(user.google_calendar_refresh_token),
            "email": user.google_calendar_email,
        },
    }


@router.get("/events", response_model=GoogleCalendarEventListResponse)
def list_events(
    start: str | None = Query(default=None),
    end: str | None = Query(default=None),
    user: models.User = Depends(get_current_user),
    _session: Session = Depends(get_db),
) -> Any:
    """Fetch calendar events from Google Calendar for the current user."""
    if not user.google_calendar_refresh_token:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"success": False, "error": "Google Calendar not connected"},
        )

    try:
        creds = oauth_service.get_credentials(user)
    except GoogleReauthRequired as exc:
        return _reauth_response(exc)
    if not creds:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={
                "success": False,
                "error": "Google Calendar token expired or revoked. Please reconnect.",
            },
        )

    if not start or not end:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "start and end query params are required"},
        )

    try:
        from googleapiclient.discovery import build

        service = build("calendar", "v3", credentials=creds)
        result = (
            service.events()
            .list(
                calendarId="primary",
                timeMin=_rfc3339(start),
                timeMax=_rfc3339(end),
                singleEvents=True,
                orderBy="startTime",
                maxResults=500,
            )
            .execute()
        )

        fc_events: list[dict[str, Any]] = []
        for ev in result.get("items", []):
            start_data = ev.get("start", {})
            end_data = ev.get("end", {})
            all_day = "date" in start_data and "dateTime" not in start_data
            ev_id = str(ev["id"])

            fc_events.append(
                {
                    "id": f"gcal-{ev_id}",
                    "title": ev.get("summary", "(no title)"),
                    "start": str(start_data.get("dateTime") or start_data.get("date") or ""),
                    "end": end_data.get("dateTime") or end_data.get("date"),
                    "allDay": all_day,
                    "color": "#16a34a",
                    "contrastColor": "#ffffff",
                    "extendedProps": {
                        "source": "google",
                        "gcal_id": ev_id,
                        "description": ev.get("description", ""),
                        "location": ev.get("location", ""),
                        "html_link": ev.get("htmlLink", ""),
                    },
                }
            )

        return {"success": True, "data": fc_events}
    except RefreshError as exc:
        try:
            oauth_service.handle_refresh_error(user, exc)
        except GoogleReauthRequired as reauth_exc:
            return _reauth_response(reauth_exc)
        logger.exception("google_calendar.list_events.refresh_error", user_id=user.id)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"success": False, "error": "Failed to fetch Google Calendar events"},
        )
    except Exception:
        logger.exception("google_calendar.list_events.failed", user_id=user.id)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"success": False, "error": "Failed to fetch Google Calendar events"},
        )


@router.post(
    "/events",
    response_model=GoogleCalendarEventMutationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_event(
    payload: GoogleCalendarEventCreateRequest = Body(default_factory=GoogleCalendarEventCreateRequest),
    user: models.User = Depends(get_current_user),
    _session: Session = Depends(get_db),
) -> Any:
    """Create an event in the user's primary Google Calendar."""
    if not user.google_calendar_refresh_token:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"success": False, "error": "Google Calendar not connected"},
        )

    if not payload.start:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "start is required"},
        )

    title = (payload.title or "").strip() or "New Event"

    try:
        created = calendar_service.create_google_event(
            user,
            title=title,
            start_str=payload.start,
            end_str=payload.end,
            all_day=payload.allDay,
            description=payload.description or "",
            location=payload.location or "",
            time_zone=payload.timeZone,
        )
        return {"success": True, "data": created}
    except GoogleReauthRequired as exc:
        return _reauth_response(exc)
    except ValueError as exc:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"success": False, "error": str(exc)},
        )
    except Exception:
        logger.exception("google_calendar.create_event.failed", user_id=user.id)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"success": False, "error": "Failed to create Google Calendar event"},
        )


@router.patch("/events/{event_id}", response_model=GoogleCalendarEventMutationResponse)
def update_event(
    event_id: str,
    payload: GoogleCalendarEventUpdateRequest = Body(default_factory=GoogleCalendarEventUpdateRequest),
    user: models.User = Depends(get_current_user),
    _session: Session = Depends(get_db),
) -> Any:
    """Update an existing event in the user's primary Google Calendar."""
    if not user.google_calendar_refresh_token:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"success": False, "error": "Google Calendar not connected"},
        )

    try:
        updated = calendar_service.update_google_event(
            user,
            event_id,
            title=payload.title,
            start_str=payload.start,
            end_str=payload.end,
            all_day=payload.allDay,
            description=payload.description,
            location=payload.location,
            time_zone=payload.timeZone,
        )
        return {"success": True, "data": updated}
    except GoogleReauthRequired as exc:
        return _reauth_response(exc)
    except ValueError as exc:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"success": False, "error": str(exc)},
        )
    except Exception:
        logger.exception("google_calendar.update_event.failed", user_id=user.id, event_id=event_id)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"success": False, "error": "Failed to update Google Calendar event"},
        )


@router.delete("/events/{event_id}", response_model=GoogleCalendarSuccessResponse)
def delete_event(
    event_id: str,
    user: models.User = Depends(get_current_user),
    _session: Session = Depends(get_db),
) -> Any:
    """Delete an event from the user's primary Google Calendar."""
    if not user.google_calendar_refresh_token:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"success": False, "error": "Google Calendar not connected"},
        )

    try:
        calendar_service.delete_google_event(user, event_id)
        return {"success": True}
    except GoogleReauthRequired as exc:
        return _reauth_response(exc)
    except ValueError as exc:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"success": False, "error": str(exc)},
        )
    except Exception:
        logger.exception("google_calendar.delete_event.failed", user_id=user.id, event_id=event_id)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"success": False, "error": "Failed to delete Google Calendar event"},
        )


@router.delete("/disconnect", response_model=GoogleCalendarSuccessResponse)
def disconnect(
    user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    """Revoke Google Calendar access and clear stored tokens."""
    if not user.google_calendar_refresh_token:
        return {"success": True, "message": "Not connected"}

    previous_email = user.google_calendar_email

    # Attempt to revoke the token with Google (best-effort)
    try:
        requests.post(
            "https://oauth2.googleapis.com/revoke",
            params={"token": user.google_calendar_refresh_token},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=5,
        )
    except Exception:
        logger.warning("google_calendar.disconnect.revoke_failed", user_id=user.id)

    oauth_service.clear_tokens(user)
    create_audit_log(
        db,
        operation="google_disconnect",
        entity_type="User",
        entity_id=user.id,
        changes={"google_calendar_email": {"old": previous_email, "new": None}},
        note="Disconnected Google Calendar/Contacts OAuth",
    )
    session.commit()
    logger.info("google_calendar.disconnected", user_id=user.id)

    return {"success": True, "message": "Google Calendar disconnected"}
