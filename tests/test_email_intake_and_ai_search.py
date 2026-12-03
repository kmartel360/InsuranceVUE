"""End-to-end tests for Drop-Anywhere Email Intake (.eml/.msg), Contact Enrichment,
Attachment-to-Documents Filing, Raw E&O Archiving, and PII-Redacted AI Chat Search."""

from __future__ import annotations

import email.message
import io
import json

from pypdf import PdfWriter

import models
from app.routers import documents as documents_router_mod
from app.services.gemini import broker_assistant_service
from app.utils.documents.file_storage import FileStorageService
from tests.auth_support import established_session_headers
from tests.factories import make_account, make_member, make_rewrite_quote


def _make_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _build_eml(
    *,
    from_header: str,
    to_header: str,
    subject: str,
    body: str,
    message_id: str = "<msg-001@example.test>",
    attachments: list[tuple[str, bytes, str, bool]] | None = None,
) -> bytes:
    msg = email.message.EmailMessage()
    msg["From"] = from_header
    msg["To"] = to_header
    msg["Subject"] = subject
    msg["Date"] = "Tue, 18 Nov 2026 14:30:00 -0500"
    msg["Message-ID"] = message_id
    msg.set_content(body)
    for filename, data, ctype, is_inline in attachments or []:
        maintype, subtype = ctype.split("/", 1)
        if is_inline:
            msg.add_attachment(
                data,
                maintype=maintype,
                subtype=subtype,
                filename=filename,
                disposition="inline",
                cid=f"<{filename}>",
            )
        else:
            msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=filename)
    return msg.as_bytes()


def _make_category(db, name: str = "General Documents") -> models.DocumentCategory:
    cat = models.DocumentCategory(
        name=name,
        description=name,
        category_type="client_document",
        is_active=True,
        sort_order=1,
    )
    db.session.add(cat)
    db.session.commit()
    return cat


def _isolate_storage(monkeypatch, tmp_path):
    upload_root = tmp_path / "docs" / "clientdocuments"
    monkeypatch.setattr(FileStorageService, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(FileStorageService, "BASE_UPLOAD_DIR", upload_root)
    monkeypatch.setattr(documents_router_mod, "_PROJECT_ROOT", tmp_path)
    return upload_root


def test_parse_underwriter_email_matches_policy_and_excludes_carrier_domain(
    asgi_client, admin_headers, db, test_user, tmp_path, monkeypatch,
):
    _isolate_storage(monkeypatch, tmp_path)
    account = make_account(
        db,
        customer_code="880001",
        name="Apex Roofing Inc.",
        emails=[{"type": "primary", "email": "owner@apexroofing.ca"}],
    )
    quote = make_rewrite_quote(db, account, test_user, policy_number="POL-778899", status="issued")

    eml_bytes = _build_eml(
        from_header="Jane Underwriter <underwriting@intact.net>",
        to_header="broker@brokerage.ca",
        subject="RE: Renewal Requirements - POL-778899",
        body="Hi Kevin, please provide an updated commercial questionnaire for POL-778899.",
        attachments=[
            ("renewal_checklist.pdf", _make_pdf_bytes(), "application/pdf", False),
            ("image001.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 200, "image/png", True),
        ],
    )

    resp = asgi_client.post(
        "/api/emails/parse",
        headers=admin_headers,
        files={"file": ("underwriter_note.eml", eml_bytes, "message/rfc822")},
    )
    assert resp.status_code == 200, resp.json()
    body = resp.json()
    assert body["parsed"]["from_email"] == "underwriting@intact.net"
    assert len(body["parsed"]["attachments"]) == 2
    assert body["parsed"]["attachments"][0]["is_inline_signature_image"] is False
    assert body["parsed"]["attachments"][0]["allowed_for_documents"] is True
    assert body["parsed"]["attachments"][1]["is_inline_signature_image"] is True

    assert len(body["matches"]) == 1
    match = body["matches"][0]
    assert match["customer_code"] == "880001"
    assert match["matched_policy_id"] == quote.id
    assert match["confidence"] == "high"
    # Carrier domain must NEVER be suggested for client contact enrichment!
    assert "underwriting@intact.net" not in match["missing_emails"]


def test_unmatched_email_manual_select_contact_enrichment_ingest_and_rename(
    asgi_client, admin_headers, db, test_user, tmp_path, monkeypatch,
):
    upload_root = _isolate_storage(monkeypatch, tmp_path)
    cat = _make_category(db)
    account = make_account(
        db,
        customer_code="880002",
        name="Sarah Jenkins",
        emails=[],
        phones=[],
    )
    member = make_member(
        db,
        account,
        first_name="Sarah",
        last_name="Jenkins",
        is_primary=True,
        emails=[],
        phones=[],
    )
    quote = make_rewrite_quote(db, account, test_user, policy_number="AUTO-5544", status="issued")

    eml_bytes = _build_eml(
        from_header="Sarah J <sarah.new@gmail.com>",
        to_header="broker@brokerage.ca",
        subject="Drop collision on 2021 Honda Civic",
        body=(
            "Hi Kevin,\n\n"
            "Please remove collision coverage on my 2021 Honda Civic effective Dec 1.\n"
            "I have attached the signed change form.\n\n"
            "Thanks,\nSarah\nCell: 416-555-0199"
        ),
        message_id="<sarah-drop-collision@gmail.com>",
        attachments=[("signed_change_form.pdf", _make_pdf_bytes(), "application/pdf", False)],
    )

    # 1. Parse finds unknown sender email + signature phone
    parse_resp = asgi_client.post(
        "/api/emails/parse",
        headers=admin_headers,
        files={"file": ("sarah_email.eml", eml_bytes, "message/rfc822")},
    )
    assert parse_resp.status_code == 200, parse_resp.json()
    parsed = parse_resp.json()["parsed"]
    assert parsed["signature_phones"] == ["(416) 555-0199"]

    # 2. Broker searches & selects Account 880002 -> enrichment endpoint detects missing email & phone
    enrich_resp = asgi_client.post(
        "/api/emails/account-enrichment",
        headers=admin_headers,
        json={
            "customer_code": "880002",
            "candidate_emails": [parsed["from_email"]],
            "candidate_phones": parsed["signature_phones"],
            "message_id": parsed["message_id"],
            "content_hash": parsed["content_hash"],
        },
    )
    assert enrich_resp.status_code == 200, enrich_resp.json()
    enrich_data = enrich_resp.json()["data"]
    assert enrich_data["missing_emails"] == ["sarah.new@gmail.com"]
    assert enrich_data["missing_phones"] == ["(416) 555-0199"]
    assert enrich_data["duplicate_log_id"] is None

    # 3. Broker ingests email: enriches member contact, archives .eml, creates CLOSED activity, saves PDF to Documents
    meta = {
        "customer_code": "880002",
        "policy_id": quote.id,
        "activity_status": "closed",
        "broker_notes": "Confirmed written client instruction for E&O.",
        "selected_attachments": [{"index": 0, "document_category_id": cat.id}],
        "contact_update": {
            "member_id": member.id,
            "add_email": "sarah.new@gmail.com",
            "email_type": "personal",
            "add_phone": "(416) 555-0199",
            "phone_type": "mobile",
        },
    }
    ingest_resp = asgi_client.post(
        "/api/emails/ingest",
        headers=admin_headers,
        data={"metadata": json.dumps(meta)},
        files={"file": ("sarah_email.eml", eml_bytes, "message/rfc822")},
    )
    assert ingest_resp.status_code == 201, ingest_resp.json()
    ingested = ingest_resp.json()
    assert ingested["contact_enrichment"]["updated"] is True
    assert ingested["contact_enrichment"]["added_email"] == "sarah.new@gmail.com"
    assert len(ingested["saved_documents"]) == 1
    assert "Sarah_Jenkins_880002/AUTO-5544/" in ingested["saved_documents"][0]["file_path"]

    activity_id = ingested["activity_id"]
    email_log_id = ingested["email_log"]["id"]
    assert ingested["email_log"]["direction"] == "inbound"
    assert ingested["email_log"]["has_raw_file"] is True

    # Verify activity defaulted to closed
    db.session.expire_all()
    activity = db.session.get(models.ClientActivity, activity_id)
    assert activity.activity_type == "email_received"
    assert activity.status == "closed"
    assert activity.closed_at is not None

    # Verify member & synced account now have the email + phone
    reloaded_member = db.session.get(models.AccountMember, member.id)
    assert any(e.get("email") == "sarah.new@gmail.com" for e in reloaded_member.emails)
    assert any("555-0199" in (p.get("number") or "") for p in reloaded_member.phones)

    # Verify raw .eml is archived in _emails/ and ignored by Document folder scan
    raw_dir = upload_root / "Sarah_Jenkins_880002" / "_emails"
    assert any(raw_dir.glob("*.eml"))
    scan_resp = asgi_client.get("/api/accounts/880002/documents/scan", headers=admin_headers)
    assert scan_resp.status_code == 200
    assert scan_resp.json()["count"] == 0

    # Verify viewer & raw download endpoints
    by_act = asgi_client.get(f"/api/emails/by-activity/{activity_id}", headers=admin_headers)
    assert by_act.status_code == 200
    assert by_act.json()["email_log"]["id"] == email_log_id

    raw_dl = asgi_client.get(f"/api/emails/{email_log_id}/raw", headers=admin_headers)
    assert raw_dl.status_code == 200
    assert b"remove collision coverage" in raw_dl.content

    # Duplicate detection warns on re-check
    dup_resp = asgi_client.post(
        "/api/emails/account-enrichment",
        headers=admin_headers,
        json={
            "customer_code": "880002",
            "candidate_emails": ["sarah.new@gmail.com"],
            "candidate_phones": ["(416) 555-0199"],
            "message_id": parsed["message_id"],
            "content_hash": parsed["content_hash"],
        },
    )
    assert dup_resp.json()["data"]["duplicate_log_id"] == email_log_id
    assert dup_resp.json()["data"]["missing_emails"] == []

    # Account customer-code change moves folder and keeps EmailLog.raw_file_path synced!
    reloaded_acct = db.session.get(models.Account, "880002")
    rename_resp = asgi_client.post(
        "/api/accounts/880002/change-code",
        headers=admin_headers,
        json={"new_customer_code": "880003", "version": reloaded_acct.version},
    )
    assert rename_resp.status_code == 200, rename_resp.json()
    raw_dl_after = asgi_client.get(f"/api/emails/{email_log_id}/raw", headers=admin_headers)
    assert raw_dl_after.status_code == 200


def test_ai_chat_searches_logged_emails_with_dynamic_pii_redaction_and_rbac(
    asgi_client, admin_headers, db, make_user, test_user, monkeypatch,
):
    account = make_account(
        db,
        customer_code="880009",
        name="Sarah Jenkins",
        address1="42 Maple Crescent",
        emails=[{"type": "personal", "email": "sarah.jenkins@gmail.com"}],
    )
    make_member(db, account, first_name="Sarah", last_name="Jenkins", is_primary=True)

    log = models.EmailLog(
        user_id=test_user.id,
        customer_code=account.customer_code,
        direction="inbound",
        from_email="sarah.jenkins@gmail.com",
        from_name="Sarah Jenkins",
        delivery_method="eml_drop",
        status="received",
        to_email="broker@brokerage.ca",
        subject="Collision removal for Sarah Jenkins",
        body_text=(
            "Hi Kevin, Sarah Jenkins here from 42 Maple Crescent. "
            "Please remove collision coverage on the 2021 Civic (VIN 2HGFC2F59MH123456). "
            "Call me at 416-555-0199 or sarah.jenkins@gmail.com."
        ),
    )
    db.session.add(log)
    db.session.commit()

    captured_payload: dict = {}

    def _fake_generate(api_key, model, payload, timeout=None):
        captured_payload["payload"] = payload
        return {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": "Yes — the client requested removing collision on the 2021 Civic [Inbound Email, 2026-11-18]."
                            }
                        ]
                    }
                }
            ],
            "usageMetadata": {"promptTokenCount": 50, "candidatesTokenCount": 20, "totalTokenCount": 70},
        }

    monkeypatch.setattr(broker_assistant_service, "require_gemini_api_key", lambda _u: "fake-key")
    monkeypatch.setattr(
        broker_assistant_service, "resolve_gemini_api_key", lambda _u: ("fake-key", "server")
    )
    monkeypatch.setattr(broker_assistant_service, "_generate_content", _fake_generate)
    monkeypatch.setattr(broker_assistant_service, "search_uw_manuals", lambda *a, **k: [])

    resp = asgi_client.post(
        "/api/assistant/chat",
        headers=admin_headers,
        json={
            "messages": [{"role": "user", "content": "Did the client ask to remove collision?"}],
            "mode": "page_context",
            "include_page_context": True,
            "include_correspondence": True,
            "page_context": {"customer_code": "880009"},
        },
    )
    assert resp.status_code == 200, resp.json()
    data = resp.json()["data"]
    assert data["correspondence_searched"] is True
    assert len(data["correspondence_citations"]) == 1
    cite = data["correspondence_citations"][0]
    assert cite["kind"] == "inbound_email"
    # Verify dynamic account PII + regex PII were completely scrubbed BEFORE Gemini saw them!
    sent_text = json.dumps(captured_payload["payload"])
    assert "Sarah Jenkins" not in sent_text
    assert "42 Maple Crescent" not in sent_text
    assert "sarah.jenkins@gmail.com" not in sent_text
    assert "416-555-0199" not in sent_text
    assert "2HGFC2F59MH123456" not in sent_text
    assert "collision" in sent_text.lower()

    # Outsider broker without account scope gets 0 correspondence citations (fail-closed)
    outsider = make_user(email="outsider-ai@example.test")
    outsider_headers = established_session_headers(outsider)
    out_resp = asgi_client.post(
        "/api/assistant/chat",
        headers=outsider_headers,
        json={
            "messages": [{"role": "user", "content": "Did the client ask to remove collision?"}],
            "mode": "page_context",
            "include_page_context": True,
            "include_correspondence": True,
            "page_context": {"customer_code": "880009"},
        },
    )
    assert out_resp.status_code == 200
    assert out_resp.json()["data"]["correspondence_citations"] == []
