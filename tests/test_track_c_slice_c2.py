"""Track C — Slice C2 integration tests for FastAPI Google Calendar & Google Contacts routers."""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock, Mock

import models
from app.services.google import oauth_service
from tests.auth_support import established_session_headers
from tests.factories import (
    make_account,
    make_branch,
    make_brokerage,
    make_member,
)


def _make_company(db, name: str) -> models.InsuranceCompany:
    company = models.InsuranceCompany(name=name)
    db.session.add(company)
    db.session.commit()
    return company


def test_slice_c2_routes_are_registered_on_fastapi(asgi_app):
    openapi_paths = set(asgi_app.openapi()["paths"].keys())
    assert any(path.startswith("/api/google-calendar") for path in openapi_paths)
    assert any(path.startswith("/api/google-contacts") for path in openapi_paths)


def test_google_calendar_status_auth_url_events_and_disconnect_audit(
    app, asgi_client, db, test_user, auth_headers, monkeypatch,
):
    # Initially disconnected
    status_resp = asgi_client.get("/api/google-calendar/status", headers=auth_headers)
    assert status_resp.status_code == 200
    assert status_resp.json() == {"success": True, "data": {"connected": False, "email": None}}

    # Auth URL
    monkeypatch.setitem(app.config, "GOOGLE_CLIENT_ID", "test-client-id")
    monkeypatch.setitem(app.config, "GOOGLE_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setattr(
        oauth_service,
        "build_auth_url",
        lambda state, **_kwargs: f"https://accounts.google.com/o/oauth2/auth?state={state}",
    )
    auth_url_resp = asgi_client.get("/api/google-calendar/auth-url", headers=auth_headers)
    assert auth_url_resp.status_code == 200
    assert auth_url_resp.json()["success"] is True
    assert "accounts.google.com" in auth_url_resp.json()["auth_url"]

    # Connect user & fetch events
    test_user.google_calendar_refresh_token = "tok-refresh"
    test_user.google_calendar_access_token = "tok-access"
    test_user.google_calendar_email = "broker@example.com"
    db.session.commit()

    monkeypatch.setattr(oauth_service, "get_credentials", Mock(return_value=Mock()))
    fake_build = MagicMock()
    fake_build.return_value.events.return_value.list.return_value.execute.return_value = {
        "items": [
            {
                "id": "evt-1",
                "summary": "Renewal Call",
                "start": {"dateTime": "2026-12-01T10:00:00Z"},
                "end": {"dateTime": "2026-12-01T10:30:00Z"},
                "description": "Review coverage",
                "location": "Phone",
                "htmlLink": "https://calendar.google.com/event?eid=1",
            }
        ]
    }
    monkeypatch.setattr("googleapiclient.discovery.build", fake_build)

    events_resp = asgi_client.get(
        "/api/google-calendar/events?start=2026-12-01&end=2026-12-31",
        headers=auth_headers,
    )
    assert events_resp.status_code == 200
    body = events_resp.json()
    assert body["success"] is True
    assert len(body["data"]) == 1
    assert body["data"][0]["id"] == "gcal-evt-1"
    assert body["data"][0]["extendedProps"]["source"] == "google"

    # Disconnect revokes best-effort, clears tokens, and writes AuditLog
    monkeypatch.setattr("requests.post", Mock(return_value=Mock(status_code=200)))
    disc_resp = asgi_client.delete("/api/google-calendar/disconnect", headers=auth_headers)
    assert disc_resp.status_code == 200
    assert disc_resp.json()["success"] is True

    db.session.expire_all()
    reloaded = db.session.get(models.User, test_user.id)
    assert reloaded.google_calendar_refresh_token is None
    assert reloaded.google_calendar_email is None
    audit = models.AuditLog.query.filter_by(
        operation="google_disconnect", entity_type="User", entity_id=str(test_user.id)
    ).first()
    assert audit is not None


def test_google_contacts_rbac_read_only_user_blocked_from_mutations(
    asgi_client, db, make_user,
):
    brokerage = make_brokerage(db)
    branch = make_branch(db, brokerage=brokerage)
    read_only_role = models.Role(
        name="read_only_c2_test",
        description="Read only test role",
        permissions=["clients.read"],
    )
    db.session.add(read_only_role)
    db.session.flush()

    viewer = make_user(
        email="ro-contacts@example.com",
        brokerage_id=brokerage.id,
        branch_id=branch.id,
    )
    viewer.roles.append(read_only_role)
    db.session.commit()
    viewer_headers = established_session_headers(viewer)

    contact = models.GoogleContact(
        user_id=viewer.id,
        google_resource_name="people/ro1",
        display_name="Viewer Contact",
        match_status="pending",
    )
    db.session.add(contact)
    db.session.commit()

    # Reads succeed (both with and without trailing slash)
    assert asgi_client.get("/api/google-contacts/", headers=viewer_headers).status_code == 200
    assert asgi_client.get("/api/google-contacts", headers=viewer_headers).status_code == 200
    assert (
        asgi_client.get(
            f"/api/google-contacts/{contact.id}/matches", headers=viewer_headers
        ).status_code
        == 200
    )

    # Mutations are forbidden without clients.write
    assert asgi_client.post("/api/google-contacts/sync", headers=viewer_headers).status_code == 403
    assert (
        asgi_client.post(
            f"/api/google-contacts/{contact.id}/reject", headers=viewer_headers
        ).status_code
        == 403
    )
    assert (
        asgi_client.delete(f"/api/google-contacts/{contact.id}", headers=viewer_headers).status_code
        == 403
    )


def test_google_contacts_sync_requests_birthdays_and_cleans_stale_links(
    asgi_client, db, make_user, monkeypatch,
):
    brokerage = make_brokerage(db)
    branch = make_branch(db, brokerage=brokerage)
    broker = make_user(
        email="sync-broker@example.com",
        brokerage_id=brokerage.id,
        branch_id=branch.id,
        user_level="agent",
    )
    broker.google_calendar_refresh_token = "tok-refresh"
    account = make_account(db, brokerage_id=brokerage.id, branch_id=branch.id, name="Jane Doe")
    member = make_member(db, account, first_name="Jane", last_name="Doe", is_primary=True)
    stale_member = make_member(db, account, first_name="Stale", last_name="Person")
    company = _make_company(db, "Stale Insurer")

    existing_gc = models.GoogleContact(
        user_id=broker.id,
        google_resource_name="people/keep1",
        display_name="Jane Doe",
        match_status="approved",
        matched_member_id=member.id,
        matched_client_id=account.customer_code,
    )
    stale_gc = models.GoogleContact(
        user_id=broker.id,
        google_resource_name="people/stale1",
        display_name="Old Contact",
        match_status="approved",
        matched_member_id=stale_member.id,
        matched_insurance_company_id=company.id,
    )
    db.session.add_all([existing_gc, stale_gc])
    db.session.flush()
    member.google_contact_id = existing_gc.id
    stale_member.google_contact_id = stale_gc.id
    company.google_contact_id = stale_gc.id
    stale_gc_id = stale_gc.id
    stale_member_id = stale_member.id
    company_id = company.id
    member_id = member.id
    db.session.commit()

    monkeypatch.setattr(oauth_service, "get_credentials", Mock(return_value=Mock()))
    connections_list = MagicMock()
    connections_list.return_value.execute.return_value = {
        "connections": [
            {
                "resourceName": "people/keep1",
                "names": [{"displayName": "Jane Doe", "givenName": "Jane", "familyName": "Doe"}],
                "emailAddresses": [{"value": "jane@example.com", "type": "home"}],
                "phoneNumbers": [{"value": "416-555-0199", "type": "mobile"}],
                "birthdays": [{"date": {"year": 1988, "month": 7, "day": 14}}],
            },
            {
                "resourceName": "people/new1",
                "names": [{"displayName": "New Prospect"}],
            },
        ]
    }
    fake_build = MagicMock()
    fake_build.return_value.people.return_value.connections.return_value.list = connections_list
    monkeypatch.setattr("googleapiclient.discovery.build", fake_build)

    headers = established_session_headers(broker)
    resp = asgi_client.post("/api/google-contacts/sync", headers=headers)
    assert resp.status_code == 200, resp.json()
    data = resp.json()["data"]
    assert data == {
        "created": 1,
        "updated": 1,
        "deleted": 1,
        "unlinked_members": 1,
        "total": 2,
    }

    # Verify birthdays was included in personFields
    called_fields = connections_list.call_args.kwargs["personFields"]
    assert "birthdays" in called_fields

    db.session.expire_all()
    assert db.session.get(models.GoogleContact, stale_gc_id) is None
    assert db.session.get(models.AccountMember, stale_member_id).google_contact_id is None
    assert db.session.get(models.InsuranceCompany, company_id).google_contact_id is None
    updated_member = db.session.get(models.AccountMember, member_id)
    assert updated_member.dob == date(1988, 7, 14)

    # Verify list accepts per_page=1000 (used by GoogleContactsPage.vue loadCounts)
    list_resp = asgi_client.get(
        "/api/google-contacts/?status=all&per_page=1000", headers=headers
    )
    assert list_resp.status_code == 200
    assert list_resp.json()["data"]["total"] == 2
    assert list_resp.json()["data"]["per_page"] == 1000


def test_google_contacts_branch_scoping_privacy_and_clean_delete(asgi_client, db, make_user):
    brokerage = make_brokerage(db)
    branch_a = make_branch(db, brokerage=brokerage, name="Branch A")
    branch_b = make_branch(db, brokerage=brokerage, name="Branch B")

    broker_a1 = make_user(
        email="broker-a1@example.com",
        brokerage_id=brokerage.id,
        branch_id=branch_a.id,
        user_level="agent",
    )
    broker_a2 = make_user(
        email="broker-a2@example.com",
        brokerage_id=brokerage.id,
        branch_id=branch_a.id,
        user_level="agent",
    )
    broker_b = make_user(
        email="broker-b@example.com",
        brokerage_id=brokerage.id,
        branch_id=branch_b.id,
        user_level="agent",
    )

    acct_a = make_account(db, brokerage_id=brokerage.id, branch_id=branch_a.id, name="Alice A")
    member_a = make_member(db, acct_a, first_name="Alice", last_name="A", is_primary=True)
    company = _make_company(db, "Aviva Canada")

    gc_a1 = models.GoogleContact(
        user_id=broker_a1.id,
        google_resource_name="people/a1",
        display_name="Alice A",
        match_status="pending",
    )
    gc_b = models.GoogleContact(
        user_id=broker_b.id,
        google_resource_name="people/b1",
        display_name="Alice A",
        match_status="pending",
    )
    db.session.add_all([gc_a1, gc_b])
    db.session.commit()

    headers_a1 = established_session_headers(broker_a1)
    headers_a2 = established_session_headers(broker_a2)
    headers_b = established_session_headers(broker_b)

    # Branch B broker cannot link to Branch A member or view Branch A client/member
    assert (
        asgi_client.post(
            f"/api/google-contacts/{gc_b.id}/link-member",
            headers=headers_b,
            json={"member_id": member_a.id},
        ).status_code
        == 404
    )
    assert (
        asgi_client.get(
            f"/api/google-contacts/by-member/{member_a.id}", headers=headers_b
        ).status_code
        == 404
    )
    assert (
        asgi_client.get(
            f"/api/google-contacts/by-client/{acct_a.customer_code}", headers=headers_b
        ).status_code
        == 404
    )

    # Branch A broker 1 links contact to member_a and insurer company
    link_resp = asgi_client.post(
        f"/api/google-contacts/{gc_a1.id}/link-member",
        headers=headers_a1,
        json={"member_id": member_a.id},
    )
    assert link_resp.status_code == 200
    assert link_resp.json()["data"]["matched_member_id"] == member_a.id

    comp_resp = asgi_client.post(
        f"/api/google-contacts/{gc_a1.id}/link-company",
        headers=headers_a1,
        json={"company_id": company.id},
    )
    assert comp_resp.status_code == 200
    assert comp_resp.json()["data"]["matched_insurance_company_id"] == company.id
    assert comp_resp.json()["data"]["matched_insurance_company_name"] == "Aviva Canada"

    # Broker A1 sees their contact on by-client; Broker A2 does NOT see Broker A1's private contact
    by_client_a1 = asgi_client.get(
        f"/api/google-contacts/by-client/{acct_a.customer_code}", headers=headers_a1
    )
    assert by_client_a1.status_code == 200
    assert len(by_client_a1.json()["data"]) == 1

    by_client_a2 = asgi_client.get(
        f"/api/google-contacts/by-client/{acct_a.customer_code}", headers=headers_a2
    )
    assert by_client_a2.status_code == 200
    assert by_client_a2.json()["data"] == []

    # Deleting gc_a1 cleanly clears BOTH AccountMember.google_contact_id & InsuranceCompany.google_contact_id
    gc_a1_id = gc_a1.id
    member_a_id = member_a.id
    company_id = company.id
    del_resp = asgi_client.delete(f"/api/google-contacts/{gc_a1_id}", headers=headers_a1)
    assert del_resp.status_code == 200
    assert del_resp.json() == {"success": True}

    db.session.expire_all()
    assert db.session.get(models.AccountMember, member_a_id).google_contact_id is None
    assert db.session.get(models.InsuranceCompany, company_id).google_contact_id is None
    assert (
        models.AuditLog.query.filter_by(
            operation="delete", entity_type="google_contact", entity_id=str(gc_a1_id)
        ).first()
        is not None
    )
