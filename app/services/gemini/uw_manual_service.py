"""Admin CRUD, folder scan, PDF replacement, and index sync for Underwriting Manuals."""

from __future__ import annotations

import contextlib
import uuid
from datetime import date
from pathlib import Path
from typing import Any

import sqlalchemy as sa
import structlog
from pypdf import PdfReader
from sqlalchemy.orm import Session

import models
from app.db import utc_now
from app.extensions import db
from app.services.gemini.uw_manual_index import (
    LINE_CATEGORY_LABELS,
    VALID_LINE_CATEGORIES,
    ManualMetadataOverride,
    extract_pdf_page_count,
    get_default_uw_index,
    get_uw_manuals_dir,
    infer_carrier_name,
    infer_line_category,
    infer_manual_title,
    match_carrier_name,
)
from app.utils.core.audit import create_audit_log
from app.utils.uploads import UploadedFile, secure_filename

logger = structlog.get_logger(__name__)

MAX_MANUAL_PDF_BYTES = 50 * 1024 * 1024  # 50 MB


class UnderwritingManualError(Exception):
    """Domain error for underwriting manual upload, validation, or management."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def _manuals_dir() -> Path:
    directory = get_uw_manuals_dir().resolve()
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _safe_manual_path(stored_filename: str) -> Path:
    base = _manuals_dir()
    candidate = (base / stored_filename).resolve()
    if candidate.parent != base:
        raise UnderwritingManualError("Invalid manual storage filename.", 409)
    return candidate


def load_manual_overrides(session: Session) -> dict[str, ManualMetadataOverride]:
    """Load DB-managed underwriting manual metadata keyed by ``stored_filename``."""
    rows = session.execute(sa.select(models.UnderwritingManual)).scalars().all()
    overrides: dict[str, ManualMetadataOverride] = {}
    for row in rows:
        overrides[row.stored_filename] = ManualMetadataOverride(
            manual_id=row.id,
            carrier=row.carrier_name,
            line_category=row.line_category,
            title=row.title,
            edition=row.edition,
            is_active=bool(row.is_active),
        )
    return overrides


def serialize_manual(
    session: Session,
    manual: models.UnderwritingManual,
    *,
    manuals_dir: Path | None = None,
) -> dict[str, Any]:
    base = manuals_dir or _manuals_dir()
    file_path = (base / manual.stored_filename).resolve()
    file_exists = file_path.parent == base and file_path.is_file()
    company = manual.insurance_company or (
        session.get(models.InsuranceCompany, manual.insurance_company_id)
        if manual.insurance_company_id
        else None
    )
    return {
        "id": manual.id,
        "insurance_company_id": manual.insurance_company_id,
        "insurance_company_name": company.name if company is not None else None,
        "carrier_name": manual.carrier_name,
        "line_category": manual.line_category,
        "line_category_label": LINE_CATEGORY_LABELS.get(manual.line_category, manual.line_category),
        "title": manual.title,
        "edition": manual.edition,
        "effective_date": manual.effective_date.isoformat() if manual.effective_date else None,
        "original_filename": manual.original_filename,
        "stored_filename": manual.stored_filename,
        "file_size": manual.file_size,
        "file_exists": file_exists,
        "page_count": manual.page_count,
        "chunk_count": manual.chunk_count,
        "is_active": bool(manual.is_active),
        "notes": manual.notes,
        "uploaded_by": manual.uploaded_by,
        "last_indexed_at": manual.last_indexed_at.isoformat() if manual.last_indexed_at else None,
        "created_at": manual.created_at.isoformat() if manual.created_at else None,
        "updated_at": manual.updated_at.isoformat() if manual.updated_at else None,
        "view_url": f"/api/assistant/manuals/{manual.id}/view",
        "admin_file_url": f"/api/admin/underwriting-manuals/{manual.id}/file",
    }


def sync_index_with_db(
    session: Session,
    *,
    force_rebuild: bool = False,
) -> dict[str, int]:
    """Ensure the BM25 index reflects DB metadata and sync page/chunk counts back to DB rows."""
    index = get_default_uw_index()
    overrides = load_manual_overrides(session)
    index.ensure_loaded(overrides, force_rebuild=force_rebuild)
    indexed_by_file = {info.filename: info for info in index.list_manuals(overrides)}

    rows = session.execute(sa.select(models.UnderwritingManual)).scalars().all()
    now = utc_now()
    changed = False
    for row in rows:
        info = indexed_by_file.get(row.stored_filename)
        if info is not None:
            if row.page_count != info.page_count or row.chunk_count != info.chunk_count or row.last_indexed_at is None:
                row.page_count = info.page_count
                row.chunk_count = info.chunk_count
                row.last_indexed_at = now
                changed = True
        elif not row.is_active and row.chunk_count != 0:
            row.chunk_count = 0
            changed = True

    if changed:
        session.commit()

    return index.stats(overrides)


def _match_insurance_company_id(session: Session, carrier_name: str) -> int | None:
    companies = session.execute(sa.select(models.InsuranceCompany)).scalars().all()
    target_lower = carrier_name.strip().lower()
    for comp in companies:
        if comp.name.strip().lower() == target_lower:
            return comp.id
    canonical = match_carrier_name(carrier_name)
    if canonical:
        for comp in companies:
            if match_carrier_name(comp.name) == canonical:
                return comp.id
    return None


def _resolve_carrier_and_company(
    session: Session,
    *,
    insurance_company_id: int | None,
    carrier_name: str | None,
) -> tuple[int | None, str]:
    cleaned_carrier = (carrier_name or "").strip()
    if insurance_company_id is not None:
        company = session.get(models.InsuranceCompany, insurance_company_id)
        if company is None:
            raise UnderwritingManualError("Selected insurance company was not found.", 422)
        if not cleaned_carrier:
            cleaned_carrier = match_carrier_name(company.name) or company.name
        return company.id, cleaned_carrier[:128]
    if not cleaned_carrier:
        raise UnderwritingManualError("Select a carrier or enter a carrier name.", 422)
    matched_id = _match_insurance_company_id(session, cleaned_carrier)
    return matched_id, cleaned_carrier[:128]


def _validate_and_save_pdf(uploaded_file: UploadedFile) -> tuple[str, Path, int, int]:
    """Validate uploaded PDF bytes, write safely to ``docs/uw/``, and return metadata."""
    original_name = (uploaded_file.filename or "").strip()
    if not original_name or not original_name.lower().endswith(".pdf"):
        raise UnderwritingManualError("Upload a valid PDF underwriting manual (.pdf).", 422)

    raw_bytes = uploaded_file.read()
    if not raw_bytes:
        raise UnderwritingManualError("The uploaded PDF file is empty.", 422)
    if len(raw_bytes) > MAX_MANUAL_PDF_BYTES:
        raise UnderwritingManualError("PDF manual exceeds the 50 MB size limit.", 422)
    if not raw_bytes[:5] == b"%PDF-":
        raise UnderwritingManualError("The uploaded file is not a valid PDF document.", 422)

    safe_orig = secure_filename(original_name) or "manual.pdf"
    if not safe_orig.lower().endswith(".pdf"):
        safe_orig = f"{safe_orig}.pdf"
    stem = Path(safe_orig).stem[:120].strip("._-") or "manual"
    stored_filename = f"{stem}_{uuid.uuid4().hex[:8]}.pdf"
    dest_path = _safe_manual_path(stored_filename)
    dest_path.write_bytes(raw_bytes)

    try:
        reader = PdfReader(str(dest_path))
        if reader.is_encrypted:
            reader.decrypt("")
        page_count = len(reader.pages)
        if page_count <= 0:
            raise UnderwritingManualError("The uploaded PDF contains no readable pages.", 422)
    except UnderwritingManualError:
        with contextlib.suppress(OSError):
            dest_path.unlink(missing_ok=True)
        raise
    except Exception as exc:
        with contextlib.suppress(OSError):
            dest_path.unlink(missing_ok=True)
        raise UnderwritingManualError(
            "Could not read the uploaded PDF. Make sure it is not password-locked or corrupted.",
            422,
        ) from exc

    return stored_filename, dest_path, len(raw_bytes), page_count


def list_admin_manuals(session: Session) -> dict[str, Any]:
    """Return all DB-tracked UW manuals, untracked folder PDFs, and index summary."""
    base = _manuals_dir()
    rows = list(
        session.execute(
            sa.select(models.UnderwritingManual).order_by(
                models.UnderwritingManual.is_active.desc(),
                models.UnderwritingManual.carrier_name.asc(),
                models.UnderwritingManual.line_category.asc(),
                models.UnderwritingManual.title.asc(),
            )
        )
        .scalars()
        .all()
    )

    tracked_filenames = {row.stored_filename for row in rows}
    untracked_files: list[dict[str, Any]] = []
    if base.is_dir():
        for entry in sorted(base.iterdir(), key=lambda p: p.name.lower()):
            if not entry.is_file() or entry.suffix.lower() != ".pdf":
                continue
            if entry.name in tracked_filenames:
                continue
            untracked_files.append(
                {
                    "filename": entry.name,
                    "file_size": entry.stat().st_size,
                    "inferred_carrier": infer_carrier_name(entry.name),
                    "inferred_line_category": infer_line_category(entry.name),
                    "inferred_title": infer_manual_title(entry.name),
                }
            )

    active_rows = [r for r in rows if r.is_active]
    return {
        "manuals": [serialize_manual(session, row, manuals_dir=base) for row in rows],
        "untracked_files": untracked_files,
        "summary": {
            "total_manuals": len(rows),
            "active_manuals": len(active_rows),
            "total_pages": sum(r.page_count for r in active_rows),
            "total_chunks": sum(r.chunk_count for r in active_rows),
            "untracked_count": len(untracked_files),
            "manuals_dir": str(base),
        },
    }


def scan_untracked_manuals(session: Session, actor: models.User) -> dict[str, Any]:
    """Register all untracked PDFs currently inside ``docs/uw/`` into the DB and reindex."""
    base = _manuals_dir()
    tracked_filenames = set(
        session.execute(sa.select(models.UnderwritingManual.stored_filename)).scalars().all()
    )

    imported: list[models.UnderwritingManual] = []
    errors: list[str] = []

    for entry in sorted(base.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_file() or entry.suffix.lower() != ".pdf":
            continue
        if entry.name in tracked_filenames:
            continue
        try:
            page_count = extract_pdf_page_count(entry)
        except Exception as exc:
            errors.append(f"{entry.name}: could not read PDF ({type(exc).__name__})")
            continue

        carrier = infer_carrier_name(entry.name)
        line_cat = infer_line_category(entry.name)
        title = infer_manual_title(entry.name)
        company_id = _match_insurance_company_id(session, carrier)

        row = models.UnderwritingManual(
            insurance_company_id=company_id,
            carrier_name=carrier,
            line_category=line_cat,
            title=title,
            original_filename=entry.name,
            stored_filename=entry.name,
            file_size=entry.stat().st_size,
            page_count=page_count,
            chunk_count=0,
            is_active=True,
            uploaded_by=actor.email or actor.username or "admin",
        )
        session.add(row)
        imported.append(row)

    if imported:
        session.flush()
        create_audit_log(
            db,
            operation="scan_import",
            entity_type="underwriting_manual",
            entity_id=imported[0].id,
            changes={
                "imported_count": len(imported),
                "filenames": [m.stored_filename for m in imported],
            },
            note=f"Registered {len(imported)} underwriting manual(s) from docs/uw/.",
        )
        session.commit()

    stats = sync_index_with_db(session, force_rebuild=False)
    return {
        "imported_count": len(imported),
        "manuals": [serialize_manual(session, row, manuals_dir=base) for row in imported],
        "errors": errors,
        "index_stats": stats,
    }


def upload_manual(
    session: Session,
    actor: models.User,
    uploaded_file: UploadedFile,
    *,
    insurance_company_id: int | None = None,
    carrier_name: str | None = None,
    line_category: str = "personal_auto",
    title: str | None = None,
    edition: str | None = None,
    effective_date: date | None = None,
    is_active: bool = True,
    notes: str | None = None,
) -> dict[str, Any]:
    if line_category not in VALID_LINE_CATEGORIES:
        raise UnderwritingManualError("Select a valid line category.", 422)

    company_id, resolved_carrier = _resolve_carrier_and_company(
        session,
        insurance_company_id=insurance_company_id,
        carrier_name=carrier_name,
    )

    stored_filename, dest_path, file_size, page_count = _validate_and_save_pdf(uploaded_file)
    original_filename = Path(uploaded_file.filename or stored_filename).name[:255]
    resolved_title = (title or "").strip()[:200] or infer_manual_title(original_filename)

    try:
        row = models.UnderwritingManual(
            insurance_company_id=company_id,
            carrier_name=resolved_carrier,
            line_category=line_category,
            title=resolved_title,
            edition=(edition or "").strip()[:64] or None,
            effective_date=effective_date,
            original_filename=original_filename,
            stored_filename=stored_filename,
            file_size=file_size,
            page_count=page_count,
            chunk_count=0,
            is_active=bool(is_active),
            notes=(notes or "").strip() or None,
            uploaded_by=actor.email or actor.username or "admin",
        )
        session.add(row)
        session.flush()
        create_audit_log(
            db,
            operation="create",
            entity_type="underwriting_manual",
            entity_id=row.id,
            changes={
                "carrier_name": row.carrier_name,
                "line_category": row.line_category,
                "title": row.title,
                "stored_filename": row.stored_filename,
            },
            note="Uploaded underwriting manual PDF.",
        )
        session.commit()
    except Exception:
        session.rollback()
        with contextlib.suppress(OSError):
            dest_path.unlink(missing_ok=True)
        raise

    sync_index_with_db(session, force_rebuild=False)
    session.refresh(row)
    return serialize_manual(session, row)


def update_manual(
    session: Session,
    actor: models.User,
    manual_id: int,
    *,
    insurance_company_id: int | None = None,
    carrier_name: str | None = None,
    line_category: str | None = None,
    title: str | None = None,
    edition: str | None = None,
    effective_date: date | None = None,
    is_active: bool | None = None,
    notes: str | None = None,
    fields_set: set[str],
) -> dict[str, Any]:
    row = session.get(models.UnderwritingManual, manual_id)
    if row is None:
        raise UnderwritingManualError("Underwriting manual not found.", 404)

    changes: dict[str, Any] = {}
    if "insurance_company_id" in fields_set or "carrier_name" in fields_set:
        next_comp_id = (
            insurance_company_id if "insurance_company_id" in fields_set else row.insurance_company_id
        )
        next_carrier = carrier_name if "carrier_name" in fields_set else row.carrier_name
        resolved_comp_id, resolved_carrier = _resolve_carrier_and_company(
            session,
            insurance_company_id=next_comp_id,
            carrier_name=next_carrier,
        )
        changes["carrier_name"] = {"before": row.carrier_name, "after": resolved_carrier}
        row.insurance_company_id = resolved_comp_id
        row.carrier_name = resolved_carrier

    if "line_category" in fields_set and line_category is not None:
        if line_category not in VALID_LINE_CATEGORIES:
            raise UnderwritingManualError("Select a valid line category.", 422)
        changes["line_category"] = {"before": row.line_category, "after": line_category}
        row.line_category = line_category

    if "title" in fields_set and title is not None:
        cleaned_title = title.strip()[:200]
        if not cleaned_title:
            raise UnderwritingManualError("Title cannot be blank.", 422)
        changes["title"] = {"before": row.title, "after": cleaned_title}
        row.title = cleaned_title

    if "edition" in fields_set:
        row.edition = (edition or "").strip()[:64] or None
        changes["edition"] = row.edition

    if "effective_date" in fields_set:
        row.effective_date = effective_date
        changes["effective_date"] = effective_date.isoformat() if effective_date else None

    if "is_active" in fields_set and is_active is not None:
        changes["is_active"] = {"before": row.is_active, "after": bool(is_active)}
        row.is_active = bool(is_active)

    if "notes" in fields_set:
        row.notes = (notes or "").strip() or None
        changes["notes"] = row.notes

    if changes:
        row.updated_at = utc_now()
        session.flush()
        create_audit_log(
            db,
            operation="update",
            entity_type="underwriting_manual",
            entity_id=row.id,
            changes=changes,
            note="Updated underwriting manual metadata.",
        )
        session.commit()
        sync_index_with_db(session, force_rebuild=False)
        session.refresh(row)

    return serialize_manual(session, row)


def replace_manual_file(
    session: Session,
    actor: models.User,
    manual_id: int,
    uploaded_file: UploadedFile,
    *,
    edition: str | None = None,
    effective_date: date | None = None,
) -> dict[str, Any]:
    row = session.get(models.UnderwritingManual, manual_id)
    if row is None:
        raise UnderwritingManualError("Underwriting manual not found.", 404)

    old_filename = row.stored_filename
    new_stored, new_path, file_size, page_count = _validate_and_save_pdf(uploaded_file)
    new_original = Path(uploaded_file.filename or new_stored).name[:255]

    try:
        row.original_filename = new_original
        row.stored_filename = new_stored
        row.file_size = file_size
        row.page_count = page_count
        row.chunk_count = 0
        if edition is not None:
            row.edition = edition.strip()[:64] or None
        if effective_date is not None:
            row.effective_date = effective_date
        row.uploaded_by = actor.email or actor.username or "admin"
        row.updated_at = utc_now()
        session.flush()
        create_audit_log(
            db,
            operation="replace_file",
            entity_type="underwriting_manual",
            entity_id=row.id,
            changes={
                "old_filename": old_filename,
                "new_filename": new_stored,
                "page_count": page_count,
            },
            note="Replaced underwriting manual PDF file.",
        )
        session.commit()
    except Exception:
        session.rollback()
        with contextlib.suppress(OSError):
            new_path.unlink(missing_ok=True)
        raise

    if old_filename and old_filename != new_stored:
        with contextlib.suppress(UnderwritingManualError, OSError):
            _safe_manual_path(old_filename).unlink(missing_ok=True)

    sync_index_with_db(session, force_rebuild=False)
    session.refresh(row)
    return serialize_manual(session, row)


def delete_manual(session: Session, actor: models.User, manual_id: int) -> None:
    row = session.get(models.UnderwritingManual, manual_id)
    if row is None:
        raise UnderwritingManualError("Underwriting manual not found.", 404)

    stored_filename = row.stored_filename
    title = row.title
    carrier = row.carrier_name
    session.delete(row)
    session.flush()
    create_audit_log(
        db,
        operation="delete",
        entity_type="underwriting_manual",
        entity_id=manual_id,
        changes={"carrier_name": carrier, "title": title, "stored_filename": stored_filename},
        note="Deleted underwriting manual.",
    )
    session.commit()

    if stored_filename:
        with contextlib.suppress(UnderwritingManualError, OSError):
            _safe_manual_path(stored_filename).unlink(missing_ok=True)

    sync_index_with_db(session, force_rebuild=False)


def resolve_manual_pdf(
    session: Session,
    manual_id: int,
    *,
    require_active: bool = True,
) -> tuple[models.UnderwritingManual, Path]:
    row = session.get(models.UnderwritingManual, manual_id)
    if row is None:
        raise UnderwritingManualError("Underwriting manual not found.", 404)
    if require_active and not row.is_active:
        raise UnderwritingManualError("Underwriting manual is inactive.", 404)
    path = _safe_manual_path(row.stored_filename)
    if not path.is_file():
        raise UnderwritingManualError("The PDF file for this manual is missing from storage.", 404)
    return row, path
