"""Fast unit tests for policy-scoped document scan, import, merge, and client directory matching."""

from __future__ import annotations

import io
from types import SimpleNamespace

from pypdf import PdfReader, PdfWriter

from app.routers import documents as documents_router
from app.routers import policy_rewrite_documents as policy_docs_router
from app.schemas.policy_rewrite_documents import (
    RewritePolicyDocumentImportRequest,
    RewritePolicyImportFileItemRequest,
    RewritePolicyMergeDocumentsRequest,
)
from app.utils.documents.document_service import DocumentService


def _make_pdf_bytes(pages: int = 1) -> bytes:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


class _FakeResult:
    def __init__(self, rows):
        self._rows = list(rows)

    def scalars(self):
        return self

    def all(self):
        return list(self._rows)

    def first(self):
        return self._rows[0] if self._rows else None

    def scalar_one_or_none(self):
        return self._rows[0] if self._rows else None


class _FakeSession:
    def __init__(self, *, account, quote, category, existing_docs=None):
        self._account = account
        self._quote = quote
        self._category = category
        self._docs = list(existing_docs or [])
        self._next_id = max((d.id for d in self._docs), default=0) + 1
        self.committed = False

    def get(self, model, pk):
        name = getattr(model, "__name__", "")
        if name == "Account" and pk == self._account.customer_code:
            return self._account
        if name == "DocumentCategory" and pk == self._category.id:
            return self._category
        if name == "Document":
            for d in self._docs:
                if d.id == pk:
                    return d
        return None

    def execute(self, stmt):
        sql = str(stmt)
        if "policy_rewrite_quotes" in sql:
            return _FakeResult([self._quote])
        if "documents" in sql:
            # Handle duplicate-path check vs list all tracked docs
            if "WHERE documents.file_path" in sql:
                return _FakeResult([])
            return _FakeResult(self._docs)
        if "document_categories" in sql:
            return _FakeResult([self._category])
        return _FakeResult([])

    def add(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = self._next_id
            self._next_id += 1
        if not hasattr(obj, "to_dict"):
            obj.to_dict = lambda: {
                "id": obj.id,
                "filename": obj.filename,
                "file_path": obj.file_path,
                "file_size": obj.file_size,
                "mime_type": obj.mime_type,
                "policy_rewrite_quote_id": obj.policy_rewrite_quote_id,
                "document_category_id": obj.document_category_id,
                "notes": obj.notes,
            }
        self._docs.append(obj)

    def flush(self):
        return None

    def commit(self):
        self.committed = True

    def rollback(self):
        return None


def test_policy_scan_import_and_merge_stay_strictly_within_policy_directory(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(DocumentService, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(DocumentService, "BASE_UPLOAD_DIR", tmp_path / "docs" / "clientdocuments")
    monkeypatch.setattr(DocumentService, "_get_upload_dir", classmethod(lambda cls: tmp_path / "docs" / "clientdocuments"))
    monkeypatch.setattr(documents_router, "_PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(policy_docs_router, "account_in_scope", lambda _u, _a: True)
    monkeypatch.setattr(policy_docs_router, "create_audit_log", lambda *a, **k: None)

    account = SimpleNamespace(customer_code="020908", name="Eclipse Roofing Ltd.")
    quote = SimpleNamespace(id=1270, client_customer_code="020908", policy_number="10019002")
    category = SimpleNamespace(id=5, name="Policy Documents")
    actor = SimpleNamespace(id=1, email="broker@example.com", username="broker")

    # Canonical client dir check includes {SanitizedName}_{customer_code}
    client_dirs = documents_router._candidate_client_dirs("020908", "Eclipse Roofing Ltd.")
    assert any(d.name == "Eclipse_Roofing_Ltd_020908" for d in client_dirs)

    # Create files in this policy's folder, general folder, and another policy's folder
    policy_dir = DocumentService.build_client_directory_path(
        client_customer_code="020908",
        client_name="Eclipse Roofing Ltd.",
        policy_number="10019002",
    )
    policy_dir.mkdir(parents=True, exist_ok=True)
    general_dir = policy_dir.parent / "general"
    general_dir.mkdir(parents=True, exist_ok=True)
    other_policy_dir = policy_dir.parent / "99999999"
    other_policy_dir.mkdir(parents=True, exist_ok=True)

    pdf1 = policy_dir / "signed_app.pdf"
    pdf2 = policy_dir / "endorsement.pdf"
    pdf1.write_bytes(_make_pdf_bytes(1))
    pdf2.write_bytes(_make_pdf_bytes(2))
    (policy_dir / ".DS_Store").write_bytes(b"ignore")
    (general_dir / "general_only.pdf").write_bytes(_make_pdf_bytes(1))
    (other_policy_dir / "other_policy.pdf").write_bytes(_make_pdf_bytes(1))

    session = _FakeSession(account=account, quote=quote, category=category)

    # 1. Scan finds ONLY untracked files inside this policy's directory
    scan_res = policy_docs_router.scan_policy_documents_route(
        customer_code="020908",
        quote_id=1270,
        user=actor,
        session=session,
    )
    assert scan_res["success"] is True
    assert scan_res["data"]["directory"] == "Eclipse_Roofing_Ltd_020908/10019002"
    assert scan_res["data"]["count"] == 2
    found_names = [f["filename"] for f in scan_res["data"]["files"]]
    assert found_names == ["endorsement.pdf", "signed_app.pdf"]

    # 2. Import rejects path traversal into general/ or another policy's folder
    bad_req = RewritePolicyDocumentImportRequest(
        files=[
            RewritePolicyImportFileItemRequest(
                file_path="docs/clientdocuments/Eclipse_Roofing_Ltd_020908/general/general_only.pdf",
                filename="general_only.pdf",
                document_category_id=5,
            )
        ]
    )
    bad_resp = policy_docs_router.import_policy_documents_route(
        customer_code="020908",
        quote_id=1270,
        payload=bad_req,
        actor=actor,
        session=session,
    )
    assert bad_resp.status_code == 400

    # 3. Valid import attaches documents to policy_rewrite_quote_id = 1270
    good_req = RewritePolicyDocumentImportRequest(
        files=[
            RewritePolicyImportFileItemRequest(
                file_path=f["file_path"],
                filename=f["filename"],
                document_category_id=5,
                mime_type=f["mime_type"],
            )
            for f in scan_res["data"]["files"]
        ]
    )
    good_res = policy_docs_router.import_policy_documents_route(
        customer_code="020908",
        quote_id=1270,
        payload=good_req,
        actor=actor,
        session=session,
    )
    assert good_res["success"] is True
    assert good_res["data"]["imported_count"] == 2
    imported_ids = [d["id"] for d in good_res["data"]["documents"]]
    assert all(d["policy_rewrite_quote_id"] == 1270 for d in good_res["data"]["documents"])

    # Re-scanning now returns 0 untracked files
    rescan = policy_docs_router.scan_policy_documents_route(
        customer_code="020908",
        quote_id=1270,
        user=actor,
        session=session,
    )
    assert rescan["data"]["count"] == 0

    # 4. Merge combines both imported policy PDFs into a 3-page PDF on the same policy
    merge_req = RewritePolicyMergeDocumentsRequest(
        document_ids=imported_ids,
        output_filename="Combined_Package",
        category_id=5,
        notes="Renewal packet",
    )
    merge_res = policy_docs_router.merge_policy_documents_route(
        customer_code="020908",
        quote_id=1270,
        payload=merge_req,
        actor=actor,
        session=session,
    )
    assert merge_res["success"] is True
    merged_doc = merge_res["data"]["document"]
    assert merged_doc["filename"] == "Combined_Package.pdf"
    assert merged_doc["policy_rewrite_quote_id"] == 1270
    merged_file = tmp_path / merged_doc["file_path"]
    assert merged_file.is_file()
    assert len(PdfReader(str(merged_file)).pages) == 3
