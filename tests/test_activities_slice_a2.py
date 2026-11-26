"""Integration tests for Track A Slice A2: FastAPI Activities, Bulk Actions, Statistics & ICS Export."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import models
from tests.auth_support import established_session_headers
from tests.factories import make_account


def test_activities_pagination_filters_bulk_stats_ics_and_rbac(
    asgi_client, db, make_user,
):
    assert asgi_client.get("/api/activities").status_code == 401

    brok = models.Brokerage(name="Act Brokerage")
    db.session.add(brok)
    db.session.flush()
    branch_a = models.Branch(brokerage_id=brok.id, office_code="ACTA1", name="Act A")
    branch_b = models.Branch(brokerage_id=brok.id, office_code="ACTB1", name="Act B")
    ro_role = models.Role(name="ro_activities_test", permissions=["clients.read"])
    db.session.add_all([branch_a, branch_b, ro_role])
    db.session.flush()

    broker_a = make_user(
        email="act-a@example.test",
        brokerage_id=brok.id,
        branch_id=branch_a.id,
        can_view_all_clients=False,
    )
    broker_b = make_user(
        email="act-b@example.test",
        brokerage_id=brok.id,
        branch_id=branch_b.id,
        can_view_all_clients=False,
    )
    ro_user = make_user(
        email="act-ro@example.test",
        brokerage_id=brok.id,
        branch_id=branch_a.id,
        can_view_all_clients=False,
    )
    ro_user.roles = [ro_role]
    db.session.commit()

    headers_a = established_session_headers(broker_a)
    headers_b = established_session_headers(broker_b)
    headers_ro = established_session_headers(ro_user)

    acct_a = make_account(
        db,
        name="Québec Client — René",
        brokerage_id=brok.id,
        branch_id=branch_a.id,
        writing_user_id=broker_a.id,
    )
    acct_b = make_account(
        db,
        name="Other Branch Client",
        brokerage_id=brok.id,
        branch_id=branch_b.id,
        writing_user_id=broker_b.id,
    )

    # Read-only user can list/read/stats/ics, cannot create/delete
    assert asgi_client.get("/api/activities", headers=headers_ro).status_code == 200
    assert (
        asgi_client.post(
            "/api/activities",
            headers=headers_ro,
            json={"activity_type": "call", "title": "Blocked"},
        ).status_code
        == 403
    )

    today = datetime.now(UTC).date()
    # Create open overdue activity with French UTF-8 title & long description (for RFC 5545 folding)
    a1_resp = asgi_client.post(
        "/api/activities",
        headers=headers_a,
        json={
            "activity_type": "call",
            "title": "Suivi renouvellement Québec — dossier spécial très urgent pour René",
            "description": "Long description with accented characters éèêëç and punctuation; comma, backslash\\",
            "priority": "urgent",
            "status": "open",
            "client_customer_code": acct_a.customer_code,
            "follow_up_date": (today - timedelta(days=1)).isoformat(),
        },
    )
    assert a1_resp.status_code == 201, a1_resp.text
    a1 = a1_resp.json()
    assert a1["client_name"] == "Québec Client — René"

    # Creating directly as closed sets closed_at & closed_by_user_id automatically
    a2_resp = asgi_client.post(
        "/api/activities",
        headers=headers_a,
        json={
            "activity_type": "note",
            "title": "Completed onboarding note",
            "priority": "low",
            "status": "closed",
            "client_customer_code": acct_a.customer_code,
            "follow_up_date": (today + timedelta(days=3)).isoformat(),
        },
    )
    assert a2_resp.status_code == 201, a2_resp.text
    a2 = a2_resp.json()
    assert a2["closed_at"] is not None
    assert a2["closed_by_user_id"] == broker_a.id

    # Branch B creates an activity that must stay invisible to Branch A
    b_resp = asgi_client.post(
        "/api/activities",
        headers=headers_b,
        json={
            "activity_type": "call",
            "title": "Branch B secret follow-up",
            "priority": "high",
            "status": "open",
            "client_customer_code": acct_b.customer_code,
            "follow_up_date": (today + timedelta(days=2)).isoformat(),
        },
    )
    assert b_resp.status_code == 201
    b_act = b_resp.json()

    # Paginated list + filter[title_icontains] works and includes both top-level and pagination metadata
    paged = asgi_client.get(
        "/api/activities?page=1&limit=10&filter[title_icontains]=renouvellement",
        headers=headers_a,
    )
    assert paged.status_code == 200
    body = paged.json()
    assert body["total"] == 1
    assert body["pagination"]["total"] == 1
    assert [row["id"] for row in body["data"]] == [a1["id"]]

    # Calendar view requests limit=1000 with date-range filters and must not 422
    cal = asgi_client.get(
        "/api/activities?include=client&filter[status_eq]=open&limit=1000"
        f"&filter[follow_up_date_gte]={(today - timedelta(days=7)).isoformat()}"
        f"&filter[follow_up_date_lte]={(today + timedelta(days=7)).isoformat()}",
        headers=headers_a,
    )
    assert cal.status_code == 200
    assert cal.json()["per_page"] == 1000
    assert [row["id"] for row in cal.json()["data"]] == [a1["id"]]

    # Statistics are strictly scoped to Branch A (no Branch B leak)
    stats = asgi_client.get("/api/activities/statistics", headers=headers_a)
    assert stats.status_code == 200
    st = stats.json()
    assert st["total_activities"] == 2
    assert st["open_activities"] == 1
    assert st["closed_activities"] == 1
    assert st["overdue_followups"] == 1
    assert st["upcoming_followups"] == 0

    # Bulk close only affects in-scope open activities (Branch B ID ignored!)
    bulk_c = asgi_client.post(
        "/api/activities/bulk-close",
        headers=headers_a,
        json={"activity_ids": [a1["id"], b_act["id"]]},
    )
    assert bulk_c.status_code == 200
    assert bulk_c.json()["closed_count"] == 1

    # Bulk open reopens both Branch A activities, still ignoring Branch B
    bulk_o = asgi_client.post(
        "/api/activities/bulk-open",
        headers=headers_a,
        json={"activity_ids": [a1["id"], a2["id"], b_act["id"]]},
    )
    assert bulk_o.status_code == 200
    assert bulk_o.json()["opened_count"] == 2

    # ICS export returns valid RFC 5545 text/calendar with clean UTF-8 folding and scoped rows
    ics = asgi_client.get("/api/activities/export.ics?filter[status_eq]=open", headers=headers_a)
    assert ics.status_code == 200
    assert "text/calendar" in ics.headers["content-type"]
    text = ics.text
    assert "BEGIN:VCALENDAR" in text
    assert f"UID:activity-{a1['id']}@insurance-client-management" in text
    assert f"UID:activity-{b_act['id']}@insurance-client-management" not in text
    # Unfolding folded lines restores intact accented UTF-8 characters
    unfolded = text.replace("\r\n ", "")
    assert "Québec — dossier spécial très urgent pour René" in unfolded
    assert "éèêëç" in unfolded

    # Audit logs written
    assert models.AuditLog.query.filter_by(entity_type="client_activity").count() >= 4
