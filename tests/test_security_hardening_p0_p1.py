"""Security regression tests for Critical & High P0/P1 audit findings.

Covers:
- C-1: Unsandboxed Jinja2 SSTI in DOCX templates + upload magic-byte verification
- C-2: Policy rewrite document generation permission + cross-tenant quote IDOR
- C-3: Cross-brokerage privilege escalation via ``branches.manage``
- H-1: Cross-user IDOR & permission enforcement on earnings adjustments
- H-2: Stored XSS via user-controlled ``mime_type`` served inline + sandbox CSP
- H-4 / L-3: CORS preflight arbitrary-origin reflection & global security headers
- H-6 / H-7: OAuth state cookie binding, replay prevention & encrypted Google tokens
- H-8: HR/salary/PII redaction on ``GET /api/users/by-branch/{branch_id}``
"""

from __future__ import annotations

import io
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

import docx
import pytest
from jinja2.exceptions import SecurityError

import models
from app.services.google import oauth_service
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_documents import service as rewrite_doc_service
from app.utils.uploads import UploadedFile
from tests.auth_support import established_session_headers
from tests.factories import (
    make_account,
    make_branch,
    make_brokerage,
    make_member,
)


def _assign_role(db, user: models.User, role_name: str) -> None:
    role = db.session.query(models.Role).filter(models.Role.name == role_name).first()
    if role is None:
        role = models.Role(name=role_name, description=role_name)
        db.session.add(role)
        db.session.flush()
    user.roles = [role]
    db.session.commit()


def _make_docx_bytes(paragraph_text: str) -> bytes:
    buf = io.BytesIO()
    d = docx.Document()
    d.add_paragraph(paragraph_text)
    d.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# C-1: Jinja2 SandboxedEnvironment + magic-byte validation
# ---------------------------------------------------------------------------


def test_c1_docx_template_ssti_blocked_and_magic_bytes_validated(tmp_path):
    # 1. SSTI payload in DOCX fails inside SandboxedEnvironment
    ssti_docx = tmp_path / "ssti.docx"
    ssti_docx.write_bytes(_make_docx_bytes("{{ ''.__class__.__mro__[1].__subclasses__() }}"))

    from docxtpl import DocxTemplate

    tpl = DocxTemplate(str(ssti_docx))
    with pytest.raises(SecurityError):
        tpl.render({}, jinja_env=rewrite_doc_service._word_environment(), autoescape=True)

    # 2. Magic bytes checked on _validate_file
    fake_docx = UploadedFile(stream=io.BytesIO(b"not a zip archive"), filename="evil.docx", content_type="application/octet-stream")
    with pytest.raises(PolicyRewriteQuoteError, match="Word document"):
        rewrite_doc_service._validate_file(fake_docx)

    fake_pdf = UploadedFile(stream=io.BytesIO(b"<html><script>alert(1)</script></html>"), filename="evil.pdf", content_type="application/pdf")
    with pytest.raises(PolicyRewriteQuoteError, match="PDF"):
        rewrite_doc_service._validate_file(fake_pdf)

    valid_docx = UploadedFile(stream=io.BytesIO(_make_docx_bytes("Hello {{ client_name }}")), filename="ok.docx", content_type="application/octet-stream")
    filename, ext, size = rewrite_doc_service._validate_file(valid_docx)
    assert filename == "ok.docx" and ext == "docx" and size > 0

    from pypdf import PdfWriter

    pdf_buf = io.BytesIO()
    pdf_writer = PdfWriter()
    pdf_writer.add_blank_page(width=200, height=200)
    pdf_writer.write(pdf_buf)
    pdf_buf.seek(0)
    valid_pdf = UploadedFile(stream=pdf_buf, filename="ok.pdf", content_type="application/pdf")
    filename, ext, size = rewrite_doc_service._validate_file(valid_pdf)
    assert filename == "ok.pdf" and ext == "pdf" and size > 0


# ---------------------------------------------------------------------------
# C-2: Document template generation permission & policy/account IDOR
# ---------------------------------------------------------------------------


def test_c2_document_template_generate_requires_permission_and_blocks_idor(
    asgi_client, db, make_user,
):
    brok = make_brokerage(db)
    branch_a = make_branch(db, brokerage=brok)
    branch_b = make_branch(db, brokerage=brok)

    broker_a = make_user(
        email="c2-broker-a@example.test",
        user_level="agent",
        brokerage_id=brok.id,
        branch_id=branch_a.id,
        can_view_all_clients=False,
    )
    readonly_user = make_user(
        email="c2-readonly@example.test",
        user_level="agent",
        brokerage_id=brok.id,
        branch_id=branch_a.id,
        can_view_all_clients=False,
    )
    _assign_role(db, readonly_user, "read_only")

    acct_a = make_account(db, brokerage_id=brok.id, branch_id=branch_a.id)
    acct_b = make_account(db, brokerage_id=brok.id, branch_id=branch_b.id)

    lob = models.LineOfBusiness(name="C2 Auto", coverage_type="auto", is_active=True)
    co = models.InsuranceCompany(name="C2 Insurer")
    cat = models.DocumentCategory(name="C2 DOCS", category_type="client_document", is_active=True)
    db.session.add_all([lob, co, cat])
    db.session.flush()
    ag = models.CommissionCompanyAgreement(
        insurance_company_id=co.id,
        line_of_business_id=lob.id,
        effective_date=date(2026, 1, 1),
        commission_rate=Decimal("0.125"),
    )
    db.session.add(ag)
    db.session.flush()
    quote_a = models.PolicyRewriteQuote(
        client_customer_code=acct_a.customer_code,
        line_of_business_id=lob.id,
        insurance_company_id=co.id,
        commission_agreement_id=ag.id,
        brokerage_id=brok.id,
        branch_id=branch_a.id,
        writing_user_id=broker_a.id,
        start_date=date(2026, 6, 1),
        expiry_date=date(2027, 6, 1),
        premium=Decimal("1000.00"),
        commission_basis={"company": {"rate": "0.125"}},
        status="quote",
    )
    quote_b = models.PolicyRewriteQuote(
        client_customer_code=acct_b.customer_code,
        line_of_business_id=lob.id,
        insurance_company_id=co.id,
        commission_agreement_id=ag.id,
        brokerage_id=brok.id,
        branch_id=branch_b.id,
        writing_user_id=broker_a.id,
        start_date=date(2026, 6, 1),
        expiry_date=date(2027, 6, 1),
        premium=Decimal("1000.00"),
        commission_basis={"company": {"rate": "0.125"}},
        status="quote",
    )
    tpl = models.PolicyRewriteDocumentTemplate(
        name="C2 Rewrite Template",
        purpose="insurer_form",
        document_category_id=cat.id,
        original_filename="c2.docx",
        stored_filename="c2_00000001.docx",
        file_path="instance/document_templates/policy_rewrite/c2_00000001.docx",
        file_size=100,
        file_type="docx",
        is_active=True,
    )
    db.session.add_all([quote_a, quote_b, tpl])
    db.session.commit()

    # Read-only user lacks documents.generate -> 403
    ro_headers = established_session_headers(readonly_user)
    assert (
        asgi_client.post(
            f"/api/accounts/{acct_a.customer_code}/policy-rewrite/quotes/{quote_a.id}/documents",
            headers=ro_headers,
            json={"template_id": tpl.id},
        ).status_code
        == 403
    )

    broker_headers = established_session_headers(broker_a)
    # Out-of-scope account + quote -> 404
    assert (
        asgi_client.post(
            f"/api/accounts/{acct_b.customer_code}/policy-rewrite/quotes/{quote_b.id}/documents",
            headers=broker_headers,
            json={"template_id": tpl.id},
        ).status_code
        == 404
    )
    # In-scope account paired with mismatched out-of-scope quote_id -> 404
    assert (
        asgi_client.post(
            f"/api/accounts/{acct_a.customer_code}/policy-rewrite/quotes/{quote_b.id}/documents",
            headers=broker_headers,
            json={"template_id": tpl.id},
        ).status_code
        == 404
    )


# ---------------------------------------------------------------------------
# C-3: Cross-brokerage escalation via branches.manage
# ---------------------------------------------------------------------------


def test_c3_branch_manager_isolated_to_own_brokerage_and_branch(
    asgi_client, db, make_user,
):
    brok_a = make_brokerage(db, name="Brokerage A")
    brok_b = make_brokerage(db, name="Brokerage B")
    branch_a = make_branch(db, brokerage=brok_a, name="Branch A")
    branch_b = make_branch(db, brokerage=brok_b, name="Branch B")

    bm_a = make_user(
        email="c3-bm-a@example.test",
        user_level="branch_manager",
        brokerage_id=brok_a.id,
        branch_id=branch_a.id,
        can_manage_branches=True,
        can_view_all_clients=False,
    )
    _assign_role(db, bm_a, "branch_manager")

    victim_b = make_user(
        email="c3-victim-b@example.test",
        user_level="agent",
        brokerage_id=brok_b.id,
        branch_id=branch_b.id,
        can_view_all_clients=False,
    )
    unassigned_b = make_user(
        email="c3-unassigned-b@example.test",
        user_level="agent",
        brokerage_id=brok_b.id,
        branch_id=None,
        can_view_all_clients=False,
    )
    db.session.commit()

    bm_headers = established_session_headers(bm_a)

    # Cannot CRUD brokerages at all (admin only)
    assert (
        asgi_client.post("/api/organizations/brokerages", headers=bm_headers, json={"name": "Rogue"}).status_code
        == 403
    )
    assert (
        asgi_client.put(f"/api/organizations/brokerages/{brok_b.id}", headers=bm_headers, json={"name": "Pwned"}).status_code
        == 403
    )
    assert (
        asgi_client.delete(f"/api/organizations/brokerages/{brok_b.id}", headers=bm_headers).status_code
        == 403
    )

    # Cannot read or modify Brokerage B or Branch B
    assert asgi_client.get(f"/api/organizations/brokerages/{brok_b.id}", headers=bm_headers).status_code == 403
    assert asgi_client.get(f"/api/organizations/branches/{branch_b.id}", headers=bm_headers).status_code == 403
    assert (
        asgi_client.post(
            "/api/organizations/branches",
            headers=bm_headers,
            json={"brokerage_id": brok_b.id, "office_code": "ROG01", "name": "Rogue Branch"},
        ).status_code
        == 403
    )
    assert (
        asgi_client.put(
            f"/api/organizations/branches/{branch_b.id}",
            headers=bm_headers,
            json={"name": "Hijacked"},
        ).status_code
        == 403
    )
    assert (
        asgi_client.delete(f"/api/organizations/branches/{branch_b.id}", headers=bm_headers).status_code
        == 403
    )

    # Cannot assign self to Branch B or remove Brokerage B's user or pull them across brokerages
    assert (
        asgi_client.post(
            f"/api/organizations/branches/{branch_b.id}/users/{bm_a.id}/assign",
            headers=bm_headers,
        ).status_code
        == 403
    )
    assert (
        asgi_client.delete(
            f"/api/organizations/branches/{branch_b.id}/users/{victim_b.id}/remove",
            headers=bm_headers,
        ).status_code
        == 403
    )
    assert (
        asgi_client.post(
            f"/api/organizations/branches/{branch_a.id}/users/{victim_b.id}/assign",
            headers=bm_headers,
        ).status_code
        == 403
    )

    # Cannot read Brokerage B's user commission splits
    assert (
        asgi_client.get(
            f"/api/organizations/users/{victim_b.id}/commission-agreements",
            headers=bm_headers,
        ).status_code
        == 403
    )

    # Unassigned users list does not leak Brokerage B's unassigned user
    unassigned_resp = asgi_client.get("/api/organizations/users/unassigned", headers=bm_headers)
    assert unassigned_resp.status_code == 200
    returned_ids = {u["id"] for u in unassigned_resp.json()["users"]}
    assert unassigned_b.id not in returned_ids


# ---------------------------------------------------------------------------
# H-1: Earnings adjustments IDOR & permission check
# ---------------------------------------------------------------------------


def test_h1_earnings_adjustments_blocks_cross_user_idor(asgi_client, db, admin_headers, make_user):
    brok = make_brokerage(db)
    branch = make_branch(db, brokerage=brok)
    broker_a = make_user(email="h1-a@example.test", brokerage_id=brok.id, branch_id=branch.id)
    broker_b = make_user(email="h1-b@example.test", brokerage_id=brok.id, branch_id=branch.id)
    readonly = make_user(email="h1-ro@example.test", brokerage_id=brok.id, branch_id=branch.id)
    _assign_role(db, readonly, "read_only")

    adj_a = asgi_client.post(
        "/api/earnings-adjustments",
        headers=admin_headers,
        json={"payment_month": "2026-04", "amount": 100.0, "user_id": broker_a.id, "branch_id": branch.id},
    ).json()["data"]
    adj_b = asgi_client.post(
        "/api/earnings-adjustments",
        headers=admin_headers,
        json={"payment_month": "2026-04", "amount": 250.0, "user_id": broker_b.id, "branch_id": branch.id},
    ).json()["data"]

    headers_a = established_session_headers(broker_a)
    headers_ro = established_session_headers(readonly)

    # Read-only lacks commissions.read -> 403
    assert asgi_client.get("/api/earnings-adjustments", headers=headers_ro).status_code == 403

    # Broker A querying without user_id only sees Broker A's adjustments
    own_list = asgi_client.get("/api/earnings-adjustments", headers=headers_a)
    assert own_list.status_code == 200
    own_ids = {row["id"] for row in own_list.json()["data"]}
    assert adj_a["id"] in own_ids
    assert adj_b["id"] not in own_ids

    # Broker A requesting Broker B explicitly -> 403
    assert asgi_client.get(f"/api/earnings-adjustments?user_id={broker_b.id}", headers=headers_a).status_code == 403
    assert asgi_client.get(f"/api/earnings-adjustments/{adj_b['id']}", headers=headers_a).status_code == 403
    # Broker A can fetch own adjustment
    assert asgi_client.get(f"/api/earnings-adjustments/{adj_a['id']}", headers=headers_a).status_code == 200


# ---------------------------------------------------------------------------
# H-8: Branch directory redacts HR/salary/PII for non-admin colleagues
# ---------------------------------------------------------------------------


def test_h8_users_by_branch_redacts_colleague_hr_and_pii(asgi_client, db, admin_headers, make_user):
    brok = make_brokerage(db)
    branch = make_branch(db, brokerage=brok)
    viewer = make_user(
        email="h8-viewer@example.test",
        brokerage_id=brok.id,
        branch_id=branch.id,
        can_view_all_clients=False,
    )
    colleague = make_user(
        email="h8-colleague@example.test",
        brokerage_id=brok.id,
        branch_id=branch.id,
        can_view_all_clients=False,
    )
    colleague.base_salary = Decimal("95000.00")
    colleague.employee_number = "EMP-777"
    colleague.monthly_target_revenue = Decimal("15000.00")
    colleague.google_login_email = "private.google@example.test"
    db.session.add(
        models.PersonalInfo(
            user_id=colleague.id,
            first_name="Jane",
            last_name="Colleague",
            address="123 Private Home St",
            postal_code="M5V 1A1",
            has_spouse=True,
            num_dependent_children=2,
        )
    )
    db.session.commit()

    viewer_headers = established_session_headers(viewer)
    resp = asgi_client.get(f"/api/users/by-branch/{branch.id}", headers=viewer_headers)
    assert resp.status_code == 200
    colleague_row = next(u for u in resp.json()["users"] if u["id"] == colleague.id)
    assert colleague_row["first_name"] == "Jane"
    assert colleague_row["last_name"] == "Colleague"
    assert colleague_row["base_salary"] is None
    assert colleague_row["employee_number"] is None
    assert colleague_row["monthly_target_revenue"] is None
    assert colleague_row["personal_info"] is None
    assert colleague_row["google_login_email"] is None
    assert colleague_row["active_sessions"] == 0

    # Admin still sees full HR fields
    admin_resp = asgi_client.get(f"/api/users/by-branch/{branch.id}", headers=admin_headers)
    assert admin_resp.status_code == 200
    admin_row = next(u for u in admin_resp.json()["users"] if u["id"] == colleague.id)
    assert admin_row["base_salary"] == pytest.approx(95000.0)
    assert admin_row["personal_info"]["address"] == "123 Private Home St"


# ---------------------------------------------------------------------------
# H-2: Stored XSS via spoofed mime_type + sandbox CSP on inline view
# ---------------------------------------------------------------------------


def test_h2_document_view_ignores_spoofed_html_mime_and_sets_sandbox_csp(
    asgi_client, db, admin_headers, tmp_path, monkeypatch,
):
    from app.routers import documents as docs_router

    brok = make_brokerage(db)
    branch = make_branch(db, brokerage=brok)
    acct = make_account(db, brokerage_id=brok.id, branch_id=branch.id)
    cat = models.DocumentCategory(name="H2 Test", category_type="client_document", is_active=True)
    db.session.add(cat)
    db.session.flush()

    client_dir = tmp_path / "docs" / "clientdocuments" / acct.customer_code
    client_dir.mkdir(parents=True)
    txt_file = client_dir / "notes.txt"
    txt_file.write_bytes(b"<html><script>alert(1)</script></html>")
    pdf_file = client_dir / "policy.pdf"
    pdf_file.write_bytes(b"%PDF-1.4\n%%EOF\n")

    # Even if an old DB row had a poisoned text/html mime_type, /view must neutralize it
    poisoned_doc = models.Document(
        document_type="client",
        client_customer_code=acct.customer_code,
        document_category_id=cat.id,
        filename="notes.txt",
        stored_filename="notes.txt",
        file_path=f"docs/clientdocuments/{acct.customer_code}/notes.txt",
        file_size=txt_file.stat().st_size,
        mime_type="text/html",
        uploaded_by="attacker@example.test",
        uploaded_at=date.today(),
    )
    pdf_doc = models.Document(
        document_type="client",
        client_customer_code=acct.customer_code,
        document_category_id=cat.id,
        filename="policy.pdf",
        stored_filename="policy.pdf",
        file_path=f"docs/clientdocuments/{acct.customer_code}/policy.pdf",
        file_size=pdf_file.stat().st_size,
        mime_type="application/pdf",
        uploaded_by="broker@example.test",
        uploaded_at=date.today(),
    )
    db.session.add_all([poisoned_doc, pdf_doc])
    db.session.commit()

    monkeypatch.setattr(docs_router, "_PROJECT_ROOT", tmp_path)

    txt_resp = asgi_client.get(f"/api/documents/{poisoned_doc.id}/view", headers=admin_headers)
    assert txt_resp.status_code == 200
    assert "text/html" not in txt_resp.headers["content-type"].lower()
    assert "attachment" in txt_resp.headers["content-disposition"].lower()

    pdf_resp = asgi_client.get(f"/api/documents/{pdf_doc.id}/view", headers=admin_headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"].startswith("application/pdf")
    assert "inline" in pdf_resp.headers["content-disposition"].lower()
    assert "sandbox" in pdf_resp.headers.get("content-security-policy", "")


# ---------------------------------------------------------------------------
# H-4 / L-3: CORS preflight rejects untrusted origins + global security headers
# ---------------------------------------------------------------------------


def test_h4_cors_preflight_blocks_untrusted_origin_and_sets_global_headers(asgi_client):
    evil = asgi_client.options(
        "/api/accounts",
        headers={
            "Origin": "https://evil.attacker.example",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "X-Evil-Header",
        },
    )
    assert evil.status_code == 403
    assert "access-control-allow-origin" not in evil.headers
    assert "access-control-allow-credentials" not in evil.headers

    trusted = asgi_client.options(
        "/api/accounts",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "X-Evil-Header",
        },
    )
    assert trusted.status_code == 200
    assert trusted.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "X-Evil-Header" not in trusted.headers["access-control-allow-headers"]

    # Direct non-router routes receive security headers via gateway_guards
    health = asgi_client.get("/healthz")
    assert health.status_code == 200
    assert health.headers.get("x-frame-options") == "DENY"
    assert health.headers.get("x-content-type-options") == "nosniff"


# ---------------------------------------------------------------------------
# H-6 / H-7: OAuth cookie binding, replay prevention & Google token encryption
# ---------------------------------------------------------------------------


def test_h6_h7_oauth_cookie_binding_replay_and_token_encryption(
    asgi_client, app, db, test_user, monkeypatch,
):
    monkeypatch.setitem(app.config, "FRONTEND_URL", "https://app.example.test")
    monkeypatch.setattr(
        oauth_service,
        "exchange_code_for_credentials",
        lambda code, state, scopes=None: SimpleNamespace(
            token="secret-google-access",
            refresh_token="secret-google-refresh",
            expiry=datetime.now(UTC).replace(tzinfo=None) + timedelta(hours=1),
        ),
    )
    monkeypatch.setattr(
        oauth_service,
        "get_userinfo",
        lambda creds: {"id": "sub-h7", "email": "h7@example.test"},
    )
    test_user.google_sub = "sub-h7"
    db.session.commit()

    # 1. Missing oauth_state_binding cookie -> rejected (blocks Login CSRF)
    with app.app_context():
        login_state = oauth_service.make_state_token(None, purpose="login")
        payload = oauth_service.verify_state_token(login_state) or {}
        good_cookie = {
            oauth_service.OAUTH_STATE_COOKIE: oauth_service.make_oauth_cookie_value(
                str(payload.get("nonce") or "")
            )
        }

    no_cookie = asgi_client.get(
        f"/auth/google/callback?code=c1&state={login_state}",
        follow_redirects=False,
    )
    assert no_cookie.status_code == 302
    assert no_cookie.headers["location"] == "https://app.example.test/login?google_error=state_invalid"

    # 2. First use with valid cookie succeeds; replaying the exact same state is rejected
    first = asgi_client.get(
        f"/auth/google/callback?code=c1&state={login_state}",
        cookies=good_cookie,
        follow_redirects=False,
    )
    assert first.status_code == 302
    assert first.headers["location"] == "https://app.example.test/dashboard?google_login=1"

    replay = asgi_client.get(
        f"/auth/google/callback?code=c1&state={login_state}",
        cookies=good_cookie,
        follow_redirects=False,
    )
    assert replay.status_code == 302
    assert replay.headers["location"] == "https://app.example.test/login?google_error=state_invalid"

    # 3. Google token encryption round-trip + legacy plaintext compatibility
    with app.app_context():
        enc = oauth_service.encrypt_google_token("ya29.plaintext-token")
        assert enc is not None and enc.startswith("enc:v1:")
        assert "ya29.plaintext-token" not in enc
        assert oauth_service.decrypt_google_token(enc) == "ya29.plaintext-token"
        assert oauth_service.decrypt_google_token("legacy-unencrypted-token") == "legacy-unencrypted-token"
