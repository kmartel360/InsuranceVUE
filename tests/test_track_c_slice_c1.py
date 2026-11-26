"""Track C, Slice C1 verification tests: Email Templates, Social Content, and deprecated places/commapp_signoffs."""

from __future__ import annotations

import smtplib

import models
from tests.auth_support import established_session_headers
from tests.factories import make_account, make_branch


def _user_with_permissions(
    db,
    make_user,
    *,
    email: str,
    permissions: list[str],
    brokerage_id: int,
    branch_id: int,
    can_view_all_clients: bool = False,
):
    role = models.Role(
        name=f"role-{email}",
        description="Slice C1 RBAC test role",
        permissions=permissions,
    )
    db.session.add(role)
    db.session.flush()
    user = make_user(
        email=email,
        brokerage_id=brokerage_id,
        branch_id=branch_id,
        can_view_all_clients=can_view_all_clients,
    )
    user.roles.append(role)
    db.session.commit()
    return user, established_session_headers(user)


def test_slice_c1_legacy_flask_routes_are_unregistered(app, asgi_app):
    flask_rules = {rule.rule for rule in app.url_map.iter_rules()}
    for prefix in (
        "/api/places/",
        "/api/commapp-signoffs/",
        "/api/email-templates",
        "/api/social-content/",
    ):
        assert not any(rule.startswith(prefix) for rule in flask_rules), (
            f"Legacy Flask routes still registered for {prefix}: {flask_rules}"
        )

    openapi_paths = set(asgi_app.openapi()["paths"].keys())
    assert "/api/email-templates" in openapi_paths
    assert "/api/email-templates/available-variables" in openapi_paths
    assert "/api/email-templates/send" in openapi_paths
    assert "/api/social-content/assets" in openapi_paths
    assert "/api/social-content/drafts" in openapi_paths


def test_email_templates_rbac_crud_preview_scoping_and_send_html_escaping(
    asgi_client, db, make_user, admin_headers, monkeypatch,
):
    from app.routers import email_templates as router_mod

    brokerage = models.Brokerage(name="Email Brokerage")
    db.session.add(brokerage)
    db.session.flush()
    branch_a = make_branch(db, brokerage=brokerage, name="Branch A")
    branch_b = make_branch(db, brokerage=brokerage, name="Branch B")
    account_a = make_account(db, brokerage_id=brokerage.id, branch_id=branch_a.id, name="Alice Corp")
    account_b = make_account(db, brokerage_id=brokerage.id, branch_id=branch_b.id, name="Bob Corp")
    db.session.commit()

    # Unauthenticated -> 401
    assert asgi_client.get("/api/email-templates").status_code == 401
    assert asgi_client.post("/api/email-templates/send", json={}).status_code == 401

    # Broker with clients.read + clients.write cannot create/edit/delete templates (requires settings.manage)
    _, broker_headers = _user_with_permissions(
        db,
        make_user,
        email="et-broker@example.test",
        permissions=["clients.read", "clients.write"],
        brokerage_id=brokerage.id,
        branch_id=branch_a.id,
    )
    assert asgi_client.get("/api/email-templates", headers=broker_headers).status_code == 200
    assert (
        asgi_client.get("/api/email-templates/available-variables", headers=broker_headers).status_code
        == 200
    )
    assert (
        asgi_client.post(
            "/api/email-templates",
            json={"key": "custom_welcome", "name": "Welcome", "subject": "Hi", "body": "Hello {name}"},
            headers=broker_headers,
        ).status_code
        == 403
    )

    # Admin creates template -> 201 + duplicate key -> 400
    created = asgi_client.post(
        "/api/email-templates",
        json={"key": "custom_welcome", "name": "Welcome", "subject": "Hi {name}", "body": "Hello {name}"},
        headers=admin_headers,
    )
    assert created.status_code == 201, created.json()
    assert created.json()["key"] == "custom_welcome"
    assert (
        asgi_client.post(
            "/api/email-templates",
            json={"key": "custom_welcome", "name": "Dup", "subject": "Hi", "body": "Body"},
            headers=admin_headers,
        ).status_code
        == 400
    )

    # Preview respects branch/account scope: in-scope -> 200, out-of-scope -> 404
    preview_ok = asgi_client.post(
        "/api/email-templates/custom_welcome/preview",
        json={"customer_code": account_a.customer_code, "use_sample_data": False},
        headers=broker_headers,
    )
    assert preview_ok.status_code == 200, preview_ok.json()
    assert "Alice Corp" in preview_ok.json()["body"]

    preview_denied = asgi_client.post(
        "/api/email-templates/custom_welcome/preview",
        json={"customer_code": account_b.customer_code, "use_sample_data": False},
        headers=broker_headers,
    )
    assert preview_denied.status_code == 404

    # Update & delete custom template (admin)
    updated = asgi_client.put(
        "/api/email-templates/custom_welcome",
        json={"name": "Updated Welcome", "subject": "Updated {name}"},
        headers=admin_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Updated Welcome"

    # Send escapes HTML in email body and checks account scope when customer_code is passed
    captured: list[str] = []

    class FakeSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def ehlo(self):
            pass

        def starttls(self):
            pass

        def login(self, user, pwd):
            pass

        def sendmail(self, sender, recipients, msg_str):
            captured.append(msg_str)

    monkeypatch.setenv("GMAIL_USER", "broker@example.test")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "secret-pass")
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    assert (
        asgi_client.post(
            "/api/email-templates/send",
            json={
                "to_email": "client@example.test",
                "subject": "Hello",
                "body": "<script>alert(1)</script>\nLine 2",
                "customer_code": account_b.customer_code,
            },
            headers=broker_headers,
        ).status_code
        == 404
    )
    sent = asgi_client.post(
        "/api/email-templates/send",
        json={
            "to_email": "client@example.test",
            "subject": "Hello",
            "body": "<script>alert(1)</script>\nLine 2",
            "customer_code": account_a.customer_code,
        },
        headers=broker_headers,
    )
    assert sent.status_code == 200, sent.json()
    assert captured and "&lt;script&gt;alert(1)&lt;/script&gt;<br>Line 2" in captured[0]

    # System template cannot be deleted (403) and resets cleanly
    sys_tpl = models.EmailTemplate(
        key="renewal", name="Edited Renewal", subject="Old", body="Old", is_system=True
    )
    db.session.add(sys_tpl)
    db.session.commit()
    assert asgi_client.delete("/api/email-templates/renewal", headers=admin_headers).status_code == 403
    reset = asgi_client.post("/api/email-templates/renewal/reset", headers=admin_headers)
    assert reset.status_code == 200
    assert reset.json()["name"] == router_mod.get_default_templates()["renewal"]["name"]

    assert asgi_client.delete("/api/email-templates/custom_welcome", headers=admin_headers).status_code == 200


def test_social_content_requires_marketing_manage_permission(asgi_client, db, make_user):
    brokerage = models.Brokerage(name="Marketing Brokerage")
    db.session.add(brokerage)
    db.session.flush()
    branch = make_branch(db, brokerage=brokerage, name="Main")
    db.session.commit()

    _, no_marketing_headers = _user_with_permissions(
        db,
        make_user,
        email="csr-no-mkt@example.test",
        permissions=["clients.read", "policies.read"],
        brokerage_id=brokerage.id,
        branch_id=branch.id,
    )
    assert asgi_client.get("/api/social-content/assets", headers=no_marketing_headers).status_code == 403
    assert asgi_client.get("/api/social-content/branding", headers=no_marketing_headers).status_code == 403
    assert asgi_client.get("/api/social-content/drafts", headers=no_marketing_headers).status_code == 403

    _, marketing_headers = _user_with_permissions(
        db,
        make_user,
        email="broker-mkt@example.test",
        permissions=["marketing.manage"],
        brokerage_id=brokerage.id,
        branch_id=branch.id,
    )
    assert asgi_client.get("/api/social-content/assets", headers=marketing_headers).status_code == 200
    assert asgi_client.get("/api/social-content/branding", headers=marketing_headers).status_code == 200
    assert asgi_client.get("/api/social-content/drafts", headers=marketing_headers).status_code == 200
