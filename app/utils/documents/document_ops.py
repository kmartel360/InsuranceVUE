"""
Shared Document Operations
==========================
Single source of truth for scanning, importing, and merging client/policy
documents on disk. Used by both ``app/routers/documents.py`` (account-level)
and ``app/routers/policy_rewrite_documents.py`` (policy-level) so filesystem
security checks, MIME inference, PDF conversion, and collision-safe naming
stay 100% consistent across the application.
"""

from __future__ import annotations

import contextlib
import logging
import os
import tempfile
import uuid
from datetime import date
from pathlib import Path
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Session

import models
from app.utils.core.settings_service import app_now
from app.utils.documents.document_service import DocumentService
from app.utils.documents.pdf_conversion import convert_docx_to_pdf, convert_image_to_pdf
from app.utils.uploads import secure_filename

logger = logging.getLogger(__name__)

IGNORED_SCAN_FILENAMES: frozenset[str] = frozenset({"thumbs.db", "desktop.ini"})
IGNORED_SCAN_DIRS: frozenset[str] = frozenset({"_emails"})

IMPORTABLE_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".pdf",
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
        ".jpg",
        ".jpeg",
        ".png",
        ".gif",
        ".bmp",
        ".tif",
        ".tiff",
        ".webp",
        ".txt",
        ".csv",
    }
)


def validate_import_filename(filename: str | None) -> tuple[str, str]:
    """Validate an imported filename and extension; raises ValueError on failure."""
    if not filename:
        raise ValueError("No file selected")
    safe_name = secure_filename(filename)
    if not safe_name:
        raise ValueError("Invalid filename")
    _root, ext = os.path.splitext(safe_name)
    if ext.lower() not in IMPORTABLE_EXTENSIONS:
        raise ValueError(
            f'File type "{ext}" is not allowed. '
            f'Allowed types: {", ".join(sorted(IMPORTABLE_EXTENSIONS))}'
        )
    return safe_name, ext.lower()


def collect_tracked_client_paths(session: Session, customer_code: str) -> set[Path]:
    """Return all resolved ``file_path`` and ``pdf_version_path`` values tracked for a client."""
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
    tracked_resolved: set[Path] = set()
    for doc in tracked_docs:
        if doc.file_path:
            tracked_resolved.add(DocumentService.resolve_stored_path(str(doc.file_path)))
        if doc.pdf_version_path:
            tracked_resolved.add(DocumentService.resolve_stored_path(str(doc.pdf_version_path)))
    return tracked_resolved


def scan_untracked_files(
    candidate_dirs: list[Path],
    tracked_resolved: set[Path],
    *,
    excluded_top_subdirs: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Walk *candidate_dirs* and return metadata for files not yet tracked in the DB."""
    untracked_files: list[dict[str, Any]] = []
    seen_resolved: set[Path] = set()
    excluded = excluded_top_subdirs or set()

    for base_dir in candidate_dirs:
        if not base_dir.exists():
            continue

        for root, dirs, files in os.walk(base_dir):
            root_path = Path(root)
            rel_parts = root_path.relative_to(base_dir).parts
            if not rel_parts:
                dirs[:] = [
                    d
                    for d in dirs
                    if d not in excluded and d not in IGNORED_SCAN_DIRS and not d.startswith(".")
                ]
            else:
                dirs[:] = [
                    d for d in dirs if d not in IGNORED_SCAN_DIRS and not d.startswith(".")
                ]

            for filename in sorted(files):
                if filename.startswith(".") or filename.lower() in IGNORED_SCAN_FILENAMES:
                    continue
                file_path = (root_path / filename).resolve()
                if file_path in tracked_resolved or file_path in seen_resolved:
                    continue
                seen_resolved.add(file_path)

                untracked_files.append(
                    {
                        "filename": filename,
                        "file_path": DocumentService.to_stored_path(file_path),
                        "file_size": os.path.getsize(file_path),
                        "mime_type": DocumentService.resolve_safe_mime_type(
                            file_path.suffix, file_path
                        ),
                    }
                )

    return untracked_files


def import_untracked_files(
    session: Session,
    *,
    customer_code: str,
    allowed_dirs: list[Path],
    files: list[Any],
    actor_label: str,
    policy_quote_id: int | None = None,
    outside_dir_label: str = "client directory",
) -> tuple[list[Any], list[str]]:
    """Validate and register untracked files inside *allowed_dirs*.

    Adds new :class:`models.Document` instances to *session* without committing.
    Returns ``(imported_documents, error_messages)``.
    """
    imported_docs: list[Any] = []
    errors: list[str] = []

    for item in files:
        try:
            full_path = DocumentService.resolve_stored_path(item.file_path)
            if not any(DocumentService.path_is_under(full_path, d) for d in allowed_dirs):
                errors.append(f"Path outside {outside_dir_label}: {item.filename}")
                continue

            safe_disk_name = validate_import_filename(full_path.name)
            safe_display_name = validate_import_filename(item.filename)

            if not full_path.is_file():
                errors.append(f"File not found: {safe_display_name}")
                continue

            normalized_rel = DocumentService.to_stored_path(full_path)
            existing = session.execute(
                sa.select(models.Document).where(
                    sa.or_(
                        models.Document.file_path == item.file_path,
                        models.Document.file_path == normalized_rel,
                    )
                )
            ).scalars().first()
            if existing is not None:
                errors.append(f"Already imported: {safe_display_name}")
                continue

            category = session.get(models.DocumentCategory, item.document_category_id)
            if (
                category is None
                or getattr(category, "is_active", True) is False
                or getattr(category, "category_type", "client_document") != "client_document"
            ):
                errors.append(
                    f"Category {item.document_category_id} is unavailable for {safe_display_name}"
                )
                continue

            target_quote_id = (
                policy_quote_id
                if policy_quote_id is not None
                else getattr(item, "policy_id", None)
            )
            doc: Any = models.Document(
                document_type="client",
                client_customer_code=customer_code,
                policy_rewrite_quote_id=target_quote_id,
                document_category_id=item.document_category_id,
                filename=safe_display_name,
                stored_filename=safe_disk_name,
                file_path=normalized_rel,
                file_size=os.path.getsize(full_path),
                mime_type=DocumentService.resolve_safe_mime_type(full_path.suffix, full_path),
                uploaded_by=actor_label,
                uploaded_at=app_now().date(),
                notes=item.notes,
            )
            session.add(doc)
            imported_docs.append(doc)
        except ValueError as exc:
            errors.append(f"Invalid file {item.filename}: {exc}")
        except Exception as exc:
            errors.append(f"Error importing {item.filename}: {exc}")

    return imported_docs, errors


def is_mergeable_document(mime_type: str | None, filename: str) -> bool:
    """Return True if a document's MIME type or extension is supported for PDF merging."""
    mime_lower = (mime_type or "").lower()
    file_ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    return (
        "pdf" in mime_lower
        or file_ext == "pdf"
        or ("image" in mime_lower and file_ext in ("jpg", "jpeg", "png"))
        or file_ext in ("jpg", "jpeg", "png")
        or ("wordprocessingml" in mime_lower or file_ext in ("docx", "doc"))
    )


def merge_items_to_pdf(
    items: list[dict[str, Any]],
    *,
    output_dir: Path,
    output_filename: str,
    uuid_hex_len: int = 12,
) -> tuple[Path, str]:
    """Merge validated ``items`` (``{doc, path, mime_type, extension}``) into one collision-safe PDF.

    Writes the merged PDF inside *output_dir* with a random UUID suffix and
    applies managed file permissions. Cleans up any temporary conversion files.

    Returns ``(output_path, stored_filename)``.
    Raises ``RuntimeError`` if an individual item fails conversion/appending.
    """
    from pypdf import PdfWriter

    temp_files: list[str] = []
    try:
        merger = PdfWriter()
        try:
            for item in items:
                mime_lower = item["mime_type"]
                ext = item["extension"]
                if "pdf" in mime_lower or ext == "pdf":
                    pdf_to_add = str(item["path"])
                elif "image" in mime_lower or ext in ("jpg", "jpeg", "png"):
                    with tempfile.NamedTemporaryFile(mode="wb", suffix=".pdf", delete=False) as tmp:
                        tmp_name = tmp.name
                    temp_files.append(tmp_name)
                    if not convert_image_to_pdf(item["path"], tmp_name):
                        raise RuntimeError(f"Failed to convert image {item['doc'].filename} to PDF")
                    pdf_to_add = tmp_name
                elif "wordprocessingml" in mime_lower or ext in ("docx", "doc"):
                    with tempfile.NamedTemporaryFile(mode="wb", suffix=".pdf", delete=False) as tmp:
                        tmp_name = tmp.name
                    temp_files.append(tmp_name)
                    if not convert_docx_to_pdf(item["path"], tmp_name):
                        raise RuntimeError(
                            f"Failed to convert Word document {item['doc'].filename} to PDF."
                        )
                    pdf_to_add = tmp_name
                else:
                    raise RuntimeError(f"Unsupported file type: {mime_lower or ext}")

                merger.append(pdf_to_add)

            DocumentService.ensure_directory(output_dir)
            name_without_ext = output_filename.rsplit(".", 1)[0]
            stored_filename = f"{name_without_ext}_{uuid.uuid4().hex[:uuid_hex_len]}.pdf"
            output_path = output_dir / stored_filename

            with open(output_path, "wb") as output_file:
                merger.write(output_file)
            DocumentService.set_file_permissions(output_path)
        finally:
            merger.close()
        return output_path, stored_filename
    finally:
        for temp_file in temp_files:
            with contextlib.suppress(OSError):
                if os.path.exists(temp_file):
                    os.remove(temp_file)
