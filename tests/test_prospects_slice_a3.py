"""Integration tests for Track A Slice A3: FastAPI Prospects RBAC, Validation & Audit Trail."""

from __future__ import annotations

import models
from tests.auth_support import established_session_headers
from tests.factories import make_branch


def test_prospects_rbac_validation_delete_and_convert_audit(asgi_client, db, make_user):
    assert asgi_client.get("/api/prospects").status_code == 401
    assert asgi_client.get("/api/prospects/x-dates").status_code == 401

    branch = make_branch(db)
    ro_role = models.Role(name="ro_prospects_test", permissions=["clients.read"])
    db.session.add(ro_role)
    db.session.flush()

    broker = make_user(
        email="pros-broker@example.test",
        brokerage_id=branch.brokerage_id,
        branch_id=branch.id,
        user_level="agent",
    )
    ro_user = make_user(
        email="pros-ro@example.test",
        brokerage_id=branch.brokerage_id,
        branch_id=branch.id,
        user_level="agent",
    )
    ro_user.roles = [ro_role]
    db.session.commit()

    broker_headers = established_session_headers(broker)
    ro_headers = established_session_headers(ro_user)

    # Read-only user can list/read/x-dates, cannot create/delete
    assert asgi_client.get("/api/prospects", headers=ro_headers).status_code == 200
    assert asgi_client.get("/api/prospects/x-dates", headers=ro_headers).status_code == 200
    assert (
        asgi_client.post(
            "/api/prospects",
            headers=ro_headers,
            json={"name": "Blocked Prospect"},
        ).status_code
        == 403
    )

    # Invalid follow_up_date and negative estimated_annual_premium rejected with 422 (no silent swallow)
    assert (
        asgi_client.post(
            "/api/prospects",
            headers=broker_headers,
            json={"name": "Bad Date", "follow_up_date": "not-a-date"},
        ).status_code
        == 422
    )
    assert (
        asgi_client.post(
            "/api/prospects",
            headers=broker_headers,
            json={"name": "Bad Premium", "estimated_annual_premium": -100},
        ).status_code
        == 422
    )

    # Create and delete unreferenced prospect -> audited
    created = asgi_client.post(
        "/api/prospects",
        headers=broker_headers,
        json={"name": "Deletable Prospect", "estimated_annual_premium": 2400.50},
    )
    assert created.status_code == 201, created.text
    code = created.json()["data"]["customer_code"]
    assert created.json()["data"]["estimated_annual_premium"] == 2400.5

    assert asgi_client.delete(f"/api/prospects/{code}", headers=ro_headers).status_code == 403
    deleted = asgi_client.delete(f"/api/prospects/{code}", headers=broker_headers)
    assert deleted.status_code == 200
    assert (
        models.AuditLog.query.filter_by(
            entity_type="account", entity_id=code, operation="delete"
        ).count()
        == 1
    )

    # Create and convert prospect -> audited
    created2 = asgi_client.post(
        "/api/prospects",
        headers=broker_headers,
        json={"first_name": "Taylor", "last_name": "Reed"},
    )
    assert created2.status_code == 201
    p2 = created2.json()["data"]
    assert p2["display_name"] == "Taylor Reed"

    conv = asgi_client.post(
        f"/api/prospects/{p2['customer_code']}/convert",
        headers=broker_headers,
        json={"version": p2["version"]},
    )
    assert conv.status_code == 201, conv.text
    assert conv.json()["data"]["is_prospect"] is False
    assert (
        models.AuditLog.query.filter_by(
            entity_type="account", entity_id=p2["customer_code"], operation="update"
        ).count()
        == 1
    )
