"""FastAPI router for Documents, Document Categories & Business Receipts (Track C, Slice C3).

Replaces ``app/api/document.py`` with native FastAPI routes, Pydantic v2
validation, IAM RBAC (``documents.read``, ``documents.upload``,
``documents.delete``, ``templates.manage``, ``finance.personal``), full
branch/account & personal-owner visibility scoping, path-traversal protection
on imports & merges, structured ``structlog`` telemetry, and committed
``AuditLog`` records.
"""

from __future__ import annotations

import contextlib
import math
import os
import shutil
import tempfile
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

import sqlalchemy as sa
import structlog
from fastapi import Body, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

import models
from app.extensions import db
from app.fastapi_deps import get_current_user, get_db, require_permission
from app.routers.base import create_router
from app.schemas.documents import (
    BusinessDocumentListResponse,
    BusinessTaxExportResponse,
    BusinessTaxSummaryResponse,
    ClientDocumentListResponse,
    ClientDocumentUploadResponse,
    DocumentCategoryCreateRequest,
    DocumentCategoryListResponse,
    DocumentCategoryMutationResponse,
    DocumentCategoryUpdateRequest,
    DocumentImportRequest,
    DocumentImportResponse,
    DocumentMessageResponse,
    DocumentMutationResponse,
    DocumentReassignRequest,
    DocumentReassignResponse,
    DocumentResponse,
    DocumentScanResponse,
    DocumentUpdateRequest,
    MergeDocumentsRequest,
    MergeDocumentsResponse,
    RecentDocumentListResponse,
    ReorderCategoriesRequest,
    ReorderCategoriesResponse,
)
from app.services.auth.permissions import user_has_permission
from app.services.auth.rbac import account_in_scope, apply_account_visibility
from app.utils.core.audit import create_audit_log
from app.utils.documents.document_service import DocumentService
from app.utils.documents.pdf_conversion import convert_docx_to_pdf, convert_image_to_pdf

logger = structlog.get_logger(__name__)

router = create_router(prefix="/api", tags=["documents"])

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_ALLOWED_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".pdf",
        ".docx",
        ".doc",
        ".xlsx",
        ".xls",
        ".jpg",
        ".jpeg",
        ".png",
        ".gif",
        ".tiff",
        ".tif",
        ".txt",
        ".csv",
    }
)
_FILE_SECURITY_HEADERS: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "private, no-store",
}
_DocumentModel: Any = models.Document
_DocumentCategoryModel: Any = models.DocumentCategory
_ClientActivityModel: Any = models.ClientActivity


def _path_is_under(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def _validate_upload_filename(filename: str | None) -> tuple[str, str]:
    if not filename:
        raise ValueError("No file selected")
    safe_name = secure_filename(filename)
    if not safe_name:
        raise ValueError("Invalid filename")
    _root, ext = os.path.splitext(safe_name)
    if ext.lower() not in _ALLOWED_EXTENSIONS:
        raise ValueError(
            f'File type "{ext}" is not allowed. '
            f'Allowed types: {", ".join(sorted(_ALLOWED_EXTENSIONS))}'
        )
    return safe_name, ext.lower()


def _as_file_storage(upload: UploadFile) -> FileStorage:
    upload.file.seek(0)
    return FileStorage(
        stream=upload.file,
        filename=upload.filename or "",
        content_type=upload.content_type or "application/octet-stream",
    )


def _actor_label(actor: models.User) -> str:
    return actor.email or actor.username or "system"


def _document_not_found() -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"error": "Document not found"})


def _forbidden(permission: str) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_403_FORBIDDEN,
        content={
            "success": False,
            "error": "Forbidden",
            "message": f"Missing required permission: {permission}",
        },
    )


def _document_in_scope(session: Session, actor: models.User, document: Any) -> bool:
    """Enforce owner isolation on business receipts and branch scope on client/rewrite docs."""
    if document.document_type == "business":
        return bool(document.user_id is not None and document.user_id == actor.id)

    rewrite_links = (
        document.policy_rewrite_quote_id,
        document.policy_rewrite_revision_id,
        document.policy_rewrite_cancellation_id,
        document.policy_rewrite_document_template_id,
    )
    if any(rewrite_links):
        if not document.policy_rewrite_quote_id:
            return False
        quote = session.execute(
            sa.select(models.PolicyRewriteQuote).where(
                models.PolicyRewriteQuote.id == document.policy_rewrite_quote_id,
                models.PolicyRewriteQuote.client_customer_code == document.client_customer_code,
            )
        ).scalar_one_or_none()
        if quote is None:
            return False
        account = (
            session.get(models.Account, document.client_customer_code)
            if document.client_customer_code
            else None
        )
        return account_in_scope(actor, account)

    if document.client_customer_code:
        account = session.get(models.Account, document.client_customer_code)
        return account_in_scope(actor, account)

    return bool(document.user_id == actor.id)


def _authorize_document_access(
    session: Session,
    actor: models.User,
    document_id: int,
    *,
    client_permission: str,
) -> tuple[Any, JSONResponse | None]:
    document = session.get(models.Document, document_id)
    if document is None:
        return None, _document_not_found()

    required_perm = (
        "finance.personal" if document.document_type == "business" else client_permission
    )
    if not user_has_permission(actor, required_perm):
        return None, _forbidden(required_perm)

    if not _document_in_scope(session, actor, document):
        return None, _document_not_found()

    return document, None


def _allowed_storage_bases(document: Any) -> list[Path]:
    if document.policy_rewrite_quote_id:
        return [DocumentService._get_upload_dir().resolve()]
    return [
        (_PROJECT_ROOT / "docs").resolve(),
        (_PROJECT_ROOT / "instance").resolve(),
    ]


def _serialize_categories(session: Session, categories: list[Any]) -> list[dict[str, Any]]:
    if not categories:
        return []
    cat_ids = [c.id for c in categories]
    counts_rows = session.execute(
        sa.select(models.Document.document_category_id, sa.func.count(models.Document.id))
        .where(models.Document.document_category_id.in_(cat_ids))
        .group_by(models.Document.document_category_id)
    ).all()
    counts = {int(cid): int(cnt) for cid, cnt in counts_rows}
    return [
        {
            "id": cat.id,
            "name": cat.name,
            "description": cat.description,
            "category_type": cat.category_type,
            "requires_policy": bool(cat.requires_policy),
            "sort_order": int(cat.sort_order or 0),
            "is_active": bool(cat.is_active),
            "document_count": counts.get(cat.id, 0),
            "created_at": cat.created_at.isoformat() if cat.created_at else None,
            "updated_at": cat.updated_at.isoformat() if cat.updated_at else None,
        }
        for cat in categories
    ]


def _cleanup_temp_files(paths: list[str]) -> None:
    for temp_file in paths:
        with contextlib.suppress(OSError):
            if os.path.exists(temp_file):
                os.remove(temp_file)


def _unlink_file_quiet(path: str) -> None:
    with contextlib.suppress(OSError):
        if os.path.exists(path):
            os.remove(path)


# =============================================================================
# DOCUMENTS LIST
# =============================================================================


@router.get("/documents", response_model=RecentDocumentListResponse)
def list_all_documents(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=10, ge=1),
    sort: str = Query(default="upload_date"),
    order: str = Query(default="desc"),
    actor: models.User = Depends(require_permission("documents.read")),
    session: Session = Depends(get_db),
) -> Any:
    """List recent non-rewrite client documents within the actor's branch scope."""
    clamped_per_page = min(per_page, 500)
    visible_accounts = apply_account_visibility(
        sa.select(models.Account.customer_code), actor
    )

    base_stmt = sa.select(models.Document).where(
        models.Document.document_type == "client",
        models.Document.policy_rewrite_quote_id.is_(None),
        models.Document.client_customer_code.in_(visible_accounts),
    )

    total = int(
        session.execute(
            sa.select(sa.func.count()).select_from(base_stmt.subquery())
        ).scalar()
        or 0
    )

    if sort == "upload_date":
        order_col = (
            models.Document.uploaded_at.desc()
            if order == "desc"
            else models.Document.uploaded_at.asc()
        )
    elif sort == "filename":
        order_col = (
            models.Document.filename.desc()
            if order == "desc"
            else models.Document.filename.asc()
        )
    else:
        order_col = models.Document.id.desc()

    items = (
        session.execute(
            base_stmt.order_by(order_col, models.Document.id.desc())
            .offset((page - 1) * clamped_per_page)
            .limit(clamped_per_page)
        )
        .scalars()
        .all()
    )

    documents = [
        {
            "id": doc.id,
            "filename": doc.filename,
            "file_type": doc.mime_type,
            "upload_date": doc.uploaded_at.isoformat() if doc.uploaded_at else None,
            "client_customer_code": doc.client_customer_code,
            "category_id": doc.document_category_id,
        }
        for doc in items
    ]

    pages = math.ceil(total / clamped_per_page) if total else 0
    return {
        "data": documents,
        "total": total,
        "page": page,
        "per_page": clamped_per_page,
        "pages": pages,
    }


# =============================================================================
# DOCUMENT CATEGORIES
# =============================================================================


@router.get("/document-categories", response_model=DocumentCategoryListResponse)
def get_document_categories(
    active_only: bool = Query(default=True),
    category_type: str | None = Query(default=None),
    _actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    """List document categories (active-only by default)."""
    stmt = sa.select(models.DocumentCategory)
    if active_only:
        stmt = stmt.where(models.DocumentCategory.is_active.is_(True))
    if category_type:
        stmt = stmt.where(models.DocumentCategory.category_type == category_type)
    categories = list(
        session.execute(stmt.order_by(models.DocumentCategory.sort_order)).scalars().all()
    )
    data = _serialize_categories(session, categories)
    return {"data": data, "total": len(data)}


@router.post(
    "/document-categories",
    response_model=DocumentCategoryMutationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_document_category(
    payload: DocumentCategoryCreateRequest = Body(...),
    actor: models.User = Depends(require_permission("templates.manage")),
    session: Session = Depends(get_db),
) -> Any:
    """Create a new document category."""
    existing = session.execute(
        sa.select(models.DocumentCategory).where(models.DocumentCategory.name == payload.name)
    ).scalar_one_or_none()
    if existing is not None:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"error": f'Category "{payload.name}" already exists'},
        )

    sort_order = payload.sort_order
    if sort_order is None:
        max_order = session.execute(
            sa.select(sa.func.max(models.DocumentCategory.sort_order))
        ).scalar()
        sort_order = int(max_order or 0) + 1

    category: Any = _DocumentCategoryModel()
    category.name = payload.name
    category.description = payload.description or ""
    category.category_type = payload.category_type
    category.requires_policy = payload.requires_policy
    category.sort_order = sort_order
    category.is_active = payload.is_active
    session.add(category)
    session.flush()

    create_audit_log(
        db=db,
        operation="create",
        entity_type="document_category",
        entity_id=category.id,
        changes={"name": category.name, "category_type": category.category_type},
        note=f'Created document category "{category.name}"',
    )
    session.commit()
    logger.info("documents.category.created", category_id=category.id, actor_id=actor.id)
    return {
        "message": "Category created successfully",
        "category": _serialize_categories(session, [category])[0],
    }


@router.post("/document-categories/reorder", response_model=ReorderCategoriesResponse)
def reorder_categories(
    payload: ReorderCategoriesRequest = Body(...),
    actor: models.User = Depends(require_permission("templates.manage")),
    session: Session = Depends(get_db),
) -> Any:
    """Batch update sort_order for document categories."""
    for item in payload.categories:
        cat = session.get(models.DocumentCategory, item.id)
        if cat is not None:
            cat.sort_order = item.sort_order

    create_audit_log(
        db=db,
        operation="update",
        entity_type="document_category",
        entity_id=None,
        changes={"categories": [item.model_dump() for item in payload.categories]},
        note=f"Reordered {len(payload.categories)} document categories",
    )
    session.commit()
    logger.info(
        "documents.category.reordered",
        count=len(payload.categories),
        actor_id=actor.id,
    )
    return {
        "message": f"Updated sort order for {len(payload.categories)} categories",
        "updated_count": len(payload.categories),
    }


@router.put("/document-categories/{category_id}", response_model=DocumentCategoryMutationResponse)
def update_document_category(
    category_id: int,
    payload: DocumentCategoryUpdateRequest = Body(...),
    actor: models.User = Depends(require_permission("templates.manage")),
    session: Session = Depends(get_db),
) -> Any:
    """Update an existing document category."""
    category = session.get(models.DocumentCategory, category_id)
    if category is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Category not found"}
        )

    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"] != category.name:
        dup = session.execute(
            sa.select(models.DocumentCategory).where(
                models.DocumentCategory.name == updates["name"]
            )
        ).scalar_one_or_none()
        if dup is not None:
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content={"error": f'Category "{updates["name"]}" already exists'},
            )

    for field, value in updates.items():
        setattr(category, field, value)

    create_audit_log(
        db=db,
        operation="update",
        entity_type="document_category",
        entity_id=category.id,
        changes=updates,
        note=f'Updated document category "{category.name}"',
    )
    session.commit()
    logger.info("documents.category.updated", category_id=category.id, actor_id=actor.id)
    return {
        "message": "Category updated successfully",
        "category": _serialize_categories(session, [category])[0],
    }


@router.delete("/document-categories/{category_id}", response_model=DocumentMessageResponse)
def delete_document_category(
    category_id: int,
    actor: models.User = Depends(require_permission("templates.manage")),
    session: Session = Depends(get_db),
) -> Any:
    """Delete an unused document category (409 if documents reference it)."""
    category = session.get(models.DocumentCategory, category_id)
    if category is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Category not found"}
        )

    document_count = int(
        session.execute(
            sa.select(sa.func.count(models.Document.id)).where(
                models.Document.document_category_id == category_id
            )
        ).scalar()
        or 0
    )
    if document_count > 0:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "error": (
                    f'Cannot delete category "{category.name}" - {document_count} '
                    "document(s) are using it. Deactivate instead."
                ),
                "document_count": document_count,
            },
        )

    cat_name = category.name
    session.delete(category)
    create_audit_log(
        db=db,
        operation="delete",
        entity_type="document_category",
        entity_id=category_id,
        changes={"name": cat_name},
        note=f'Deleted document category "{cat_name}"',
    )
    session.commit()
    logger.info("documents.category.deleted", category_id=category_id, actor_id=actor.id)
    return {"message": f'Category "{cat_name}" deleted successfully'}


@router.post(
    "/document-categories/{category_id}/toggle-active",
    response_model=DocumentCategoryMutationResponse,
)
def toggle_category_active(
    category_id: int,
    actor: models.User = Depends(require_permission("templates.manage")),
    session: Session = Depends(get_db),
) -> Any:
    """Toggle a document category's active status."""
    category = session.get(models.DocumentCategory, category_id)
    if category is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Category not found"}
        )

    category.is_active = not category.is_active
    status_word = "activated" if category.is_active else "deactivated"

    create_audit_log(
        db=db,
        operation="update",
        entity_type="document_category",
        entity_id=category.id,
        changes={"is_active": category.is_active},
        note=f'Document category "{category.name}" {status_word}',
    )
    session.commit()
    logger.info(
        "documents.category.toggled",
        category_id=category.id,
        is_active=category.is_active,
        actor_id=actor.id,
    )
    return {
        "message": f'Category "{category.name}" {status_word} successfully',
        "category": _serialize_categories(session, [category])[0],
    }


# =============================================================================
# CLIENT DOCUMENTS (LIST / UPLOAD / SCAN / IMPORT)
# =============================================================================


@router.get("/accounts/{customer_code}/documents", response_model=ClientDocumentListResponse)
def get_client_documents(
    customer_code: str,
    category_id: int | None = Query(default=None),
    policy_id: int | None = Query(default=None),
    actor: models.User = Depends(require_permission("documents.read")),
    session: Session = Depends(get_db),
) -> Any:
    """List non-rewrite documents for an in-scope client."""
    client = session.get(models.Account, customer_code)
    if client is None or not account_in_scope(actor, client):
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": f"Client {customer_code} not found"},
        )

    documents = DocumentService.get_client_documents(
        client_customer_code=customer_code,
        category_id=category_id,
        policy_id=policy_id,
    )
    documents = [doc for doc in documents if not doc.policy_rewrite_quote_id]
    return {
        "data": [doc.to_dict() for doc in documents],
        "total": len(documents),
        "client_customer_code": customer_code,
    }


@router.post(
    "/accounts/{customer_code}/documents",
    response_model=ClientDocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_client_document(
    customer_code: str,
    file: UploadFile | None = File(default=None),
    document_category_id: str | None = Form(default=None),
    policy_id: str | None = Form(default=None),
    notes: str | None = Form(default=None),
    activity_status: str = Form(default="closed"),
    activity_priority: str = Form(default="low"),
    activity_description: str = Form(default=""),
    activity_follow_up_date: str | None = Form(default=None),
    actor: models.User = Depends(require_permission("documents.upload")),
    session: Session = Depends(get_db),
) -> Any:
    """Upload a document for an in-scope client."""
    client = session.get(models.Account, customer_code)
    if client is None or not account_in_scope(actor, client):
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": f"Client {customer_code} not found"},
        )

    if file is None:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST, content={"error": "No file provided"}
        )

    try:
        _validate_upload_filename(file.filename)
    except ValueError as exc:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST, content={"error": str(exc)}
        )

    if not document_category_id:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "error": "Validation failed",
                "details": {"document_category_id": ["Missing data for required field."]},
            },
        )
    try:
        parsed_cat_id = int(document_category_id)
    except ValueError:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "error": "Validation failed",
                "details": {"document_category_id": ["Not a valid integer."]},
            },
        )

    parsed_policy_id: int | None = None
    if policy_id not in (None, "", "null"):
        try:
            parsed_policy_id = int(policy_id)
        except ValueError:
            return JSONResponse(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                content={
                    "error": "Validation failed",
                    "details": {"policy_id": ["Not a valid integer."]},
                },
            )
        policy = session.get(models.PolicyTerm, parsed_policy_id)
        if policy is None or policy.client_customer_code != customer_code:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": f"Policy {parsed_policy_id} not found for client {customer_code}"},
            )

    category = session.get(models.DocumentCategory, parsed_cat_id)
    if category is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": f"Category {parsed_cat_id} not found"},
        )

    try:
        document = DocumentService.save_client_document(
            file=_as_file_storage(file),
            client_customer_code=customer_code,
            document_category_id=parsed_cat_id,
            policy_id=parsed_policy_id,
            notes=notes,
            uploaded_by=_actor_label(actor),
        )
    except ValueError as exc:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST, content={"error": str(exc)}
        )

    create_audit_log(
        db=db,
        operation="upload",
        entity_type="document",
        entity_id=document.id,
        changes={
            "filename": document.filename,
            "category": category.name,
            "policy_id": parsed_policy_id,
            "client": customer_code,
        },
        note=f"Document uploaded: {document.filename}",
    )

    follow_up_date: date | None = None
    if activity_follow_up_date:
        with contextlib.suppress(ValueError):
            follow_up_date = datetime.strptime(activity_follow_up_date, "%Y-%m-%d").date()

    activity: Any = _ClientActivityModel()
    activity.activity_type = "document_uploaded"
    activity.source = "system"
    activity.title = f"Document Uploaded: {document.filename}"
    activity.description = activity_description if activity_description else "Document Uploaded"
    activity.status = activity_status
    activity.priority = activity_priority
    activity.follow_up_date = follow_up_date
    activity.client_customer_code = customer_code
    activity.related_policy_id = parsed_policy_id
    activity.related_document_id = document.id
    activity.created_by_user_id = actor.id
    session.add(activity)
    session.commit()

    logger.info(
        "documents.client.uploaded",
        document_id=document.id,
        customer_code=customer_code,
        actor_id=actor.id,
    )
    return {
        "message": "Document uploaded successfully",
        "document": document.to_dict(),
        "download_url": f"/api/documents/{document.id}/download",
    }


@router.get("/accounts/{customer_code}/documents/scan", response_model=DocumentScanResponse)
def scan_client_documents(
    customer_code: str,
    actor: models.User = Depends(require_permission("documents.read")),
    session: Session = Depends(get_db),
) -> Any:
    """Scan an in-scope client's document directory for untracked files."""
    client = session.get(models.Account, customer_code)
    if client is None or not account_in_scope(actor, client):
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Client not found"}
        )

    client_name = client.name or client.customer_code
    client_name_part = DocumentService.sanitize_client_name(client_name)
    dir_names = [f"{customer_code}_{client_name_part}", customer_code]
    base_dir = _PROJECT_ROOT / "docs" / "clientdocuments"

    tracked_docs = (
        session.execute(
            sa.select(models.Document).where(
                models.Document.client_customer_code == customer_code,
                models.Document.document_type == "client",
            )
        )
        .scalars()
        .all()
    )
    tracked_paths: set[str] = set()
    for doc in tracked_docs:
        tracked_paths.add(str(doc.file_path).replace("\\", "/"))
        abs_path = (_PROJECT_ROOT / doc.file_path).resolve()
        with contextlib.suppress(ValueError):
            tracked_paths.add(str(abs_path.relative_to(_PROJECT_ROOT)).replace("\\", "/"))

    mime_map = {
        "pdf": "application/pdf",
        "doc": "application/msword",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
        "gif": "image/gif",
    }

    untracked_files: list[dict[str, Any]] = []
    for dir_name in dir_names:
        client_dir = base_dir / dir_name
        if not client_dir.exists():
            continue

        for root, _dirs, files in os.walk(client_dir):
            root_path = Path(root)
            policy_id: int | None = None
            parts = root_path.relative_to(client_dir).parts
            if parts and parts[0] != "general":
                policy_folder = parts[0]
                policy = session.execute(
                    sa.select(models.PolicyTerm).where(
                        models.PolicyTerm.client_customer_code == customer_code,
                        models.PolicyTerm.policy_number == policy_folder,
                    )
                ).scalars().first()
                if policy is None and policy_folder.isdigit():
                    candidate = session.get(models.PolicyTerm, int(policy_folder))
                    if candidate is not None and candidate.client_customer_code == customer_code:
                        policy = candidate
                if policy is not None:
                    policy_id = policy.id

            for filename in files:
                file_path = root_path / filename
                try:
                    relative_path_str = str(file_path.relative_to(_PROJECT_ROOT)).replace("\\", "/")
                except ValueError:
                    relative_path_str = str(file_path).replace("\\", "/")

                if relative_path_str not in tracked_paths:
                    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
                    untracked_files.append(
                        {
                            "filename": filename,
                            "file_path": relative_path_str,
                            "file_size": os.path.getsize(file_path),
                            "mime_type": mime_map.get(ext, "application/octet-stream"),
                            "policy_id": policy_id,
                            "suggested_category": None,
                        }
                    )

    return {"success": True, "count": len(untracked_files), "files": untracked_files}


@router.post("/accounts/{customer_code}/documents/import", response_model=DocumentImportResponse)
def import_client_documents(
    customer_code: str,
    payload: DocumentImportRequest = Body(...),
    actor: models.User = Depends(require_permission("documents.upload")),
    session: Session = Depends(get_db),
) -> Any:
    """Register untracked files strictly inside the client's own storage directory."""
    client = session.get(models.Account, customer_code)
    if client is None or not account_in_scope(actor, client):
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Client not found"}
        )

    client_name = client.name or client.customer_code
    client_name_part = DocumentService.sanitize_client_name(client_name)
    base_dir = (_PROJECT_ROOT / "docs" / "clientdocuments").resolve()
    allowed_client_dirs = [
        (base_dir / f"{customer_code}_{client_name_part}").resolve(),
        (base_dir / customer_code).resolve(),
    ]

    imported_count = 0
    errors: list[str] = []

    for item in payload.files:
        try:
            full_path = (_PROJECT_ROOT / item.file_path).resolve()
            if not any(_path_is_under(full_path, d) for d in allowed_client_dirs):
                errors.append(f"Path outside client directory: {item.filename}")
                continue

            _validate_upload_filename(item.filename)

            if not full_path.is_file():
                errors.append(f"File not found: {item.filename}")
                continue

            normalized_rel = str(full_path.relative_to(_PROJECT_ROOT)).replace("\\", "/")
            existing = session.execute(
                sa.select(models.Document).where(
                    sa.or_(
                        models.Document.file_path == item.file_path,
                        models.Document.file_path == normalized_rel,
                    )
                )
            ).scalars().first()
            if existing is not None:
                errors.append(f"Already imported: {item.filename}")
                continue

            category = session.get(models.DocumentCategory, item.document_category_id)
            if category is None:
                errors.append(f"Category {item.document_category_id} not found for {item.filename}")
                continue

            doc: Any = _DocumentModel()
            doc.document_type = "client"
            doc.client_customer_code = customer_code
            doc.policy_id = item.policy_id
            doc.document_category_id = item.document_category_id
            doc.filename = item.filename
            doc.stored_filename = item.filename
            doc.file_path = normalized_rel
            doc.file_size = os.path.getsize(full_path)
            doc.mime_type = item.mime_type
            doc.uploaded_by = _actor_label(actor)
            doc.uploaded_at = date.today()
            doc.notes = item.notes
            session.add(doc)
            imported_count += 1
        except ValueError as exc:
            errors.append(f"Invalid file {item.filename}: {exc}")
        except Exception as exc:
            errors.append(f"Error importing {item.filename}: {exc}")

    create_audit_log(
        db=db,
        operation="import",
        entity_type="document",
        entity_id=None,
        changes={"count": imported_count, "client_customer_code": customer_code},
        note=f"Imported {imported_count} documents for client {customer_code}",
    )
    session.commit()
    logger.info(
        "documents.client.imported",
        customer_code=customer_code,
        imported=imported_count,
        actor_id=actor.id,
    )

    body = {
        "success": True,
        "imported": imported_count,
        "imported_count": imported_count,
        "errors": errors,
    }
    return JSONResponse(
        status_code=status.HTTP_200_OK if imported_count > 0 else status.HTTP_400_BAD_REQUEST,
        content=body,
    )


# =============================================================================
# DOCUMENT MERGE (MUST PRECEDE /documents/{document_id})
# =============================================================================


@router.post(
    "/documents/merge",
    response_model=MergeDocumentsResponse,
    status_code=status.HTTP_201_CREATED,
)
def merge_documents(
    payload: MergeDocumentsRequest = Body(...),
    actor: models.User = Depends(require_permission("documents.upload")),
    session: Session = Depends(get_db),
) -> Any:
    """Merge multiple in-scope client documents (PDF/JPG/PNG/DOCX) into a single PDF."""
    client = session.get(models.Account, payload.client_customer_code)
    if client is None or not account_in_scope(actor, client):
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Client not found"}
        )

    output_filename = secure_filename(payload.output_filename) or "Merged_Document.pdf"
    if not output_filename.lower().endswith(".pdf"):
        output_filename += ".pdf"

    documents: list[dict[str, Any]] = []
    for doc_id in payload.document_ids:
        doc = session.get(models.Document, doc_id)
        if doc is None or not _document_in_scope(session, actor, doc):
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": f"Document {doc_id} not found"},
            )
        if doc.policy_rewrite_quote_id:
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content={"error": "Generated rewrite documents cannot be merged into legacy documents"},
            )

        file_path = (_PROJECT_ROOT / doc.file_path).resolve()
        if not any(_path_is_under(file_path, base) for base in _allowed_storage_bases(doc)):
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN, content={"error": "Access denied"}
            )
        if not file_path.exists():
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": f"File not found for document {doc_id}"},
            )
        if not doc.mime_type:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"error": f"Document {doc_id} has no MIME type"},
            )

        mime_lower = doc.mime_type.lower()
        file_ext = doc.filename.lower().rsplit(".", 1)[-1] if "." in doc.filename else ""
        is_supported = (
            "pdf" in mime_lower
            or ("image" in mime_lower and file_ext in ("jpg", "jpeg", "png"))
            or ("wordprocessingml" in mime_lower or file_ext in ("docx", "doc"))
        )
        if not is_supported:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={
                    "error": (
                        f"Document {doc_id} type not supported. "
                        f"Supported: PDF, JPG, PNG, DOCX. Got: {doc.mime_type}"
                    )
                },
            )

        documents.append(
            {"doc": doc, "path": file_path, "mime_type": mime_lower, "extension": file_ext}
        )

    temp_files: list[str] = []
    try:
        from pypdf import PdfWriter

        merger = PdfWriter()
        try:
            for item in documents:
                try:
                    if "pdf" in item["mime_type"]:
                        pdf_to_add = str(item["path"])
                    elif "image" in item["mime_type"] or item["extension"] in ("jpg", "jpeg", "png"):
                        with tempfile.NamedTemporaryFile(mode="wb", suffix=".pdf", delete=False) as tmp:
                            tmp_name = tmp.name
                        temp_files.append(tmp_name)
                        if not convert_image_to_pdf(item["path"], tmp_name):
                            raise RuntimeError(f"Failed to convert image {item['doc'].filename} to PDF")
                        pdf_to_add = tmp_name
                    elif "wordprocessingml" in item["mime_type"] or item["extension"] in ("docx", "doc"):
                        with tempfile.NamedTemporaryFile(mode="wb", suffix=".pdf", delete=False) as tmp:
                            tmp_name = tmp.name
                        temp_files.append(tmp_name)
                        if not convert_docx_to_pdf(item["path"], tmp_name):
                            raise RuntimeError(
                                f"Failed to convert Word document {item['doc'].filename} to PDF."
                            )
                        pdf_to_add = tmp_name
                    else:
                        raise RuntimeError(f"Unsupported file type: {item['mime_type']}")

                    merger.append(pdf_to_add)
                except Exception as exc:
                    return JSONResponse(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        content={"error": f"Failed to process {item['doc'].filename}: {exc}"},
                    )

            policy_number: str | None = None
            if payload.policy_id:
                policy = session.get(models.PolicyTerm, payload.policy_id)
                if policy is None or policy.client_customer_code != payload.client_customer_code:
                    return JSONResponse(
                        status_code=status.HTTP_404_NOT_FOUND,
                        content={"error": f"Policy {payload.policy_id} not found for client"},
                    )
                policy_number = policy.policy_number

            client_name = client.name or client.customer_code
            output_dir = DocumentService.build_client_directory_path(
                client_customer_code=payload.client_customer_code,
                client_name=client_name,
                policy_number=policy_number,
            )
            DocumentService.ensure_directory(output_dir)

            name_without_ext = output_filename.rsplit(".", 1)[0]
            stored_filename = f"{name_without_ext}_{str(uuid.uuid4())[:8]}.pdf"
            output_path = output_dir / stored_filename

            with open(output_path, "wb") as output_file:
                merger.write(output_file)
            DocumentService.set_file_permissions(output_path)
        finally:
            merger.close()

        file_size = output_path.stat().st_size
        relative_path = str(output_path.relative_to(_PROJECT_ROOT))

        category_id = payload.category_id
        if not category_id:
            category = (
                session.execute(
                    sa.select(models.DocumentCategory).where(
                        models.DocumentCategory.name == "General Documents"
                    )
                ).scalar_one_or_none()
                or session.execute(
                    sa.select(models.DocumentCategory).where(
                        models.DocumentCategory.name == "Other"
                    )
                ).scalar_one_or_none()
            )
            if category is None:
                new_cat: Any = _DocumentCategoryModel()
                new_cat.name = "General Documents"
                new_cat.description = "General client documents"
                new_cat.category_type = "client_document"
                new_cat.is_active = True
                new_cat.sort_order = 999
                session.add(new_cat)
                session.flush()
                category = new_cat
            category_id = category.id

        merge_notes = f"Merged from {len(documents)} documents"
        if payload.notes:
            merge_notes = f"{payload.notes}. {merge_notes}"

        merged_doc: Any = _DocumentModel()
        merged_doc.document_type = "client"
        merged_doc.client_customer_code = payload.client_customer_code
        merged_doc.policy_id = payload.policy_id
        merged_doc.document_category_id = category_id
        merged_doc.filename = output_filename
        merged_doc.stored_filename = stored_filename
        merged_doc.file_path = relative_path
        merged_doc.file_size = file_size
        merged_doc.mime_type = "application/pdf"
        merged_doc.uploaded_by = payload.uploaded_by or _actor_label(actor)
        merged_doc.uploaded_at = date.today()
        merged_doc.notes = merge_notes
        session.add(merged_doc)
        session.flush()

        create_audit_log(
            db=db,
            operation="merge_documents",
            entity_type="document",
            entity_id=merged_doc.id,
            changes={
                "source_document_ids": payload.document_ids,
                "output_filename": output_filename,
                "client_customer_code": payload.client_customer_code,
            },
            note=f"Merged {len(documents)} documents into {output_filename}",
        )
        session.commit()
        logger.info(
            "documents.merged",
            document_id=merged_doc.id,
            source_count=len(documents),
            actor_id=actor.id,
        )
        return {
            "success": True,
            "document": {
                "id": merged_doc.id,
                "filename": merged_doc.filename,
                "file_path": merged_doc.file_path,
                "file_size": merged_doc.file_size,
                "uploaded_at": merged_doc.uploaded_at.isoformat() if merged_doc.uploaded_at else None,
            },
            "message": f"Successfully merged {len(documents)} documents",
        }
    except ImportError as exc:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": f"Required library not installed: {exc}"},
        )
    except Exception:
        session.rollback()
        logger.exception("documents.merge.failed", actor_id=actor.id)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "An unexpected error occurred"},
        )
    finally:
        _cleanup_temp_files(temp_files)


# =============================================================================
# SINGLE DOCUMENT OPERATIONS (GET / VIEW / DOWNLOAD / PUT / DELETE / REASSIGN)
# =============================================================================


@router.get("/documents/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: int,
    actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    """Get metadata for a single in-scope document."""
    document, err = _authorize_document_access(
        session, actor, document_id, client_permission="documents.read"
    )
    if err is not None:
        return err
    return document.to_dict()


@router.get("/documents/{document_id}/view")
def view_document(
    document_id: int,
    actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    """Stream an in-scope document inline (converting DOCX to PDF on the fly if needed)."""
    document, err = _authorize_document_access(
        session, actor, document_id, client_permission="documents.read"
    )
    if err is not None:
        return err

    allowed_bases = _allowed_storage_bases(document)

    if document.pdf_version_path:
        pdf_path = (_PROJECT_ROOT / document.pdf_version_path).resolve()
        if not any(_path_is_under(pdf_path, base) for base in allowed_bases):
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN, content={"error": "Access denied"}
            )
        if pdf_path.exists():
            return FileResponse(
                path=str(pdf_path),
                media_type="application/pdf",
                filename=document.pdf_version_filename or f"{document.filename}.pdf",
                content_disposition_type="inline",
                headers=_FILE_SECURITY_HEADERS,
            )

    file_path = (_PROJECT_ROOT / document.file_path).resolve()
    if not any(_path_is_under(file_path, base) for base in allowed_bases):
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN, content={"error": "Access denied"}
        )
    if not file_path.exists():
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "File not found"}
        )

    mime_type = (document.mime_type or "").lower()
    filename_lower = (document.filename or "").lower()
    if "wordprocessingml" in mime_type or filename_lower.endswith((".docx", ".doc")):
        with tempfile.NamedTemporaryFile(mode="wb", suffix=".pdf", delete=False) as tmp:
            tmp_name = tmp.name
        if convert_docx_to_pdf(file_path, tmp_name):
            pdf_name = document.filename.rsplit(".", 1)[0] + ".pdf"
            return FileResponse(
                path=tmp_name,
                media_type="application/pdf",
                filename=pdf_name,
                content_disposition_type="inline",
                headers=_FILE_SECURITY_HEADERS,
                background=BackgroundTask(_unlink_file_quiet, tmp_name),
            )
        _unlink_file_quiet(tmp_name)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": (
                    "Unable to convert Word document to PDF. "
                    "Please download the file to view it."
                )
            },
        )

    return FileResponse(
        path=str(file_path),
        media_type=document.mime_type or "application/octet-stream",
        filename=document.filename,
        content_disposition_type="inline",
        headers=_FILE_SECURITY_HEADERS,
    )


@router.get("/documents/{document_id}/download")
def download_document(
    document_id: int,
    actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    """Download an in-scope document as an attachment."""
    document, err = _authorize_document_access(
        session, actor, document_id, client_permission="documents.read"
    )
    if err is not None:
        return err

    allowed_bases = _allowed_storage_bases(document)
    file_path = (_PROJECT_ROOT / document.file_path).resolve()
    if not any(_path_is_under(file_path, base) for base in allowed_bases):
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN, content={"error": "Access denied"}
        )
    if not file_path.exists():
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "File not found"}
        )

    return FileResponse(
        path=str(file_path),
        media_type=document.mime_type or "application/octet-stream",
        filename=document.filename,
        content_disposition_type="attachment",
        headers=_FILE_SECURITY_HEADERS,
    )


@router.put("/documents/{document_id}", response_model=DocumentMutationResponse)
def update_document(
    document_id: int,
    payload: DocumentUpdateRequest = Body(default_factory=DocumentUpdateRequest),
    actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    """Update metadata for an in-scope document."""
    document, err = _authorize_document_access(
        session, actor, document_id, client_permission="documents.upload"
    )
    if err is not None:
        return err

    if document.policy_rewrite_quote_id and payload.policy_id is not None:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"error": "Generated rewrite documents retain their policy revision link"},
        )

    if payload.policy_id is not None and document.client_customer_code:
        policy = session.get(models.PolicyTerm, payload.policy_id)
        if policy is None or policy.client_customer_code != document.client_customer_code:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": f"Policy {payload.policy_id} not found for client"},
            )

    try:
        updated = DocumentService.update_document_metadata(
            document_id=document_id,
            document_category_id=payload.document_category_id,
            notes=payload.notes,
            policy_id=payload.policy_id,
        )
    except ValueError as exc:
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"error": str(exc)})

    create_audit_log(
        db=db,
        operation="update",
        entity_type="document",
        entity_id=updated.id,
        changes={
            "category_id": payload.document_category_id,
            "policy_id": payload.policy_id,
            "notes": payload.notes,
        },
        note=f"Document updated: {updated.filename}",
    )
    session.commit()
    logger.info("documents.updated", document_id=updated.id, actor_id=actor.id)
    return {"message": "Document updated successfully", "document": updated.to_dict()}


@router.delete("/documents/{document_id}", response_model=DocumentMessageResponse)
def delete_document(
    document_id: int,
    actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    """Delete an in-scope document from the database and filesystem."""
    document, err = _authorize_document_access(
        session, actor, document_id, client_permission="documents.delete"
    )
    if err is not None:
        return err

    filename = document.filename
    client_code = document.client_customer_code
    pdf_version_path = document.pdf_version_path
    allowed_bases = _allowed_storage_bases(document)

    try:
        DocumentService.delete_document(document_id)
    except ValueError as exc:
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"error": str(exc)})

    # Clean up pre-generated PDF preview if not referenced by another row
    if pdf_version_path:
        still_used = session.execute(
            sa.select(sa.func.count(models.Document.id)).where(
                models.Document.pdf_version_path == pdf_version_path
            )
        ).scalar()
        if not still_used:
            resolved_pdf = (_PROJECT_ROOT / pdf_version_path).resolve()
            if any(_path_is_under(resolved_pdf, base) for base in allowed_bases):
                with contextlib.suppress(OSError):
                    if resolved_pdf.exists():
                        resolved_pdf.unlink()

    create_audit_log(
        db=db,
        operation="delete",
        entity_type="document",
        entity_id=document_id,
        changes={"filename": filename},
        note=f"Document deleted: {filename} (Client: {client_code})",
    )
    session.commit()
    logger.info("documents.deleted", document_id=document_id, actor_id=actor.id)
    return {"message": "Document deleted successfully"}


@router.post("/documents/{document_id}/reassign", response_model=DocumentReassignResponse)
def reassign_document_to_policy(
    document_id: int,
    payload: DocumentReassignRequest = Body(default_factory=DocumentReassignRequest),
    actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    """Reassign a client document to a policy folder or back to the general folder."""
    document, err = _authorize_document_access(
        session, actor, document_id, client_permission="documents.upload"
    )
    if err is not None:
        return err

    if document.policy_rewrite_quote_id:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"error": "Generated rewrite documents retain their policy revision link"},
        )

    target_policy_id = None if payload.policy_id in (None, 0) else payload.policy_id
    if target_policy_id is not None:
        policy = session.get(models.PolicyTerm, target_policy_id)
        if policy is None or policy.client_customer_code != document.client_customer_code:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": f"Policy {target_policy_id} not found for client"},
            )
        try:
            updated = DocumentService.update_document_metadata(
                document_id=document_id,
                policy_id=target_policy_id,
            )
        except ValueError as exc:
            return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"error": str(exc)})
    else:
        # Move back to the client's general folder and clear policy_id
        if document.document_type == "client" and document.client_customer_code:
            client = session.get(models.Account, document.client_customer_code)
            client_name_part = (
                (client.name or document.client_customer_code)
                if client
                else document.client_customer_code
            )
            new_dir = DocumentService.build_client_directory_path(
                client_customer_code=document.client_customer_code,
                client_name=client_name_part,
                policy_number=None,
            )
            DocumentService.ensure_directory(new_dir)
            old_path = (_PROJECT_ROOT / document.file_path).resolve()
            new_path = new_dir / document.stored_filename
            if old_path.exists() and old_path != new_path.resolve():
                shutil.move(str(old_path), str(new_path))
                DocumentService.set_file_permissions(new_path)
                with contextlib.suppress(OSError):
                    old_path.parent.rmdir()
            document.file_path = str(new_path.relative_to(_PROJECT_ROOT))
        document.policy_id = None
        updated = document

    create_audit_log(
        db=db,
        operation="update",
        entity_type="document",
        entity_id=updated.id,
        changes={"policy_id": target_policy_id, "file_path": updated.file_path},
        note=f"Reassigned document {updated.filename}",
    )
    session.commit()
    logger.info(
        "documents.reassigned",
        document_id=updated.id,
        policy_id=target_policy_id,
        actor_id=actor.id,
    )
    return {
        "message": "Document reassigned successfully",
        "document": updated.to_dict(),
        "new_path": updated.file_path,
    }


# =============================================================================
# BUSINESS / TAX RECEIPTS
# =============================================================================


@router.get("/business/documents", response_model=BusinessDocumentListResponse)
def list_business_documents(
    tax_year: int | None = Query(default=None),
    tax_category_id: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """List personal business/tax receipts belonging to the current user."""
    clamped_per_page = min(per_page, 500)
    stmt = sa.select(models.Document).where(
        models.Document.user_id == actor.id,
        models.Document.document_type == "business",
    )
    if tax_year is not None:
        stmt = stmt.where(sa.extract("year", models.Document.expense_date) == tax_year)
    if tax_category_id is not None:
        stmt = stmt.where(models.Document.tax_category_id == tax_category_id)

    total = int(
        session.execute(sa.select(sa.func.count()).select_from(stmt.subquery())).scalar() or 0
    )
    items = (
        session.execute(
            stmt.order_by(models.Document.expense_date.desc(), models.Document.id.desc())
            .offset((page - 1) * clamped_per_page)
            .limit(clamped_per_page)
        )
        .scalars()
        .all()
    )
    total_pages = math.ceil(total / clamped_per_page) if total else 0
    return {
        "data": [doc.to_dict() for doc in items],
        "total": total,
        "page": page,
        "per_page": clamped_per_page,
        "total_pages": total_pages,
    }


@router.post(
    "/business/documents",
    response_model=DocumentMutationResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_business_document(
    file: UploadFile | None = File(default=None),
    document_category_id: str | None = Form(default=None),
    tax_category_id: str | None = Form(default=None),
    expense_date: str | None = Form(default=None),
    expense_amount: str | None = Form(default=None),
    notes: str = Form(default=""),
    uploaded_by: str | None = Form(default=None),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Upload a personal business/tax receipt for the current user."""
    if file is None:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST, content={"error": "No file provided"}
        )

    try:
        _validate_upload_filename(file.filename)
    except ValueError as exc:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST, content={"error": str(exc)}
        )

    if not all((document_category_id, tax_category_id, expense_date, expense_amount)):
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST, content={"error": "Missing required fields"}
        )

    assert document_category_id is not None
    assert tax_category_id is not None
    assert expense_date is not None
    assert expense_amount is not None

    try:
        parsed_doc_cat = int(document_category_id)
        parsed_tax_cat = int(tax_category_id)
        parsed_amount = float(expense_amount)
    except ValueError:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Invalid numeric field in business document upload"},
        )

    try:
        document = DocumentService.save_business_receipt(
            file=_as_file_storage(file),
            user_id=actor.id,
            document_category_id=parsed_doc_cat,
            tax_category_id=parsed_tax_cat,
            expense_date=expense_date,
            expense_amount=parsed_amount,
            notes=notes,
            uploaded_by=uploaded_by or _actor_label(actor),
        )
    except ValueError as exc:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST, content={"error": str(exc)}
        )

    create_audit_log(
        db=db,
        operation="upload_business_document",
        entity_type="Document",
        entity_id=document.id,
        changes={"filename": document.filename, "expense_amount": expense_amount},
        note=f"Uploaded business receipt: {document.filename}",
    )
    session.commit()
    logger.info("documents.business.uploaded", document_id=document.id, actor_id=actor.id)
    return {"message": "Business document uploaded successfully", "document": document.to_dict()}


@router.get("/business/tax-summary", response_model=BusinessTaxSummaryResponse)
def get_tax_summary(
    tax_year: int | None = Query(default=None),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Summarize the current user's business/tax receipts by category for a year."""
    if tax_year is None:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "tax_year parameter required"},
        )

    rows = session.execute(
        sa.select(
            models.TaxCategory.id.label("tax_category_id"),
            models.TaxCategory.label.label("tax_category_name"),
            models.TaxCategory.value.label("category_value"),
            models.TaxCategory.category_group.label("category_group"),
            sa.func.count(models.Document.id).label("receipt_count"),
            sa.func.sum(models.Document.expense_amount).label("total_amount"),
        )
        .join(models.Document, models.Document.tax_category_id == models.TaxCategory.id)
        .where(
            models.Document.user_id == actor.id,
            models.Document.document_type == "business",
            sa.extract("year", models.Document.expense_date) == tax_year,
        )
        .group_by(
            models.TaxCategory.id,
            models.TaxCategory.label,
            models.TaxCategory.value,
            models.TaxCategory.category_group,
        )
    ).all()

    categories: list[dict[str, Any]] = []
    grand_total = 0.0
    total_receipts = 0
    for row in rows:
        amount = float(row.total_amount) if row.total_amount else 0.0
        count = int(row.receipt_count or 0)
        grand_total += amount
        total_receipts += count
        categories.append(
            {
                "tax_category": {
                    "id": row.tax_category_id,
                    "label": row.tax_category_name,
                    "value": row.category_value,
                    "category_group": row.category_group,
                },
                "receipt_count": count,
                "total_amount": amount,
            }
        )

    return {
        "tax_year": tax_year,
        "categories": categories,
        "grand_total": grand_total,
        "total_receipts": total_receipts,
    }


@router.get("/business/tax-export-data", response_model=BusinessTaxExportResponse)
def get_tax_export_data(
    tax_year: int | None = Query(default=None),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Return combined deductible budget items and business receipts for CSV export."""
    if tax_year is None:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "tax_year parameter required"},
        )

    budgets = (
        session.execute(
            sa.select(models.Budget).where(
                models.Budget.user_id == actor.id,
                models.Budget.year == tax_year,
                models.Budget.is_deductible.is_(True),
            )
        )
        .scalars()
        .all()
    )

    budget_aggregates: dict[str, dict[str, Any]] = {}
    for raw_budget in budgets:
        budget: Any = raw_budget
        total_amount = sum(float(m.amount) for m in budget.monthly_amounts if m.amount > 0)
        if total_amount <= 0:
            continue
        key = f"{budget.category}_{budget.tax_category_id}"
        if key not in budget_aggregates:
            budget_aggregates[key] = {
                "type": "budget",
                "tax_category_id": budget.tax_category_id,
                "tax_category_label": (
                    budget.tax_category.label if budget.tax_category else "Uncategorized"
                ),
                "tax_category_value": budget.tax_category.value if budget.tax_category else "",
                "category_group": (
                    budget.tax_category.category_group or "" if budget.tax_category else ""
                ),
                "date": f"{tax_year}-12-31",
                "description": f'{budget.category} - {budget.description or "Annual Budget"}',
                "amount": 0.0,
                "notes": "Aggregated annual budget",
                "source": "Budget Entry (Annual Total)",
            }
        budget_aggregates[key]["amount"] += total_amount

    budget_items = list(budget_aggregates.values())

    documents = (
        session.execute(
            sa.select(models.Document).where(
                models.Document.user_id == actor.id,
                models.Document.document_type == "business",
                sa.extract("year", models.Document.expense_date) == tax_year,
            )
        )
        .scalars()
        .all()
    )

    tax_cat_ids = {int(doc.tax_category_id) for doc in documents if doc.tax_category_id}
    tax_cat_map: dict[int, Any] = {}
    if tax_cat_ids:
        tax_cats = (
            session.execute(
                sa.select(models.TaxCategory).where(models.TaxCategory.id.in_(tax_cat_ids))
            )
            .scalars()
            .all()
        )
        tax_cat_map = {int(tc.id): tc for tc in tax_cats}

    document_items: list[dict[str, Any]] = []
    for doc in documents:
        tax_cat = tax_cat_map.get(int(doc.tax_category_id)) if doc.tax_category_id else None
        document_items.append(
            {
                "type": "document",
                "tax_category_id": doc.tax_category_id,
                "tax_category_label": tax_cat.label if tax_cat else "Uncategorized",
                "tax_category_value": tax_cat.value if tax_cat else "",
                "category_group": (tax_cat.category_group or "") if tax_cat else "",
                "date": doc.expense_date.isoformat() if doc.expense_date else "",
                "description": doc.filename,
                "amount": float(doc.expense_amount) if doc.expense_amount else 0.0,
                "notes": doc.notes or "",
                "source": "Receipt/Document",
            }
        )

    all_items = budget_items + document_items
    all_items.sort(key=lambda item: str(item["date"]))

    category_totals: dict[str, dict[str, Any]] = {}
    grand_total = 0.0
    for item in all_items:
        cat_label = str(item["tax_category_label"])
        if cat_label not in category_totals:
            category_totals[cat_label] = {
                "label": cat_label,
                "value": item["tax_category_value"],
                "category_group": item["category_group"],
                "budget_count": 0,
                "document_count": 0,
                "total_amount": 0.0,
            }
        amount = float(item["amount"])
        category_totals[cat_label]["total_amount"] += amount
        grand_total += amount
        if item["type"] == "budget":
            category_totals[cat_label]["budget_count"] += 1
        else:
            category_totals[cat_label]["document_count"] += 1

    return {
        "tax_year": tax_year,
        "items": all_items,
        "category_totals": list(category_totals.values()),
        "grand_total": grand_total,
        "total_items": len(all_items),
    }
