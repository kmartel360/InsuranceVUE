"""Reusable Google Calendar CRUD helpers shared by the Calendar API and Activity sync."""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from google.auth.exceptions import RefreshError

from app.services.google import oauth_service

logger = logging.getLogger(__name__)

DEFAULT_TIME_ZONE = "America/Toronto"


def _has_tz(dt_str: str) -> bool:
    if not dt_str:
        return False
    return dt_str.endswith("Z") or (len(dt_str) > 19 and dt_str[-6] in ("+", "-"))


def build_google_event_body(
    *,
    title: str | None = None,
    start_str: str | None = None,
    end_str: str | None = None,
    all_day: bool = False,
    description: str | None = None,
    location: str | None = None,
    time_zone: str | None = None,
) -> dict:
    """Build a Google Calendar v3 event payload with proper all-day exclusive end dates."""
    body: dict = {}
    if title is not None:
        body["summary"] = title
    if description is not None:
        body["description"] = description
    if location is not None:
        body["location"] = location

    if start_str:
        tz = time_zone or DEFAULT_TIME_ZONE
        if all_day:
            start_d = date.fromisoformat(start_str[:10])
            if end_str:
                parsed_end = date.fromisoformat(end_str[:10])
                end_d = parsed_end if parsed_end > start_d else start_d + timedelta(days=1)
            else:
                end_d = start_d + timedelta(days=1)
            body["start"] = {"date": start_d.isoformat()}
            body["end"] = {"date": end_d.isoformat()}
        else:
            start_obj: dict = {"dateTime": start_str}
            if not _has_tz(start_str):
                start_obj["timeZone"] = tz
            if end_str:
                end_obj: dict = {"dateTime": end_str}
                if not _has_tz(end_str):
                    end_obj["timeZone"] = tz
            else:
                try:
                    parsed_start = datetime.fromisoformat(start_str.replace("Z", "+00:00"))
                    computed_end = (parsed_start + timedelta(hours=1)).isoformat()
                except ValueError:
                    computed_end = start_str
                end_obj = {"dateTime": computed_end}
                if not _has_tz(computed_end):
                    end_obj["timeZone"] = tz
            body["start"] = start_obj
            body["end"] = end_obj

    return body


def _calendar_service(user):
    creds = oauth_service.get_credentials(user)
    if not creds:
        return None
    from googleapiclient.discovery import build
    return build("calendar", "v3", credentials=creds)


def create_google_event(user, **kwargs) -> dict:
    service = _calendar_service(user)
    if service is None:
        raise ValueError("Google Calendar token expired or revoked. Please reconnect.")
    event_body = build_google_event_body(**kwargs)
    try:
        created = service.events().insert(calendarId="primary", body=event_body).execute()
        return {"gcal_id": created["id"], "html_link": created.get("htmlLink", "")}
    except RefreshError as exc:
        oauth_service.handle_refresh_error(user, exc)


def update_google_event(user, event_id: str, **kwargs) -> dict:
    service = _calendar_service(user)
    if service is None:
        raise ValueError("Google Calendar token expired or revoked. Please reconnect.")
    event_body = build_google_event_body(**kwargs)
    try:
        updated = (
            service.events()
            .patch(calendarId="primary", eventId=event_id, body=event_body)
            .execute()
        )
        return {"gcal_id": updated["id"], "html_link": updated.get("htmlLink", "")}
    except RefreshError as exc:
        oauth_service.handle_refresh_error(user, exc)


def delete_google_event(user, event_id: str) -> None:
    service = _calendar_service(user)
    if service is None:
        raise ValueError("Google Calendar token expired or revoked. Please reconnect.")
    try:
        service.events().delete(calendarId="primary", eventId=event_id).execute()
    except RefreshError as exc:
        oauth_service.handle_refresh_error(user, exc)
    except Exception as exc:
        # 404/410 from Google means the event is already gone.
        status = getattr(getattr(exc, "resp", None), "status", None)
        if status in (404, 410):
            return
        raise


def _activity_summary(activity) -> str:
    prefix = "✓ " if activity.status == "closed" else ""
    if activity.client and activity.client.name:
        return f"{prefix}{activity.client.name} — {activity.title}"
    return f"{prefix}{activity.title}"


def sync_activity_to_google(user, activity, *, sync_enabled: bool | None = None) -> None:
    """Best-effort sync of a ClientActivity with a follow_up_date to the user's Google Calendar.

    Never raises so local task persistence is never blocked by transient Google API errors.
    """
    if not user or not getattr(user, "google_calendar_refresh_token", None):
        return

    try:
        # Explicitly turning sync off or clearing follow_up_date removes any linked Google event.
        if sync_enabled is False or activity.follow_up_date is None:
            if activity.google_event_id:
                delete_google_event(user, activity.google_event_id)
                activity.google_event_id = None
            return

        should_sync = sync_enabled is True or bool(activity.google_event_id)
        if not should_sync:
            return

        summary = _activity_summary(activity)
        description = activity.description or ""
        start_str = activity.follow_up_date.isoformat()

        if activity.google_event_id:
            try:
                update_google_event(
                    user,
                    activity.google_event_id,
                    title=summary,
                    start_str=start_str,
                    all_day=True,
                    description=description,
                )
            except Exception as exc:
                status = getattr(getattr(exc, "resp", None), "status", None)
                if status in (404, 410):
                    # Event was deleted in Google Calendar; recreate if explicitly requested
                    if sync_enabled is True:
                        created = create_google_event(
                            user,
                            title=summary,
                            start_str=start_str,
                            all_day=True,
                            description=description,
                        )
                        activity.google_event_id = created["gcal_id"]
                    else:
                        activity.google_event_id = None
                else:
                    raise
        else:
            created = create_google_event(
                user,
                title=summary,
                start_str=start_str,
                all_day=True,
                description=description,
            )
            activity.google_event_id = created["gcal_id"]
    except Exception:
        logger.warning(
            "Best-effort Google Calendar sync failed for activity %s (user %s)",
            activity.id,
            user.id,
            exc_info=True,
        )


def delete_activity_google_event(user, activity) -> None:
    """Best-effort deletion of a linked Google Calendar event when an activity is deleted."""
    if not user or not getattr(user, "google_calendar_refresh_token", None):
        return
    if not activity.google_event_id:
        return
    try:
        delete_google_event(user, activity.google_event_id)
    except Exception:
        logger.warning(
            "Best-effort Google Calendar delete failed for activity %s (event %s)",
            activity.id,
            activity.google_event_id,
            exc_info=True,
        )
