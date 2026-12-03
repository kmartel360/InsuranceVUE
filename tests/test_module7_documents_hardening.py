"""Module 7 regression tests: document security, RBAC, COI integrity, PDF hardening, and Ontario domain logic."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DictionaryObject, NameObject

import models
from app.schemas.policy_rewrite_documents import (
    RewriteCertificateDeliverRequest,
    RewritePolicyMergeDocumentsRequest,
)
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_documents import service
from app.services.policy.rewrite_documents.commercial_liability_cert import (
    build_commercial_liability_cert_payload,
)
from app.services.policy.rewrite_documents.context import build_document_context
from app.services.policy.rewrite_documents.home_quote_proposal import (
    ONTARIO_PST_RATE,
    ONTARIO_RST_RATE,
    normalize_home_proposal_payload,
    render_home_quote_proposal,
)
from app.services.policy.rewrite_documents.mapping import transform_value
from app.services.policy.rewrite_documents.policy_change_letter import (
    _analyze_commercial_change,
    _analyze_home_change,
    render_policy_change_letter_pdf,
)
from app.utils.documents.document_ops import import_untracked_files
from app.utils.documents.document_service import DocumentService
from tests.auth_support import established_session_headers
from tests.test_commercial_liability_cert import _sample_context
from tests.test_home_quote_proposal import _sample_homeowner_snapshot
from tests.test_policy_change_letter_pdf import _base_payload
from tests.test_policy_rewrite_certificates import _seed_commercial_policy_with_holder
from tests.test_policy_rewrite_documents import _upload, backend  # noqa: F401


def _minimal_pdf_bytes(*, with_javascript: bool = False) -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    if with_javascript:
        writer._root_object[NameObject("/OpenAction")] = DictionaryObject(
            {
                NameObject("/S"): NameObject("/JavaScript"),
                NameObject("/JS"): NameObject("/alert"),
            }
        )
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _minimal_docx_bytes(*, external_rel: bool = False) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types/>')
        zf.writestr("word/document.xml", '<?xml version="1.0"?><w:document/>')
        if external_rel:
            zf.writestr(
                "word/_rels/document.xml.rels",
                '<?xml version="1.0"?><Relationships><Relationship Id="rId1" Target="http://evil.invalid/x" TargetMode="External"/></Relationships>',
            )
    return buf.getvalue()


def test_import_untracked_files_rejects_traversal_and_disallowed_extensions(tmp_path, monkeypatch):
    monkeypatch.setattr(DocumentService, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(DocumentService, "BASE_UPLOAD_DIR", tmp_path / "docs" / "clientdocuments")
    monkeypatch.setattr(
        DocumentService,
        "_get_upload_dir",
        classmethod(lambda cls: tmp_path / "docs" / "clientdocuments"),
    )
    allowed_dir = tmp_path / "docs" / "clientdocuments" / "Client_100" / "POL-1"
    allowed_dir.mkdir(parents=True)
    bad_exe = allowed_dir / "payload.exe"
    bad_exe.write_bytes(b"MZ")
    bad_html = allowed_dir / "xss.html"
    bad_html.write_bytes(b"<script>alert(1)</script>")

    class _StubSession:
        def execute(self, *_a, **_k):
            return SimpleNamespace(scalars=lambda: SimpleNamespace(first=lambda: None))

        def get(self, *_a, **_k):
            return SimpleNamespace(id=1, is_active=True, category_type="client_document")

        def add(self, *_a, **_k):
            raise AssertionError("Should not add invalid files")

    items = [
        SimpleNamespace(
            file_path="docs/clientdocuments/Client_100/POL-1/payload.exe",
            filename="payload.exe",
            document_category_id=1,
            notes=None,
        ),
        SimpleNamespace(
            file_path="docs/clientdocuments/Client_100/POL-1/xss.html",
            filename="xss.html",
            document_category_id=1,
            notes=None,
        ),
        SimpleNamespace(
            file_path="docs/clientdocuments/Client_100/POL-1/../../escape.pdf",
            filename="../escape.pdf",
            document_category_id=1,
            notes=None,
        ),
    ]
    imported, errors = import_untracked_files(
        _StubSession(),  # type: ignore[arg-type]
        customer_code="100",
        allowed_dirs=[allowed_dir],
        files=items,
        actor_label="tester",
    )
    assert imported == []
    assert len(errors) == 3


def test_move_document_files_rejects_basename_traversal(tmp_path, monkeypatch):
    monkeypatch.setattr(DocumentService, "PROJECT_ROOT", tmp_path)
    src_dir = tmp_path / "src"
    dest_dir = tmp_path / "dest"
    src_dir.mkdir()
    dest_dir.mkdir()
    src_file = src_dir / "legit.pdf"
    src_file.write_bytes(b"%PDF-1.4")

    doc = SimpleNamespace(
        file_path=str(src_file.relative_to(tmp_path)),
        stored_filename="../../escape.pdf",
        filename="legit.pdf",
        pdf_version_path=None,
        pdf_version_filename=None,
    )
    DocumentService._move_document_files(doc, dest_dir)
    # Traversal components are stripped so file lands strictly inside dest_dir.
    moved_path = DocumentService.resolve_stored_path(doc.file_path)
    assert DocumentService.path_is_under(moved_path, dest_dir)
    assert moved_path.parent.resolve() == dest_dir.resolve()
    assert moved_path.is_file()


def test_commission_basis_excluded_from_document_context_and_endpoint(backend, admin_headers):
    context = build_document_context(backend.quote, backend.revision)
    assert "commission_basis" not in context["data"]

    resp = backend.client.get(
        backend.path + "/document-fields",
        query_string={"revision_id": backend.revision.id},
        headers=admin_headers,
    )
    assert resp.status_code == 200, resp.json
    paths = {field["path"] for field in resp.json["data"]["fields"]}
    assert not any(path.startswith("commission_basis") for path in paths)


def test_templates_manage_role_can_manage_templates_while_read_only_is_denied(
    backend, db, make_user, admin_headers,
):
    uploaded = _upload(backend, admin_headers)
    assert uploaded.status_code == 201, uploaded.json
    template_id = uploaded.json["data"]["id"]

    # Non-admin user with templates.manage role (Decision A3)
    role = models.Role(
        name="template_manager_test",
        description="Template manager",
        permissions=["templates.manage"],
    )
    db.session.add(role)
    db.session.flush()

    manager = make_user(email="tmpl-mgr@example.test", is_admin=False)
    manager.roles.append(role)
    readonly_user = make_user(email="tmpl-ro@example.test", is_admin=False)
    db.session.commit()

    mgr_headers = established_session_headers(manager)
    ro_headers = established_session_headers(readonly_user)

    assert backend.client.get("/api/policy-rewrite/document-templates", headers=mgr_headers).status_code == 200
    assert backend.client.get(
        f"/api/policy-rewrite/document-templates/{template_id}", headers=mgr_headers
    ).status_code == 200
    assert backend.client.put(
        f"/api/policy-rewrite/document-templates/{template_id}",
        json={"name": "Updated by Template Manager"},
        headers=mgr_headers,
    ).status_code == 200

    assert backend.client.put(
        f"/api/policy-rewrite/document-templates/{template_id}",
        json={"name": "Should Fail"},
        headers=ro_headers,
    ).status_code == 403


def test_coi_deliver_requires_documents_generate_and_logs_draft_exported(
    compat_asgi_client, db, make_user, tmp_path, monkeypatch,
):
    monkeypatch.setattr(DocumentService, "BASE_UPLOAD_DIR", tmp_path / "docs" / "clientdocuments")
    monkeypatch.setattr(
        DocumentService,
        "_get_upload_dir",
        classmethod(lambda cls: tmp_path / "docs" / "clientdocuments"),
    )

    account, quote, writer, holder_a, _holder_b, admin_headers = _seed_commercial_policy_with_holder(
        db, make_user
    )

    # Create a COI first
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes/{quote.id}"
    created = compat_asgi_client.post(
        f"{base}/commercial-liability-certificate",
        json={
            "saved_quote": True,
            "version": quote.version,
            "certificate_holder_id": holder_a.id,
        },
        headers=admin_headers,
    )
    assert created.status_code == 201, created.json
    cert_id = created.json["data"]["certificate"]["id"]

    # Non-admin user without documents.generate is denied on deliver (Decision A2)
    ro_role = models.Role(
        name="coi_readonly_test",
        description="Read-only test role",
        permissions=["clients.read", "documents.read"],
    )
    db.session.add(ro_role)
    db.session.flush()
    ro_user = make_user(
        email="coi-ro@example.test",
        branch_id=account.branch_id,
        brokerage_id=account.brokerage_id,
        is_admin=False,
    )
    ro_user.roles = [ro_role]
    db.session.commit()
    ro_headers = established_session_headers(ro_user)
    denied = compat_asgi_client.post(
        f"{base}/certificates/{cert_id}/deliver",
        json={"method": "outlook_eml", "to_email": "holder@example.test"},
        headers=ro_headers,
    )
    assert denied.status_code == 403

    # Delivering via outlook_eml succeeds for authorized user and records draft_exported
    delivered = compat_asgi_client.post(
        f"{base}/certificates/{cert_id}/deliver",
        json={"method": "outlook_eml", "to_email": "holder@example.test"},
        headers=admin_headers,
    )
    assert delivered.status_code == 200
    log = models.EmailLog.query.filter_by(to_email="holder@example.test").order_by(models.EmailLog.id.desc()).first()
    assert log is not None
    assert log.status == "draft_exported"


def test_coi_deliver_schema_rejects_crlf_and_invalid_cc_emails():
    with pytest.raises(ValidationError):
        RewriteCertificateDeliverRequest(
            method="outlook_eml",
            to_email="ok@example.test\r\nBcc: evil@example.test",
        )
    with pytest.raises(ValidationError):
        RewriteCertificateDeliverRequest(
            method="outlook_eml",
            to_email="ok@example.test",
            subject="Subject\nInjected: header",
        )
    with pytest.raises(ValidationError):
        RewriteCertificateDeliverRequest(
            method="outlook_eml",
            to_email="ok@example.test",
            cc_emails=["not-an-email"],
        )


def test_coi_asset_has_no_embedded_signature_and_respects_included_false():
    asset = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "services"
        / "policy"
        / "rewrite_documents"
        / "assets"
        / "commercial_liability.pdf"
    )
    reader = PdfReader(str(asset))
    assert len(reader.pages) == 1
    assert len(reader.pages[0].images) == 0

    ctx = _sample_context()
    ctx["data"]["contract"]["liability"]["coverages"]["each_occurrence"]["included"] = False
    ctx["data"]["contract"]["liability"]["auto_insurance"]["included"] = False
    ctx["data"]["contract"]["liability"]["excess_insurance"] = {
        "included": False,
        "insurer": "Should Not Appear",
        "policy_number": "EX-999",
        "coverages": {"each_occurrence": {"included": True, "limit": 5000000}},
    }
    fields = build_commercial_liability_cert_payload(
        ctx,
        certificate_holder={"name": "City of Toronto"},
    )
    assert fields.get("liability_coverages_each_occurrence_limit") in (None, "")
    assert fields.get("liability_auto_insurance_policy_number") in (None, "")
    assert not fields.get("liability_excess_insurance_included")
    assert fields.get("liability_excess_insurance_policy_number") in (None, "")


def test_commercial_and_home_v2_change_letter_diffs_and_draft_banner():
    # Commercial coded non_location_coverages + liability diff
    before_comm = {
        "commercial_schema_version": 1,
        "locations": [
            {
                "location_id": "loc-1",
                "address": {"address1": "10 Main St", "city": "Milton", "province": "ON"},
                "information": {},
                "coverages": {},
            }
        ],
        "non_location_coverages": {
            "multi_peril": {"transit": {"included": True, "limit": 25000, "deductible": 1000}},
            "crime": {"form_a": {"included": False}},
        },
        "liability": {
            "description_of_operations": "Electrical work",
            "options": {"cross_liability": False},
            "coverages": {"each_occurrence": {"included": True, "limit": 2000000, "deductible": 1000}},
        },
    }
    after_comm = {
        "commercial_schema_version": 1,
        "locations": [
            {
                "location_id": "loc-1",
                "address": {"address1": "20 Oak Ave", "city": "Milton", "province": "ON"},
                "information": {},
                "coverages": {},
            }
        ],
        "non_location_coverages": {
            "multi_peril": {"transit": {"included": True, "limit": 50000, "deductible": 1000}},
            "crime": {"form_a": {"included": True, "limit": 10000}},
        },
        "liability": {
            "description_of_operations": "Electrical & HVAC contracting",
            "options": {"cross_liability": True},
            "coverages": {"each_occurrence": {"included": True, "limit": 5000000, "deductible": 1000}},
        },
    }
    comm_analysis = _analyze_commercial_change(before_comm, after_comm)
    joined_comm = " ".join(" ".join(str(x) for x in row) for row in comm_analysis["diff_rows"])
    assert "Transit" in joined_comm or "transit" in joined_comm.lower()
    assert "5,000,000" in joined_comm
    assert "20 Oak Ave" in joined_comm

    # Home v2 coverages & mortgages human-readable diff (no raw dict repr)
    before_home = {
        "home_schema_version": 2,
        "locations": [
            {
                "location_id": "home-1",
                "address": {"street": "12 Elm St", "city": "Milton"},
                "coverages": [{"code": "building", "status": "included", "limit_amount": 500000}],
                "mortgages": [{"rank": 1, "name": "RBC Royal Bank"}],
            }
        ],
    }
    after_home = {
        "home_schema_version": 2,
        "locations": [
            {
                "location_id": "home-1",
                "address": {"street": "12 Elm St", "city": "Milton"},
                "coverages": [{"code": "building", "status": "included", "limit_amount": 650000}],
                "mortgages": [{"rank": 1, "name": "TD Canada Trust"}],
            }
        ],
    }
    home_analysis = _analyze_home_change(before_home, after_home)
    joined_home = " ".join(" ".join(str(x) for x in row) for row in home_analysis["diff_rows"])
    assert "650,000" in joined_home
    assert "TD Canada Trust" in joined_home
    assert "{'code'" not in joined_home

    # Draft change letter renders DRAFT banner
    payload = _base_payload(
        contract_type="home",
        subtitle="Home Policy Change Request",
        analysis=home_analysis,
        line_of_business="Homeowners (ON)",
    )
    payload["is_draft"] = True
    pdf_buf = render_policy_change_letter_pdf(payload)
    text = "\n".join((p.extract_text() or "") for p in PdfReader(pdf_buf).pages)
    assert "DRAFT" in text
    assert "NOT YET ISSUED" in text


def test_template_upload_rejects_external_docx_rels_and_javascript_pdf(backend, admin_headers):
    bad_docx = _upload(
        backend,
        admin_headers,
        file=(io.BytesIO(_minimal_docx_bytes(external_rel=True)), "external.docx"),
    )
    assert bad_docx.status_code == 422
    assert "external" in bad_docx.json["message"].lower()

    bad_pdf = _upload(
        backend,
        admin_headers,
        file=(io.BytesIO(_minimal_pdf_bytes(with_javascript=True)), "js.pdf"),
    )
    assert bad_pdf.status_code == 422
    assert "javascript" in bad_pdf.json["message"].lower()


def test_mapping_handles_iso_datetimes_and_guards_huge_decimal_exponents():
    assert transform_value("2026-07-15T14:30:00Z", {"format": "date"}, "d") == "2026-07-15"
    assert transform_value("2026-07-15T14:30:00Z", {"format": "year"}, "y") == "2026"
    assert transform_value("2026-07-15 09:00:00", {"format": "month"}, "m") == "07"
    assert transform_value("2026-07-15 09:00:00", {"format": "day"}, "d") == "15"

    with pytest.raises(PolicyRewriteQuoteError, match="bounds"):
        transform_value("1e100000", {"format": "currency"}, "amt")


def test_merge_schema_rejects_duplicate_document_ids():
    with pytest.raises(ValidationError):
        RewritePolicyMergeDocumentsRequest(document_ids=[1, 1], output_filename="dup.pdf")


def test_home_quote_proposal_uses_ontario_pst_label():
    assert ONTARIO_PST_RATE == ONTARIO_RST_RATE
    payload = normalize_home_proposal_payload(
        quote_id=2001,
        customer_code="100100",
        policy_number="HOME-PST-1",
        prepared_date="2026-11-25",
        snapshot=_sample_homeowner_snapshot(),
    )
    pdf_stream = render_home_quote_proposal(payload)
    text = "\n".join((p.extract_text() or "") for p in PdfReader(pdf_stream).pages)
    assert "PST" in text
    assert "RST" not in text
