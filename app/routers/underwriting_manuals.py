"""Admin FastAPI router for managing insurer Underwriting Manual PDFs."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from fastapi import Depends, File, Form, Query, UploadFile, status
from fastapi.responses import FileResponse, JSONResponse
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.orm import Session

import models
from app.fastapi_deps import get_db, require_admin
from app.routers.base import create_router
from app.schemas.underwriting_manuals import (
    UnderwritingManualDeleteEnvelope,
    UnderwritingManualEnvelope,
    UnderwritingManualListEnvelope,
    UnderwritingManualReindexEnvelope,
    UnderwritingManualScanEnvelope,
    UnderwritingManualUpdateRequest,
    UnderwritingManualUploadMetadata,
)
from app.services.gemini import uw_manual_service
from app.services.gemini.uw_manual_service import UnderwritingManualError
from app.utils.uploads import UploadedFile
from app.validation.errors import pydantic_errors_to_dict

router = create_router(
    prefix="/api/admin/underwriting-manuals",
    tags=["Underwriting Manuals"],
)


def _error(message: str, status_code: int, *, details: dict[str, Any] | None = None) -> JSONResponse:
    content: dict[str, Any] = {"success": False, "error": message, "message": message}
    if details is not None:
        content["details"] = details
    return JSONResponse(status_code=status_code, content=content)


@router.get("", response_model=UnderwritingManualListEnvelope)
def list_underwriting_manuals_route(
    _admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    return {"success": True, "data": uw_manual_service.list_admin_manuals(session)}


@router.post(
    "",
    response_model=UnderwritingManualEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def upload_underwriting_manual_route(
    file: UploadFile | None = File(default=None),
    metadata: str | None = Form(default=None),
    admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    if file is None:
        return _error("Choose a PDF underwriting manual to upload.", 400)
    try:
        raw_meta = json.loads(metadata or "{}")
    except (TypeError, ValueError):
        return _error("Manual metadata must be valid JSON.", 422)
    try:
        validated = UnderwritingManualUploadMetadata.model_validate(raw_meta)
    except PydanticValidationError as exc:
        return _error(
            "Invalid underwriting manual metadata.",
            422,
            details=pydantic_errors_to_dict(exc),
        )

    try:
        created = uw_manual_service.upload_manual(
            session,
            admin,
            UploadedFile.from_upload_file(file),
            insurance_company_id=validated.insurance_company_id,
            carrier_name=validated.carrier_name,
            line_category=validated.line_category,
            title=validated.title,
            edition=validated.edition,
            effective_date=validated.effective_date,
            is_active=validated.is_active,
            notes=validated.notes,
        )
    except UnderwritingManualError as exc:
        session.rollback()
        return _error(str(exc), exc.status_code)
    return {"success": True, "data": created}


@router.post("/scan", response_model=UnderwritingManualScanEnvelope)
def scan_underwriting_manuals_route(
    admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        data = uw_manual_service.scan_untracked_manuals(session, admin)
    except UnderwritingManualError as exc:
        session.rollback()
        return _error(str(exc), exc.status_code)
    return {"success": True, "data": data}


@router.post("/reindex", response_model=UnderwritingManualReindexEnvelope)
def reindex_underwriting_manuals_route(
    _admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    stats = uw_manual_service.sync_index_with_db(session, force_rebuild=True)
    return {"success": True, "data": stats}


@router.patch("/{manual_id}", response_model=UnderwritingManualEnvelope)
def update_underwriting_manual_route(
    manual_id: int,
    payload: UnderwritingManualUpdateRequest,
    admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        updated = uw_manual_service.update_manual(
            session,
            admin,
            manual_id,
            insurance_company_id=payload.insurance_company_id,
            carrier_name=payload.carrier_name,
            line_category=payload.line_category,
            title=payload.title,
            edition=payload.edition,
            effective_date=payload.effective_date,
            is_active=payload.is_active,
            notes=payload.notes,
            fields_set=set(payload.model_fields_set),
        )
    except UnderwritingManualError as exc:
        session.rollback()
        return _error(str(exc), exc.status_code)
    return {"success": True, "data": updated}


@router.post("/{manual_id}/replace", response_model=UnderwritingManualEnvelope)
def replace_underwriting_manual_file_route(
    manual_id: int,
    file: UploadFile | None = File(default=None),
    edition: str | None = Form(default=None),
    effective_date: str | None = Form(default=None),
    admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    if file is None:
        return _error("Choose a replacement PDF file.", 400)
    parsed_date: date | None = None
    if effective_date and effective_date.strip():
        try:
            parsed_date = date.fromisoformat(effective_date.strip()[:10])
        except ValueError:
            return _error("Effective date must be YYYY-MM-DD.", 422)
    try:
        updated = uw_manual_service.replace_manual_file(
            session,
            admin,
            manual_id,
            UploadedFile.from_upload_file(file),
            edition=edition,
            effective_date=parsed_date,
        )
    except UnderwritingManualError as exc:
        session.rollback()
        return _error(str(exc), exc.status_code)
    return {"success": True, "data": updated}


@router.delete("/{manual_id}", response_model=UnderwritingManualDeleteEnvelope)
def delete_underwriting_manual_route(
    manual_id: int,
    admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        uw_manual_service.delete_manual(session, admin, manual_id)
    except UnderwritingManualError as exc:
        session.rollback()
        return _error(str(exc), exc.status_code)
    return {"success": True, "message": "Underwriting manual deleted."}


@router.get("/{manual_id}/file")
def view_admin_underwriting_manual_file_route(
    manual_id: int,
    download: bool = Query(default=False),
    _admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        manual, path = uw_manual_service.resolve_manual_pdf(
            session, manual_id, require_active=False
        )
    except UnderwritingManualError as exc:
        return _error(str(exc), exc.status_code)
    disposition = "attachment" if download else "inline"
    safe_name = str(manual.original_filename or path.name).replace('"', "")
    return FileResponse(
        path=path,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disposition}; filename="{safe_name}"',
            "Access-Control-Expose-Headers": "Content-Disposition",
            "Cache-Control": "no-store",
        },
    )
