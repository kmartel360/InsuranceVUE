"""End-to-end tests for consolidated document storage, eager folder creation,
auto-rename/merge DB path sync, and upload/reassign/merge/delete lifecycle."""

from __future__ import annotations

import io
from datetime import date

from pypdf import PdfReader, PdfWriter

import models
from app.routers import documents as documents_router_mod
from app.utils.documents.document_service import DocumentService
from app.utils.documents.file_storage import FileStorageService
from tests.factories import make_account, make_member, make_rewrite_quote


def _make_pdf_bytes(pages: int = 1) -> bytes:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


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


def test_eager_account_folder_and_name_code_rename_sync_with_pdf_preview(
    asgi_client, auth_headers, admin_headers, db, tmp_path, monkeypatch,
):
    upload_root = _isolate_storage(monkeypatch, tmp_path)
    cat = _make_category(db)

    # 1. Creating an account eagerly creates <SanitizedName>_<Code>/general/
    created = asgi_client.post(
        "/api/accounts",
        headers=auth_headers,
        json={"customer_code": "770001", "name": "North Star Roofing Ltd."},
    )
    assert created.status_code == 201, created.json()
    account_version = created.json()["version"]
    orig_general = upload_root / "North_Star_Roofing_Ltd_770001" / "general"
    assert orig_general.is_dir()

    # Create a document with both primary file and preview PDF inside that folder
    primary_file = orig_general / "photo_abc12345.jpg"
    preview_pdf = orig_general / "photo_abc12345.pdf"
    primary_file.write_bytes(b"fake-jpg")
    preview_pdf.write_bytes(_make_pdf_bytes(1))
    doc = models.Document(
        document_type="client",
        client_customer_code="770001",
        document_category_id=cat.id,
        filename="photo.jpg",
        stored_filename="photo_abc12345.jpg",
        file_path=DocumentService.to_stored_path(primary_file),
        pdf_version_path=DocumentService.to_stored_path(preview_pdf),
        pdf_version_filename="photo_abc12345.pdf",
        file_size=8,
        mime_type="image/jpeg",
        uploaded_by="tester",
        uploaded_at=date.today(),
    )
    db.session.add(doc)
    db.session.commit()
    doc_id = doc.id

    # Pre-create destination directory with an existing file to verify safe merge on rename
    preexisting_target = upload_root / "Northern_Star_Contracting_770001" / "general"
    preexisting_target.mkdir(parents=True, exist_ok=True)
    (preexisting_target / "preexisting.pdf").write_bytes(_make_pdf_bytes(1))

    # 2. Renaming the account merges directories and updates BOTH file_path and pdf_version_path
    renamed = asgi_client.put(
        "/api/accounts/770001",
        headers=auth_headers,
        json={"name": "Northern Star Contracting", "version": account_version},
    )
    assert renamed.status_code == 200, renamed.json()

    db.session.expire_all()
    reloaded = db.session.get(models.Document, doc_id)
    assert "Northern_Star_Contracting_770001/general/photo_abc12345.jpg" in reloaded.file_path
    assert "Northern_Star_Contracting_770001/general/photo_abc12345.pdf" in reloaded.pdf_version_path
    assert DocumentService.resolve_stored_path(reloaded.file_path).is_file()
    assert DocumentService.resolve_stored_path(reloaded.pdf_version_path).is_file()
    assert (preexisting_target / "preexisting.pdf").is_file()
    assert not (upload_root / "North_Star_Roofing_Ltd_770001").exists()

    # 3. Changing customer code moves the folder and updates BOTH file_path and pdf_version_path
    code_resp = asgi_client.post(
        "/api/accounts/770001/change-code",
        headers=admin_headers,
        json={"new_customer_code": "770002", "version": renamed.json()["version"]},
    )
    assert code_resp.status_code == 200, code_resp.json()

    db.session.expire_all()
    reloaded = db.session.get(models.Document, doc_id)
    assert reloaded.client_customer_code == "770002"
    assert "Northern_Star_Contracting_770002/general/photo_abc12345.jpg" in reloaded.file_path
    assert "Northern_Star_Contracting_770002/general/photo_abc12345.pdf" in reloaded.pdf_version_path
    assert DocumentService.resolve_stored_path(reloaded.file_path).is_file()
    assert DocumentService.resolve_stored_path(reloaded.pdf_version_path).is_file()


def test_insured_link_changes_move_account_folder_and_document_paths(
    asgi_client, admin_headers, db, tmp_path, monkeypatch,
):
    root = _isolate_storage(monkeypatch, tmp_path)
    category = _make_category(db)
    account = make_account(db, customer_code="770003", name="Alex Example")
    make_member(db, account, first_name="Alex", last_name="Example", is_primary=True)
    old_dir = root / "Alex_Example_770003" / "general"
    old_dir.mkdir(parents=True)
    (old_dir / "photo.jpg").write_bytes(b"photo")
    (old_dir / "photo.pdf").write_bytes(b"preview")
    document = models.Document(
        client_customer_code=account.customer_code,
        document_category_id=category.id,
        filename="photo.jpg",
        stored_filename="photo.jpg",
        file_path=DocumentService.to_stored_path(old_dir / "photo.jpg"),
        pdf_version_path=DocumentService.to_stored_path(old_dir / "photo.pdf"),
    )
    db.session.add(document)
    db.session.commit()
    document_id = document.id

    contact = asgi_client.post(
        "/api/accounts/770003/members",
        headers=admin_headers,
        json={
            "first_name": "Taylor", "last_name": "Driver", "member_type": "contact",
            "is_primary": False, "account_version": account.version,
        },
    )
    assert contact.status_code == 201, contact.json()
    db.session.expire_all()
    account = db.session.get(models.Account, "770003")
    assert account.name == "Alex Example"
    assert (old_dir / "photo.jpg").is_file()

    new_dir = root / "Alex_Example_&_Sam_Example_770003" / "general"
    new_dir.mkdir(parents=True)
    (new_dir / "photo.jpg").write_bytes(b"existing")
    response = asgi_client.post(
        "/api/accounts/770003/members",
        headers=admin_headers,
        json={
            "first_name": "Sam", "last_name": "Example", "member_type": "insured",
            "is_primary": False, "account_version": account.version,
        },
    )
    assert response.status_code == 201, response.json()
    member_id = response.json()["data"]["id"]
    db.session.expire_all()
    document = db.session.get(models.Document, document_id)
    moved_photo = DocumentService.resolve_stored_path(document.file_path)
    assert moved_photo.parent == new_dir
    assert moved_photo.name != "photo.jpg"
    assert DocumentService.resolve_stored_path(document.pdf_version_path) == new_dir / "photo.pdf"
    assert moved_photo.read_bytes() == b"photo"
    assert (new_dir / "photo.jpg").read_bytes() == b"existing"
    assert (new_dir / "photo.pdf").read_bytes() == b"preview"
    assert not old_dir.exists()

    account = db.session.get(models.Account, "770003")
    response = asgi_client.request(
        "DELETE", f"/api/accounts/770003/members/{member_id}", headers=admin_headers,
        json={"account_version": account.version},
    )
    assert response.status_code == 204, response.text
    db.session.expire_all()
    document = db.session.get(models.Document, document_id)
    moved_photo = DocumentService.resolve_stored_path(document.file_path)
    assert moved_photo.parent == old_dir
    assert moved_photo.read_bytes() == b"photo"
    assert (old_dir / "photo.jpg").read_bytes() == b"existing"
    assert not new_dir.exists()


def test_folder_sync_failure_reports_saved_account_change(
    asgi_client, admin_headers, db, tmp_path, monkeypatch,
):
    root = _isolate_storage(monkeypatch, tmp_path)
    account = make_account(db, customer_code="770004", name="Alex Example")
    make_member(db, account, first_name="Alex", last_name="Example", is_primary=True)
    old_dir = root / "Alex_Example_770004" / "general"
    old_dir.mkdir(parents=True)

    def fail_rename(*args, **kwargs):
        raise OSError("storage unavailable")

    monkeypatch.setattr(DocumentService, "rename_client_directory", fail_rename)
    response = asgi_client.post(
        "/api/accounts/770004/members", headers=admin_headers,
        json={
            "first_name": "Sam", "last_name": "Example", "member_type": "insured",
            "is_primary": False, "account_version": account.version,
        },
    )
    assert response.status_code == 500
    assert "account change was saved" in response.json()["message"]
    db.session.expire_all()
    assert db.session.get(models.Account, "770004").name == "Alex Example & Sam Example"
    assert old_dir.is_dir()


def test_draft_quote_upload_policy_rename_reassign_merge_and_delete(
    asgi_client, admin_headers, db, test_user, tmp_path, monkeypatch,
):
    upload_root = _isolate_storage(monkeypatch, tmp_path)
    cat = _make_category(db)
    account = make_account(db, customer_code="770010", name="Maple Auto Body")
    draft_quote = make_rewrite_quote(db, account, test_user, policy_number=None)
    issued_quote = make_rewrite_quote(db, account, test_user, policy_number="POL-9001", status="issued")

    # 1. Uploading to a draft quote (policy_number=None) lands in rewrite-<id>/, NOT general/
    pdf_bytes = _make_pdf_bytes(1)
    upload_resp = asgi_client.post(
        f"/api/accounts/{account.customer_code}/documents",
        headers=admin_headers,
        files={"file": ("mvr_check.pdf", pdf_bytes, "application/pdf")},
        data={"document_category_id": str(cat.id), "policy_id": str(draft_quote.id)},
    )
    assert upload_resp.status_code == 201, upload_resp.json()
    uploaded_id = upload_resp.json()["document"]["id"]
    uploaded_path = upload_resp.json()["document"]["file_path"]
    assert f"Maple_Auto_Body_770010/rewrite-{draft_quote.id}/" in uploaded_path
    assert DocumentService.resolve_stored_path(uploaded_path).is_file()

    # Attach a preview PDF path as well to verify rename & delete handle pdf_version_path
    uploaded_doc = db.session.get(models.Document, uploaded_id)
    preview_file = DocumentService.resolve_stored_path(uploaded_doc.file_path).with_name("mvr_preview.pdf")
    preview_file.write_bytes(_make_pdf_bytes(1))
    uploaded_doc.pdf_version_path = DocumentService.to_stored_path(preview_file)
    uploaded_doc.pdf_version_filename = "mvr_preview.pdf"
    db.session.commit()

    # 2. Renaming the policy folder from rewrite-<id> -> POL-DRAFT-77 moves file + preview & updates DB
    new_dir, moved = DocumentService.rename_policy_folder(
        account.customer_code,
        account.name,
        None,
        "POL-DRAFT-77",
        quote_id=draft_quote.id,
        session=db.session,
    )
    draft_quote.policy_number = "POL-DRAFT-77"
    db.session.commit()
    assert moved == 2
    assert new_dir == upload_root / "Maple_Auto_Body_770010" / "POL-DRAFT-77"

    db.session.expire_all()
    uploaded_doc = db.session.get(models.Document, uploaded_id)
    assert "Maple_Auto_Body_770010/POL-DRAFT-77/" in uploaded_doc.file_path
    assert "Maple_Auto_Body_770010/POL-DRAFT-77/mvr_preview.pdf" in uploaded_doc.pdf_version_path
    assert DocumentService.resolve_stored_path(uploaded_doc.file_path).is_file()
    assert DocumentService.resolve_stored_path(uploaded_doc.pdf_version_path).is_file()

    # 3. Reassigning a user-uploaded policy doc to another policy succeeds (previously blocked with 409!)
    reassign_policy = asgi_client.post(
        f"/api/documents/{uploaded_id}/reassign",
        headers=admin_headers,
        json={"policy_id": issued_quote.id},
    )
    assert reassign_policy.status_code == 200, reassign_policy.json()
    db.session.expire_all()
    uploaded_doc = db.session.get(models.Document, uploaded_id)
    assert uploaded_doc.policy_rewrite_quote_id == issued_quote.id
    assert "Maple_Auto_Body_770010/POL-9001/" in uploaded_doc.file_path
    assert "Maple_Auto_Body_770010/POL-9001/mvr_preview.pdf" in uploaded_doc.pdf_version_path
    assert DocumentService.resolve_stored_path(uploaded_doc.file_path).is_file()
    assert DocumentService.resolve_stored_path(uploaded_doc.pdf_version_path).is_file()

    # 4. Merging a policy-linked uploaded doc with a general doc succeeds from /api/documents/merge
    general_upload = asgi_client.post(
        f"/api/accounts/{account.customer_code}/documents",
        headers=admin_headers,
        files={"file": ("dash.pdf", _make_pdf_bytes(2), "application/pdf")},
        data={"document_category_id": str(cat.id)},
    )
    assert general_upload.status_code == 201, general_upload.json()
    general_id = general_upload.json()["document"]["id"]

    merge_resp = asgi_client.post(
        "/api/documents/merge",
        headers=admin_headers,
        json={
            "document_ids": [uploaded_id, general_id],
            "client_customer_code": account.customer_code,
            "output_filename": "Combined_Client_Packet",
            "category_id": cat.id,
            "policy_id": issued_quote.id,
        },
    )
    assert merge_resp.status_code == 201, merge_resp.json()
    merged_path = DocumentService.resolve_stored_path(merge_resp.json()["document"]["file_path"])
    assert "Maple_Auto_Body_770010/POL-9001/" in merge_resp.json()["document"]["file_path"]
    assert merged_path.is_file()
    assert len(PdfReader(str(merged_path)).pages) == 3

    # 5. Reassigning the uploaded policy doc back to general/ moves both file and preview PDF
    reassign_general = asgi_client.post(
        f"/api/documents/{uploaded_id}/reassign",
        headers=admin_headers,
        json={"policy_id": None},
    )
    assert reassign_general.status_code == 200, reassign_general.json()
    db.session.expire_all()
    uploaded_doc = db.session.get(models.Document, uploaded_id)
    assert uploaded_doc.policy_rewrite_quote_id is None
    assert "Maple_Auto_Body_770010/general/" in uploaded_doc.file_path
    assert "Maple_Auto_Body_770010/general/mvr_preview.pdf" in uploaded_doc.pdf_version_path
    primary_before_delete = DocumentService.resolve_stored_path(uploaded_doc.file_path)
    preview_before_delete = DocumentService.resolve_stored_path(uploaded_doc.pdf_version_path)
    assert primary_before_delete.is_file()
    assert preview_before_delete.is_file()

    # 6. Deleting the document removes BOTH file_path and pdf_version_path, preserving the folder
    del_resp = asgi_client.delete(f"/api/documents/{uploaded_id}", headers=admin_headers)
    assert del_resp.status_code == 200, del_resp.json()
    assert not primary_before_delete.exists()
    assert not preview_before_delete.exists()
    assert primary_before_delete.parent.is_dir()


def test_rename_policy_folder_handles_absolute_stored_paths(
    db, test_user, tmp_path, monkeypatch,
):
    # Simulate production where documents.client_storage_path is an absolute path outside PROJECT_ROOT
    external_root = tmp_path / "external_unraid_share" / "clientdocuments"
    monkeypatch.setattr(FileStorageService, "BASE_UPLOAD_DIR", external_root)

    cat = _make_category(db)
    account = make_account(db, customer_code="770020", name="Harbour Marine")
    quote = make_rewrite_quote(db, account, test_user, policy_number="OLD-123", status="issued")

    old_dir = external_root / "Harbour_Marine_770020" / "OLD-123"
    old_dir.mkdir(parents=True, exist_ok=True)
    pdf = old_dir / "binder_aaaabbbbcccc.pdf"
    pdf.write_bytes(_make_pdf_bytes(1))

    doc = models.Document(
        document_type="client",
        client_customer_code=account.customer_code,
        policy_rewrite_quote_id=quote.id,
        document_category_id=cat.id,
        filename="binder.pdf",
        stored_filename="binder_aaaabbbbcccc.pdf",
        file_path=str(pdf.resolve()),  # Absolute path outside PROJECT_ROOT
        file_size=pdf.stat().st_size,
        mime_type="application/pdf",
        uploaded_by="tester",
        uploaded_at=date.today(),
    )
    db.session.add(doc)
    db.session.commit()

    new_dir, moved = DocumentService.rename_policy_folder(
        account.customer_code,
        account.name,
        "OLD-123",
        "NEW-456",
        quote_id=quote.id,
        session=db.session,
    )
    db.session.commit()

    assert moved == 1
    assert new_dir == external_root / "Harbour_Marine_770020" / "NEW-456"
    db.session.expire_all()
    reloaded = db.session.get(models.Document, doc.id)
    assert reloaded.file_path == str((new_dir / "binder_aaaabbbbcccc.pdf").resolve())
    assert DocumentService.resolve_stored_path(reloaded.file_path).is_file()
