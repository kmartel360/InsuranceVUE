"""Comprehensive verification tests for Phase 1 Email System Overhaul."""

from __future__ import annotations

import email
import smtplib
from pathlib import Path

import models
from app.services.email import email_delivery_service
from app.utils.documents.document_service import DocumentService
from tests.auth_support import established_session_headers
from tests.factories import make_account, make_branch


def _make_broker(db, make_user, *, email_addr: str, brokerage_id: int, branch_id: int):
    role = models.Role(
        name=f"role-{email_addr}",
        description="Email v2 test role",
        permissions=["clients.read", "clients.write", "documents.read"],
    )
    db.session.add(role)
    db.session.flush()
    user = make_user(
        email=email_addr,
        brokerage_id=brokerage_id,
        branch_id=branch_id,
    )
    user.roles.append(role)
    db.session.flush()
    personal = models.PersonalInfo(
        user_id=user.id,
        first_name="Jordan",
        last_name="Taylor",
        office_phone="(416) 555-0199",
        primary_phone_type="office",
    )
    db.session.add(personal)
    db.session.commit()
    return user, established_session_headers(user)


def test_sample_preview_curated_variables_and_signature_persistence(
    asgi_client, db, make_user, admin_headers
):
    brokerage = models.Brokerage(name="Maple Leaf Brokers")
    db.session.add(brokerage)
    db.session.flush()
    branch = make_branch(db, brokerage=brokerage, name="Ottawa Branch")
    _broker, broker_headers = _make_broker(
        db,
        make_user,
        email_addr="jordan@mapleleaf.test",
        brokerage_id=brokerage.id,
        branch_id=branch.id,
    )

    # Curated variables include Client, Policy, InsuranceCompany, Prospect, Broker
    vars_resp = asgi_client.get("/api/email-templates/available-variables", headers=broker_headers)
    assert vars_resp.status_code == 200
    groups = vars_resp.json()["data"]
    assert {"Client", "Policy", "InsuranceCompany", "Prospect", "Broker"}.issubset(groups.keys())
    client_vars = {v["field_name"] for v in groups["Client"]}
    assert {"first_name", "last_name", "company_name", "email", "phone"}.issubset(client_vars)
    assert "brokerage_id" not in client_vars

    # Default auto-generated signature reflects broker profile
    sig_get = asgi_client.get("/api/email-templates/signature", headers=broker_headers)
    assert sig_get.status_code == 200
    assert sig_get.json()["is_custom"] is False
    assert "Jordan Taylor" in sig_get.json()["signature"]
    assert "Maple Leaf Brokers" in sig_get.json()["signature"]

    # Update custom signature
    sig_put = asgi_client.put(
        "/api/email-templates/signature",
        json={"signature": "Jordan Taylor, RIBO\nSenior Broker\n(416) 555-0199"},
        headers=broker_headers,
    )
    assert sig_put.status_code == 200
    assert sig_put.json()["is_custom"] is True
    assert "RIBO" in sig_put.json()["signature"]

    # Create categorized template using first_name, insurer_name, current_insurer, broker_signature
    created = asgi_client.post(
        "/api/email-templates",
        json={
            "key": "renewal_v2_test",
            "name": "Renewal V2",
            "category": "renewal",
            "subject": "Renewal for {first_name} ({policy_number})",
            "body": "Hi {first_name} {last_name},\nInsurer: {insurer_name}\nX-Date: {current_insurer}\nMissing: {unknown_token}\n\n{broker_signature}",
        },
        headers=admin_headers,
    )
    assert created.status_code == 201, created.json()
    assert created.json()["category"] == "renewal"

    # Sample preview succeeds (fixing the old primary_phone AttributeError!),
    # populates custom broker signature, generates branded HTML, and reports unresolved tokens
    preview = asgi_client.post(
        "/api/email-templates/renewal_v2_test/preview",
        json={"use_sample_data": True, "use_branded_html": True},
        headers=broker_headers,
    )
    assert preview.status_code == 200, preview.json()
    data = preview.json()
    assert data["using_sample_data"] is True
    assert "John" in data["subject"]
    assert "POL-2026-001" in data["subject"]
    assert "John Smith" in data["body"]
    assert "Intact Insurance" in data["body"]
    assert "Aviva Canada" in data["body"]
    assert "Jordan Taylor, RIBO" in data["body"]
    assert data["unresolved_variables"] == ["{unknown_token}"]
    assert "<table" in data["html_body"]
    assert "Maple Leaf Brokers" in data["html_body"]

    # Category filter on list endpoint
    filtered = asgi_client.get(
        "/api/email-templates", params={"category": "renewal"}, headers=broker_headers
    )
    assert filtered.status_code == 200
    assert any(t["key"] == "renewal_v2_test" for t in filtered.json()["data"])


def test_eml_export_embeds_pdf_attachment_and_logs_activity(
    asgi_client, db, make_user, tmp_path, monkeypatch
):
    monkeypatch.setattr(DocumentService, "_get_upload_dir", classmethod(lambda cls: tmp_path))

    brokerage = models.Brokerage(name="Harbour Insurance")
    db.session.add(brokerage)
    db.session.flush()
    branch_a = make_branch(db, brokerage=brokerage, name="West")
    branch_b = make_branch(db, brokerage=brokerage, name="East")
    account_a = make_account(db, brokerage_id=brokerage.id, branch_id=branch_a.id, name="Sarah Connor")
    account_b = make_account(db, brokerage_id=brokerage.id, branch_id=branch_b.id, name="Other Client")
    broker, broker_headers = _make_broker(
        db,
        make_user,
        email_addr="broker@harbour.test",
        brokerage_id=brokerage.id,
        branch_id=branch_a.id,
    )

    pdf_path = Path(tmp_path) / "policy_dec.pdf"
    pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"
    pdf_path.write_bytes(pdf_bytes)

    category = models.DocumentCategory(name="Policy Declarations", category_type="client_document")
    db.session.add(category)
    db.session.flush()

    doc_a = models.Document(
        client_customer_code=account_a.customer_code,
        document_category_id=category.id,
        document_type="client",
        filename="Auto_Declarations.pdf",
        stored_filename="policy_dec.pdf",
        file_path=str(pdf_path),
        mime_type="application/pdf",
        file_size=len(pdf_bytes),
        user_id=broker.id,
    )
    doc_b = models.Document(
        client_customer_code=account_b.customer_code,
        document_category_id=category.id,
        document_type="client",
        filename="Secret_Other.pdf",
        stored_filename="policy_dec.pdf",
        file_path=str(pdf_path),
        mime_type="application/pdf",
        file_size=len(pdf_bytes),
        user_id=broker.id,
    )
    db.session.add_all([doc_a, doc_b])
    db.session.commit()

    # Cross-branch attachment is blocked with 404
    denied = asgi_client.post(
        "/api/email-templates/export-eml",
        json={
            "to_email": "sarah@example.test",
            "subject": "Test",
            "body": "Body",
            "customer_code": account_a.customer_code,
            "document_ids": [doc_b.id],
        },
        headers=broker_headers,
    )
    assert denied.status_code == 404

    # In-scope EML export succeeds with X-Unsent: 1, branded HTML, embedded PDF, and EmailLog + ClientActivity
    exported = asgi_client.post(
        "/api/email-templates/export-eml",
        json={
            "to_email": "sarah@example.test",
            "cc_emails": ["spouse@example.test"],
            "subject": "Your Auto Policy Package",
            "body": "Hi Sarah,\n\nPlease find your declarations attached.",
            "customer_code": account_a.customer_code,
            "document_ids": [doc_a.id],
            "use_branded_html": True,
            "log_activity": True,
        },
        headers=broker_headers,
    )
    assert exported.status_code == 200
    assert exported.headers["content-type"].startswith("message/rfc822")
    assert ".eml" in exported.headers["content-disposition"]

    parsed = email.message_from_bytes(exported.content)
    assert parsed["X-Unsent"] == "1"
    assert parsed["To"] == "sarah@example.test"
    assert parsed["Cc"] == "spouse@example.test"
    assert parsed["Subject"] == "Your Auto Policy Package"

    attachments = [
        (part.get_filename(), part.get_payload(decode=True))
        for part in parsed.walk()
        if part.get_content_disposition() == "attachment"
    ]
    assert len(attachments) == 1
    assert attachments[0][0] == "Auto_Declarations.pdf"
    assert attachments[0][1] == pdf_bytes

    # History endpoint returns logged email and linked ClientActivity exists
    history = asgi_client.get(
        "/api/email-templates/history",
        params={"customer_code": account_a.customer_code},
        headers=broker_headers,
    )
    assert history.status_code == 200
    rows = history.json()["data"]
    assert len(rows) == 1
    assert rows[0]["delivery_method"] == "outlook_eml"
    assert rows[0]["activity_id"] is not None

    activity = db.session.get(models.ClientActivity, rows[0]["activity_id"])
    assert activity is not None
    assert activity.activity_type == "email_sent"
    assert activity.status == "closed"
    assert "Auto_Declarations.pdf" in (activity.description or "")


def test_smtp_send_with_cc_attachments_and_external_logging(
    asgi_client, db, make_user, tmp_path, monkeypatch
):
    monkeypatch.setattr(DocumentService, "_get_upload_dir", classmethod(lambda cls: tmp_path))
    brokerage = models.Brokerage(name="Summit Insurance")
    db.session.add(brokerage)
    db.session.flush()
    branch = make_branch(db, brokerage=brokerage, name="Main")
    account = make_account(db, brokerage_id=brokerage.id, branch_id=branch.id, name="Elena Vance")
    broker, broker_headers = _make_broker(
        db,
        make_user,
        email_addr="broker@summit.test",
        brokerage_id=brokerage.id,
        branch_id=branch.id,
    )

    captured: list[tuple[list[str], str]] = []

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
            captured.append((list(recipients), msg_str))

    monkeypatch.setenv("GMAIL_USER", "mailer@summit.test")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "app-secret")
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)

    sent = asgi_client.post(
        "/api/email-templates/send",
        json={
            "to_email": "elena@example.test",
            "cc_emails": ["co@example.test"],
            "bcc_emails": ["archive@summit.test"],
            "subject": "Renewal Ready",
            "body": "Hi Elena,\nYour renewal is ready.",
            "customer_code": account.customer_code,
            "use_branded_html": True,
            "log_activity": True,
        },
        headers=broker_headers,
    )
    assert sent.status_code == 200, sent.json()
    assert sent.json()["email_log_id"] is not None
    assert sent.json()["activity_id"] is not None
    assert len(captured) == 1
    envelope_rcpts, raw_msg = captured[0]
    assert set(envelope_rcpts) == {"elena@example.test", "co@example.test", "archive@summit.test"}
    assert "Bcc:" not in raw_msg
    assert "Reply-To: broker@summit.test" in raw_msg

    # External log endpoint (e.g. Outlook Web)
    ext = asgi_client.post(
        "/api/email-templates/log-external",
        json={
            "delivery_method": "outlook_web",
            "to_email": "elena@example.test",
            "subject": "Follow-up from Outlook Web",
            "body": "Just checking in.",
            "customer_code": account.customer_code,
            "log_activity": True,
        },
        headers=broker_headers,
    )
    assert ext.status_code == 200, ext.json()
    assert ext.json()["activity_id"] is not None


def test_email_ai_assist_uses_gemini_service(asgi_client, db, make_user, monkeypatch):
    brokerage = models.Brokerage(name="Beacon Brokers")
    db.session.add(brokerage)
    db.session.flush()
    branch = make_branch(db, brokerage=brokerage, name="HQ")
    _broker, broker_headers = _make_broker(
        db,
        make_user,
        email_addr="ai@beacon.test",
        brokerage_id=brokerage.id,
        branch_id=branch.id,
    )

    monkeypatch.setattr(email_delivery_service, "require_gemini_api_key", lambda _actor: "fake-key")
    monkeypatch.setattr(
        email_delivery_service,
        "_generate_content",
        lambda *_args, **_kwargs: {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": '{"subject": "Quick Renewal Check-In", "body": "Hi {first_name},\\n\\nLet us review your policy.\\n\\n{broker_signature}"}'
                            }
                        ]
                    }
                }
            ]
        },
    )

    resp = asgi_client.post(
        "/api/email-templates/ai-assist",
        json={
            "mode": "template",
            "instruction": "Short renewal check-in",
            "category": "renewal",
            "tone": "warm",
            "preserve_variables": True,
        },
        headers=broker_headers,
    )
    assert resp.status_code == 200, resp.json()
    assert resp.json()["subject"] == "Quick Renewal Check-In"
    assert "{first_name}" in resp.json()["body"]
    assert "{broker_signature}" in resp.json()["body"]
