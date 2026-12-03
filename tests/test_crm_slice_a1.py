"""Integration tests for Track A Slice A1: Additional Interests & Referrals."""

from __future__ import annotations

import models
from tests.auth_support import established_session_headers
from tests.factories import make_account


def test_additional_interests_auth_crud_and_audit(asgi_client, db, admin_headers, make_user):
    assert asgi_client.get("/api/additional-interests").status_code == 401

    # Read-only role user can GET but cannot POST/DELETE
    ro_role = models.Role(name="read_only_ai_test", permissions=["clients.read"])
    db.session.add(ro_role)
    db.session.flush()
    ro_user = make_user(email="ai-readonly@example.test", is_admin=False)
    ro_user.roles = [ro_role]
    db.session.commit()
    ro_headers = established_session_headers(ro_user)

    assert asgi_client.get("/api/additional-interests", headers=ro_headers).status_code == 200
    assert (
        asgi_client.post(
            "/api/additional-interests",
            headers=ro_headers,
            json={"name": "Blocked Bank"},
        ).status_code
        == 403
    )

    # Create
    created = asgi_client.post(
        "/api/additional-interests",
        headers=admin_headers,
        json={
            "name": "TD Canada Trust",
            "address1": "100 Main St",
            "city": "Toronto",
            "province": "on",
            "postal_code": "M5V 1A1",
        },
    )
    assert created.status_code == 201, created.text
    item = created.json()
    assert item["province"] == "ON"
    assert item["name"] == "TD Canada Trust"

    # Search & pagination
    listed = asgi_client.get("/api/additional-interests?search=TD&per_page=10", headers=ro_headers)
    assert listed.status_code == 200
    assert listed.json()["pagination"]["total"] == 1
    assert listed.json()["data"][0]["id"] == item["id"]

    # Update
    updated = asgi_client.put(
        f"/api/additional-interests/{item['id']}",
        headers=admin_headers,
        json={"city": "Ottawa", "address2": "Suite 200"},
    )
    assert updated.status_code == 200
    assert updated.json()["city"] == "Ottawa"
    assert updated.json()["address2"] == "Suite 200"

    # Read-only cannot delete; admin can delete (204)
    assert (
        asgi_client.delete(f"/api/additional-interests/{item['id']}", headers=ro_headers).status_code
        == 403
    )
    assert (
        asgi_client.delete(
            f"/api/additional-interests/{item['id']}", headers=admin_headers
        ).status_code
        == 204
    )
    assert (
        asgi_client.get(f"/api/additional-interests/{item['id']}", headers=admin_headers).status_code
        == 404
    )
    assert models.AuditLog.query.filter_by(entity_type="additional_interest").count() >= 3
