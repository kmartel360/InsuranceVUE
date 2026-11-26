from datetime import date, timedelta
from unittest.mock import MagicMock

from app.services.google import calendar_service


def test_build_google_event_body_handles_all_day_exclusive_end_and_timed_defaults():
    single_day = calendar_service.build_google_event_body(
        title="CE Credit Deadline",
        start_str="2026-11-26",
        all_day=True,
    )
    assert single_day["start"] == {"date": "2026-11-26"}
    assert single_day["end"] == {"date": "2026-11-27"}

    multi_day = calendar_service.build_google_event_body(
        title="Conference",
        start_str="2026-11-26",
        end_str="2026-11-29",
        all_day=True,
    )
    assert multi_day["end"] == {"date": "2026-11-29"}

    timed = calendar_service.build_google_event_body(
        title="Underwriter Call",
        start_str="2026-11-26T14:00:00",
        all_day=False,
        time_zone="America/Toronto",
    )
    assert timed["start"] == {"dateTime": "2026-11-26T14:00:00", "timeZone": "America/Toronto"}
    assert timed["end"] == {"dateTime": "2026-11-26T15:00:00", "timeZone": "America/Toronto"}


def test_standalone_activity_crud_privacy_and_work_queue_visibility(
    asgi_client, db, auth_headers, admin_headers, test_user,
):
    other_headers = admin_headers
    due = (date.today() + timedelta(days=2)).isoformat()

    created = asgi_client.post(
        "/api/activities",
        json={
            "activity_type": "manual",
            "title": "Complete annual RIBO CE credits",
            "priority": "high",
            "status": "open",
            "follow_up_date": due,
        },
        headers=auth_headers,
    )
    assert created.status_code == 201, created.text
    act_id = created.json()["id"]
    assert created.json()["client_customer_code"] is None
    assert created.json()["client_name"] is None

    # Appears in creator's activities list and work queue
    list_own = asgi_client.get("/api/activities", headers=auth_headers)
    assert list_own.status_code == 200
    assert any(row["id"] == act_id for row in list_own.json())

    wq_own = asgi_client.get(
        "/api/policy-rewrite/work-queue?kind=activity", headers=auth_headers
    ).json()["data"]
    matched = [row for row in wq_own["items"] if row["meta"]["activity_id"] == act_id]
    assert len(matched) == 1
    assert matched[0]["customer_code"] is None
    assert matched[0]["client_name"] is None

    # Private from another user in the same branch
    list_other = asgi_client.get("/api/activities", headers=other_headers)
    assert not any(row["id"] == act_id for row in list_other.json())
    get_other = asgi_client.get(f"/api/activities/{act_id}", headers=other_headers)
    assert get_other.status_code == 404

    # Creator can update & close it
    closed = asgi_client.put(
        f"/api/activities/{act_id}",
        json={"status": "closed", "notes": "Submitted"},
        headers=auth_headers,
    )
    assert closed.status_code == 200
    assert closed.json()["status"] == "closed"

    wq_after = asgi_client.get(
        "/api/policy-rewrite/work-queue?kind=activity", headers=auth_headers
    ).json()["data"]
    assert not any(row["meta"]["activity_id"] == act_id for row in wq_after["items"])


def test_standalone_activity_syncs_to_google_calendar_on_create_update_delete(
    asgi_client, db, auth_headers, test_user, monkeypatch,
):
    test_user.google_calendar_refresh_token = "fake-refresh-token"
    db.session.commit()

    events_api = MagicMock()
    events_api.insert.return_value.execute.return_value = {
        "id": "gcal-evt-123",
        "htmlLink": "https://calendar.google.com/event?eid=123",
    }
    events_api.patch.return_value.execute.return_value = {
        "id": "gcal-evt-123",
        "htmlLink": "https://calendar.google.com/event?eid=123",
    }
    events_api.delete.return_value.execute.return_value = {}
    fake_service = MagicMock()
    fake_service.events.return_value = events_api
    monkeypatch.setattr(calendar_service, "_calendar_service", lambda _u: fake_service)

    due = (date.today() + timedelta(days=3)).isoformat()
    created = asgi_client.post(
        "/api/activities",
        json={
            "activity_type": "manual",
            "title": "Submit broker license renewal",
            "priority": "medium",
            "status": "open",
            "follow_up_date": due,
            "sync_to_google": True,
        },
        headers=auth_headers,
    )
    assert created.status_code == 201, created.text
    act_id = created.json()["id"]
    assert created.json()["google_event_id"] == "gcal-evt-123"
    events_api.insert.assert_called_once()

    # Closing updates the linked Google Calendar event with checkmark prefix
    updated = asgi_client.put(
        f"/api/activities/{act_id}",
        json={"status": "closed"},
        headers=auth_headers,
    )
    assert updated.status_code == 200
    events_api.patch.assert_called_once()
    patch_body = events_api.patch.call_args.kwargs["body"]
    assert patch_body["summary"].startswith("✓ ")

    # Deleting removes the linked Google Calendar event
    deleted = asgi_client.delete(f"/api/activities/{act_id}", headers=auth_headers)
    assert deleted.status_code == 204
    events_api.delete.assert_called_once_with(calendarId="primary", eventId="gcal-evt-123")


def test_google_calendar_crud_endpoints(compat_asgi_client, db, auth_headers, test_user, monkeypatch):
    client = compat_asgi_client
    test_user.google_calendar_refresh_token = "fake-refresh-token"
    db.session.commit()

    events_api = MagicMock()
    events_api.insert.return_value.execute.return_value = {
        "id": "gcal-999",
        "htmlLink": "https://calendar.google.com/event?eid=999",
    }
    events_api.patch.return_value.execute.return_value = {
        "id": "gcal-999",
        "htmlLink": "https://calendar.google.com/event?eid=999",
    }
    events_api.delete.return_value.execute.return_value = {}
    fake_service = MagicMock()
    fake_service.events.return_value = events_api
    monkeypatch.setattr(calendar_service, "_calendar_service", lambda _u: fake_service)

    post_resp = client.post(
        "/api/google-calendar/events",
        json={
            "title": "Lunch with Aviva rep",
            "start": "2026-12-01T12:00:00",
            "end": "2026-12-01T13:00:00",
            "allDay": False,
            "location": "Downtown",
            "timeZone": "America/Toronto",
        },
        headers=auth_headers,
    )
    assert post_resp.status_code == 201, post_resp.json
    assert post_resp.json["data"]["gcal_id"] == "gcal-999"

    patch_resp = client.patch(
        "/api/google-calendar/events/gcal-999",
        json={"title": "Lunch with Aviva underwriter", "start": "2026-12-02", "allDay": True},
        headers=auth_headers,
    )
    assert patch_resp.status_code == 200, patch_resp.json
    patch_body = events_api.patch.call_args.kwargs["body"]
    assert patch_body["start"] == {"date": "2026-12-02"}
    assert patch_body["end"] == {"date": "2026-12-03"}

    del_resp = client.delete("/api/google-calendar/events/gcal-999", headers=auth_headers)
    assert del_resp.status_code == 200
    events_api.delete.assert_called_once_with(calendarId="primary", eventId="gcal-999")
