"""Track C — Slice C3 integration tests for FastAPI Documents, Categories & Business Receipts router."""

from __future__ import annotations

import io
from pathlib import Path

from pypdf import PdfWriter

import models
from app.routers import documents as documents_router_mod
from app.utils.documents.document_service import DocumentService
from tests.auth_support import established_session_headers
from tests.factories import make_account, make_branch, make_brokerage


def _sample_pdf_bytes() -> bytes:
    buf = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(buf)
    return buf.getvalue()


def _setup_temp_storage(monkeypatch, tmp_path: Path) -> Path:
    monkeypatch.setattr(DocumentService, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(documents_router_mod, "_PROJECT_ROOT", tmp_path)
    return tmp_path


def test_slice_c3_legacy_flask_routes_are_unregistered(app):
    rules = {rule.rule for rule in app.url_map.iter_rules()}
    assert "/api/documents" not in rules
    assert "/api/documents/merge" not in rules
    assert "/api/document-categories" not in rules
    assert "/api/business/documents" not in rules
    assert "/api/business/tax-summary" not in rules
    assert "/api/business/tax-export-data" not in rules
    assert "/api/accounts/<customer_code>/documents" not in rules


def test_document_categories_rbac_crud_reorder_and_conflict(
    asgi_client, db, make_user, admin_headers,
):
    brokerage = make_brokerage(db)
    branch = make_branch(db, brokerage=brokerage)
    broker = make_user(
        email="cat-broker@example.com",
        brokerage_id=brokerage.id,
        branch_id=branch.id,
    )
    broker_headers = established_session_headers(broker)

    # Admin creates a category
    created = asgi_client.post(
        "/api/document-categories",
        headers=admin_headers,
        json={"name": "Policy Binder", "description": "Binders", "category_type": "client_document"},
    )
    assert created.status_code == 201, created.json()
    cat_id = created.json()["category"]["id"]

    # Duplicate name returns 409
    dup = asgi_client.post(
        "/api/document-categories",
        headers=admin_headers,
        json={"name": "Policy Binder"},
    )
    assert dup.status_code == 409

    # Regular broker can list categories, but cannot mutate/reorder/toggle/delete them (needs templates.manage)
    listed = asgi_client.get("/api/document-categories", headers=broker_headers)
    assert listed.status_code == 200
    assert any(c["id"] == cat_id for c in listed.json()["data"])

    assert (
        asgi_client.post(
            "/api/document-categories", headers=broker_headers, json={"name": "Blocked"}
        ).status_code
        == 403
    )
    assert (
        asgi_client.put(
            f"/api/document-categories/{cat_id}", headers=broker_headers, json={"name": "Hacked"}
        ).status_code
        == 403
    )
    assert (
        asgi_client.post(
            f"/api/document-categories/{cat_id}/toggle-active", headers=broker_headers
        ).status_code
        == 403
    )
    assert (
        asgi_client.post(
            "/api/document-categories/reorder",
            headers=broker_headers,
            json={"categories": [{"id": cat_id, "sort_order": 5}]},
        ).status_code
        == 403
    )
    assert (
        asgi_client.delete(f"/api/document-categories/{cat_id}", headers=broker_headers).status_code
        == 403
    )

    # Admin can update, toggle, reorder, and delete unused category
    upd = asgi_client.put(
        f"/api/document-categories/{cat_id}",
        headers=admin_headers,
        json={"description": "Updated binders"},
    )
    assert upd.status_code == 200
    assert upd.json()["category"]["description"] == "Updated binders"

    tog = asgi_client.post(
        f"/api/document-categories/{cat_id}/toggle-active", headers=admin_headers
    )
    assert tog.status_code == 200
    assert tog.json()["category"]["is_active"] is False

    reord = asgi_client.post(
        "/api/document-categories/reorder",
        headers=admin_headers,
        json={"categories": [{"id": cat_id, "sort_order": 9}]},
    )
    assert reord.status_code == 200
    assert reord.json()["updated_count"] == 1

    deleted = asgi_client.delete(f"/api/document-categories/{cat_id}", headers=admin_headers)
    assert deleted.status_code == 200
    assert (
        models.AuditLog.query.filter_by(
            operation="delete", entity_type="document_category", entity_id=str(cat_id)
        ).first()
        is not None
    )


def test_client_documents_upload_scope_rbac_merge_import_traversal_and_delete(
    asgi_client, db, make_user, tmp_path, monkeypatch,
):
    _setup_temp_storage(monkeypatch, tmp_path)
    brokerage = make_brokerage(db)
    branch_a = make_branch(db, brokerage=brokerage, name="Branch A")
    branch_b = make_branch(db, brokerage=brokerage, name="Branch B")

    broker_a = make_user(
        email="doc-a@example.com",
        brokerage_id=brokerage.id,
        branch_id=branch_a.id,
        user_level="agent",
    )
    broker_b = make_user(
        email="doc-b@example.com",
        brokerage_id=brokerage.id,
        branch_id=branch_b.id,
        user_level="agent",
    )
    ro_role = models.Role(
        name="ro_docs_c3", description="Read-only docs", permissions=["documents.read"]
    )
    db.session.add(ro_role)
    db.session.flush()
    viewer_a = make_user(
        email="doc-viewer@example.com",
        brokerage_id=brokerage.id,
        branch_id=branch_a.id,
        user_level="agent",
    )
    viewer_a.roles.append(ro_role)

    category = models.DocumentCategory(
        name="General Docs C3",
        description="General",
        category_type="client_document",
        is_active=True,
        sort_order=1,
    )
    db.session.add(category)
    db.session.commit()

    acct_a = make_account(db, brokerage_id=brokerage.id, branch_id=branch_a.id, name="Alpha Co")
    headers_a = established_session_headers(broker_a)
    headers_b = established_session_headers(broker_b)
    headers_ro = established_session_headers(viewer_a)

    pdf_bytes = _sample_pdf_bytes()

    # Upload 2 PDFs as broker A
    up1 = asgi_client.post(
        f"/api/accounts/{acct_a.customer_code}/documents",
        headers=headers_a,
        files={"file": ("binder1.pdf", pdf_bytes, "application/pdf")},
        data={"document_category_id": str(category.id), "notes": "First PDF"},
    )
    assert up1.status_code == 201, up1.json()
    doc1 = up1.json()["document"]
    assert doc1["uploaded_by"] == "doc-a@example.com"
    doc1_id = doc1["id"]

    up2 = asgi_client.post(
        f"/api/accounts/{acct_a.customer_code}/documents",
        headers=headers_a,
        files={"file": ("binder2.pdf", pdf_bytes, "application/pdf")},
        data={"document_category_id": str(category.id), "notes": "Second PDF"},
    )
    assert up2.status_code == 201, up2.json()
    doc2_id = up2.json()["document"]["id"]

    # Audit log & activity created and committed
    assert (
        models.AuditLog.query.filter_by(
            operation="upload", entity_type="document", entity_id=str(doc1_id)
        ).first()
        is not None
    )
    assert (
        models.ClientActivity.query.filter_by(
            related_document_id=doc1_id, activity_type="document_uploaded"
        ).first()
        is not None
    )

    # View & download headers
    dl = asgi_client.get(f"/api/documents/{doc1_id}/download", headers=headers_a)
    assert dl.status_code == 200
    assert dl.headers["x-content-type-options"] == "nosniff"
    assert "no-store" in dl.headers["cache-control"]
    assert dl.content.startswith(b"%PDF")

    view = asgi_client.get(f"/api/documents/{doc1_id}/view", headers=headers_a)
    assert view.status_code == 200
    assert "inline" in view.headers["content-disposition"]

    # Branch B broker cannot see, view, download, update, reassign, delete, or merge Branch A's docs
    assert asgi_client.get("/api/documents", headers=headers_b).json()["total"] == 0
    assert (
        asgi_client.get(
            f"/api/accounts/{acct_a.customer_code}/documents", headers=headers_b
        ).status_code
        == 404
    )
    assert asgi_client.get(f"/api/documents/{doc1_id}", headers=headers_b).status_code == 404
    assert asgi_client.get(f"/api/documents/{doc1_id}/view", headers=headers_b).status_code == 404
    assert (
        asgi_client.get(f"/api/documents/{doc1_id}/download", headers=headers_b).status_code == 404
    )
    assert (
        asgi_client.put(
            f"/api/documents/{doc1_id}", headers=headers_b, json={"notes": "evil"}
        ).status_code
        == 404
    )
    assert asgi_client.delete(f"/api/documents/{doc1_id}", headers=headers_b).status_code == 404

    # Read-only viewer in Branch A can view/download, but gets 403 on upload/update/delete
    assert asgi_client.get(f"/api/documents/{doc1_id}", headers=headers_ro).status_code == 200
    assert (
        asgi_client.put(
            f"/api/documents/{doc1_id}", headers=headers_ro, json={"notes": "blocked"}
        ).status_code
        == 403
    )
    assert asgi_client.delete(f"/api/documents/{doc1_id}", headers=headers_ro).status_code == 403

    # Merge two PDFs
    merged = asgi_client.post(
        "/api/documents/merge",
        headers=headers_a,
        json={
            "document_ids": [doc1_id, doc2_id],
            "client_customer_code": acct_a.customer_code,
            "output_filename": "Combined_Binders.pdf",
            "category_id": category.id,
        },
    )
    assert merged.status_code == 201, merged.json()
    merged_id = merged.json()["document"]["id"]
    assert (
        models.AuditLog.query.filter_by(
            operation="merge_documents", entity_type="document", entity_id=str(merged_id)
        ).first()
        is not None
    )

    # Path traversal blocked on import
    secret_file = tmp_path / "secret.pdf"
    secret_file.write_bytes(pdf_bytes)
    bad_import = asgi_client.post(
        f"/api/accounts/{acct_a.customer_code}/documents/import",
        headers=headers_a,
        json={
            "files": [
                {
                    "file_path": "secret.pdf",
                    "filename": "secret.pdf",
                    "document_category_id": category.id,
                }
            ]
        },
    )
    assert bad_import.status_code == 400
    assert bad_import.json()["imported"] == 0
    assert "outside client directory" in bad_import.json()["errors"][0].lower()

    # Valid untracked file inside client's own directory is found by scan and imported cleanly
    client_general_dir = (
        tmp_path
        / "docs"
        / "clientdocuments"
        / f"{acct_a.customer_code}_{DocumentService.sanitize_client_name(acct_a.name)}"
        / "general"
    )
    client_general_dir.mkdir(parents=True, exist_ok=True)
    untracked = client_general_dir / "manual_drop.pdf"
    untracked.write_bytes(pdf_bytes)

    scan = asgi_client.get(
        f"/api/accounts/{acct_a.customer_code}/documents/scan", headers=headers_a
    )
    assert scan.status_code == 200
    assert scan.json()["count"] == 1
    scanned_path = scan.json()["files"][0]["file_path"]

    good_import = asgi_client.post(
        f"/api/accounts/{acct_a.customer_code}/documents/import",
        headers=headers_a,
        json={
            "files": [
                {
                    "file_path": scanned_path,
                    "filename": "manual_drop.pdf",
                    "document_category_id": category.id,
                }
            ]
        },
    )
    assert good_import.status_code == 200, good_import.json()
    assert good_import.json()["imported"] == 1
    assert good_import.json()["imported_count"] == 1

    # Delete removes doc + commits AuditLog
    deleted = asgi_client.delete(f"/api/documents/{doc1_id}", headers=headers_a)
    assert deleted.status_code == 200
    assert (
        models.AuditLog.query.filter_by(
            operation="delete", entity_type="document", entity_id=str(doc1_id)
        ).first()
        is not None
    )


def test_business_tax_documents_are_owner_isolated_and_summarized(
    asgi_client, db, make_user, tmp_path, monkeypatch,
):
    _setup_temp_storage(monkeypatch, tmp_path)
    brokerage = make_brokerage(db)
    branch = make_branch(db, brokerage=brokerage)
    owner = make_user(
        email="tax-owner@example.com", brokerage_id=brokerage.id, branch_id=branch.id
    )
    other = make_user(
        email="tax-other@example.com", brokerage_id=brokerage.id, branch_id=branch.id
    )

    doc_cat = models.DocumentCategory(
        name="Tax Receipt C3",
        category_type="tax_document",
        is_active=True,
        sort_order=1,
    )
    tax_cat = models.TaxCategory(
        value="office_supplies_c3",
        label="Office Supplies",
        category_group="operating",
    )
    db.session.add_all([doc_cat, tax_cat])
    db.session.commit()

    owner_headers = established_session_headers(owner)
    other_headers = established_session_headers(other)
    pdf_bytes = _sample_pdf_bytes()

    up = asgi_client.post(
        "/api/business/documents",
        headers=owner_headers,
        files={"file": ("staples.pdf", pdf_bytes, "application/pdf")},
        data={
            "document_category_id": str(doc_cat.id),
            "tax_category_id": str(tax_cat.id),
            "expense_date": "2026-03-15",
            "expense_amount": "84.50",
            "notes": "Printer paper",
        },
    )
    assert up.status_code == 201, up.json()
    receipt_id = up.json()["document"]["id"]

    # Owner sees it in /business/documents, /tax-summary, and /tax-export-data — NOT in /api/documents
    assert asgi_client.get("/api/documents", headers=owner_headers).json()["total"] == 0
    biz_list = asgi_client.get("/api/business/documents?tax_year=2026", headers=owner_headers)
    assert biz_list.status_code == 200
    assert biz_list.json()["total"] == 1

    summary = asgi_client.get("/api/business/tax-summary?tax_year=2026", headers=owner_headers)
    assert summary.status_code == 200
    assert summary.json()["grand_total"] == 84.5
    assert summary.json()["total_receipts"] == 1

    export_data = asgi_client.get(
        "/api/business/tax-export-data?tax_year=2026", headers=owner_headers
    )
    assert export_data.status_code == 200
    assert export_data.json()["grand_total"] == 84.5
    assert export_data.json()["total_items"] == 1

    # Another broker in the SAME branch CANNOT view, download, or delete owner's personal receipt
    assert asgi_client.get(f"/api/documents/{receipt_id}", headers=other_headers).status_code == 404
    assert (
        asgi_client.get(f"/api/documents/{receipt_id}/download", headers=other_headers).status_code
        == 404
    )
    assert (
        asgi_client.delete(f"/api/documents/{receipt_id}", headers=other_headers).status_code == 404
    )

    # Owner can download and delete their own receipt
    assert (
        asgi_client.get(f"/api/documents/{receipt_id}/download", headers=owner_headers).status_code
        == 200
    )
    assert (
        asgi_client.delete(f"/api/documents/{receipt_id}", headers=owner_headers).status_code == 200
    )
