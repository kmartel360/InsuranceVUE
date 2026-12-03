"""FastAPI router for Inbound Email Intake (/api/emails/*).

Endpoints:
- ``POST /api/emails/parse``: Parse a dropped ``.eml``/``.msg`` file in memory and return
  ranked RBAC-scoped Account/Policy matches + contact enrichment hints.
- ``POST /api/emails/account-enrichment``: Return policies, members, duplicate check, and
  missing emails/phones for an account manually chosen via search-and-select.
- ``POST /api/emails/ingest``: Commit an inbound email (dropped file or pasted text) to
  ``EmailLog`` + ``ClientActivity``, archive the raw file in ``_emails/``, optionally
  enrich Account/Member contact info, and save checked attachments into ``Documents``.
- ``GET /api/emails/by-activity/{activity_id}``: Fetch the linked ``EmailLog`` for viewing
  an email directly from the Activities tab.
- ``GET /api/emails/{email_log_id}/raw``: Authorized download of the archived original
  ``.eml``/``.msg`` file for RIBO E&O verification.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any

import sqlalchemy as sa
from fastapi import Body, Depends, File, Form, UploadFile, status
from fastapi.responses import FileResponse, JSONResponse
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.orm import Session

import models
from app.fastapi_deps import get_db, require_permission
from app.routers.base import create_router
from app.schemas.email_intake import (
    EmailAccountEnrichmentRequest,
    EmailAccountEnrichmentResponse,
    EmailByActivityResponse,
    EmailIngestMetadata,
    EmailIngestResponse,
    EmailParseResponse,
)
from app.services.auth.permissions import user_has_permission
from app.services.auth.rbac import account_in_scope
from app.services.email.email_intake_service import (
    MAX_EMAIL_FILE_BYTES,
    EmailIntakeError,
    build_account_enrichment_context,
    ingest_email,
    match_email_to_accounts,
    parse_email_bytes,
)
from app.utils.documents.document_service import DocumentService
from app.validation.errors import pydantic_errors_to_dict

router = create_router(prefix="/api/emails", tags=["Email Intake"])

_RAW_DOWNLOAD_HEADERS: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "private, no-store",
}


def _error(message: str, status_code: int = 400, details: dict[str, Any] | None = None) -> JSONResponse:
    body: dict[str, Any] = {"success": False, "error": message, "message": message}
    if details:
        body["details"] = details
    return JSONResponse(status_code=status_code, content=body)


def _read_upload_bytes(upload: UploadFile) -> bytes:
    upload.file.seek(0)
    data = upload.file.read(MAX_EMAIL_FILE_BYTES + 1)
    if len(data) > MAX_EMAIL_FILE_BYTES:
        raise EmailIntakeError("Email file exceeds the 25 MB limit.", 413)
    return data


@router.post("/parse", response_model=EmailParseResponse)
def parse_dropped_email_route(
    file: UploadFile = File(...),
    current_customer_code: str | None = Form(default=None),
    current_quote_id: str | None = Form(default=None),
    actor: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    """Parse a dropped ``.eml`` or ``.msg`` file and suggest matching Accounts/Policies."""
    try:
        raw_bytes = _read_upload_bytes(file)
        parsed = parse_email_bytes(raw_bytes, file.filename or "message.eml")
        parsed_quote_id: int | None = None
        if current_quote_id and current_quote_id.strip().isdigit():
            parsed_quote_id = int(current_quote_id.strip())
        matches = match_email_to_accounts(
            session,
            actor,
            parsed,
            current_customer_code=(current_customer_code or "").strip() or None,
            current_quote_id=parsed_quote_id,
        )
    except EmailIntakeError as exc:
        return _error(str(exc), exc.status_code)

    return {
        "success": True,
        "parsed": {
            "from_name": parsed.from_name,
            "from_email": parsed.from_email,
            "to_emails": parsed.to_emails,
            "cc_emails": parsed.cc_emails,
            "subject": parsed.subject,
            "sent_at": parsed.sent_at.isoformat() if parsed.sent_at else None,
            "body_text": parsed.body_text,
            "message_id": parsed.message_id,
            "content_hash": parsed.content_hash,
            "signature_phones": parsed.signature_phones,
            "attachments": [
                {
                    "index": att.index,
                    "filename": att.filename,
                    "content_type": att.content_type,
                    "size": att.size,
                    "is_inline_signature_image": att.is_inline_signature_image,
                    "allowed_for_documents": att.allowed_for_documents,
                }
                for att in parsed.attachments
            ],
        },
        "matches": matches,
    }


@router.post("/account-enrichment", response_model=EmailAccountEnrichmentResponse)
def email_account_enrichment_route(
    payload: EmailAccountEnrichmentRequest = Body(...),
    actor: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    """Return policies, members, duplicate status, and missing contact info for a chosen account."""
    try:
        data = build_account_enrichment_context(
            session,
            actor,
            customer_code=payload.customer_code,
            candidate_emails=payload.candidate_emails,
            candidate_phones=payload.candidate_phones,
            message_id=payload.message_id,
            content_hash=payload.content_hash,
        )
    except EmailIntakeError as exc:
        return _error(str(exc), exc.status_code)
    return {"success": True, "data": data}


@router.post(
    "/ingest",
    response_model=EmailIngestResponse,
    status_code=status.HTTP_201_CREATED,
)
def ingest_email_route(
    metadata: str = Form(...),
    file: UploadFile | None = File(default=None),
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    """Log an inbound email to Activities + EmailLog, archive raw file, enrich contact, and file attachments."""
    try:
        raw_meta = json.loads(metadata)
        if not isinstance(raw_meta, dict):
            return _error("Metadata payload must be a JSON object.", 422)
        parsed_meta = EmailIngestMetadata.model_validate(raw_meta)
    except json.JSONDecodeError:
        return _error("Invalid JSON in metadata field.", 422)
    except PydanticValidationError as exc:
        return _error("Validation failed", 422, details=pydantic_errors_to_dict(exc))

    if parsed_meta.selected_attachments and not user_has_permission(actor, "documents.upload"):
        return _error("Missing required permission: documents.upload", 403)

    follow_up_obj: date | None = None
    if parsed_meta.follow_up_date:
        try:
            follow_up_obj = date.fromisoformat(parsed_meta.follow_up_date[:10])
        except ValueError:
            return _error("Invalid follow_up_date format (expected YYYY-MM-DD).", 422)

    manual_sent_dt: datetime | None = None
    if parsed_meta.manual_sent_at:
        try:
            manual_sent_dt = datetime.fromisoformat(
                parsed_meta.manual_sent_at.replace("Z", "+00:00")
            )
        except ValueError:
            manual_sent_dt = None

    try:
        raw_bytes = _read_upload_bytes(file) if file is not None else None
        raw_filename = file.filename if file is not None else None
        result = ingest_email(
            session,
            actor,
            customer_code=parsed_meta.customer_code,
            policy_id=parsed_meta.policy_id,
            raw_bytes=raw_bytes,
            raw_filename=raw_filename,
            manual_from_email=parsed_meta.manual_from_email,
            manual_from_name=parsed_meta.manual_from_name,
            manual_to_email=parsed_meta.manual_to_email,
            manual_subject=parsed_meta.manual_subject,
            manual_body_text=parsed_meta.manual_body_text,
            manual_sent_at=manual_sent_dt,
            activity_title=parsed_meta.activity_title,
            activity_status=parsed_meta.activity_status,
            activity_priority=parsed_meta.activity_priority,
            follow_up_date=follow_up_obj,
            broker_notes=parsed_meta.broker_notes,
            selected_attachments=[a.model_dump() for a in parsed_meta.selected_attachments],
            contact_update=(
                parsed_meta.contact_update.model_dump()
                if parsed_meta.contact_update is not None
                else None
            ),
        )
    except EmailIntakeError as exc:
        session.rollback()
        return _error(str(exc), exc.status_code)

    return {"success": True, **result}


@router.get("/by-activity/{activity_id}", response_model=EmailByActivityResponse)
def get_email_by_activity_route(
    activity_id: int,
    actor: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    """Return the ``EmailLog`` linked to a specific activity (for the Activities tab reader)."""
    activity = session.get(models.ClientActivity, activity_id)
    if activity is None:
        return _error("Activity not found.", 404)
    if activity.client_customer_code:
        account = session.get(models.Account, activity.client_customer_code)
        if account is None or not account_in_scope(actor, account):
            return _error("Activity not found.", 404)

    log = (
        session.execute(
            sa.select(models.EmailLog)
            .where(models.EmailLog.activity_id == activity_id)
            .order_by(models.EmailLog.id.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )
    return {"success": True, "email_log": log.to_dict() if log is not None else None}


@router.get("/{email_log_id}/raw")
def download_raw_email_route(
    email_log_id: int,
    actor: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    """Download the archived original ``.eml`` or ``.msg`` file for an in-scope email log."""
    log = session.get(models.EmailLog, email_log_id)
    if log is None or not log.raw_file_path:
        return _error("Archived email file not found.", 404)

    if log.customer_code:
        account = session.get(models.Account, log.customer_code)
        if account is None or not account_in_scope(actor, account):
            return _error("Archived email file not found.", 404)
    elif log.user_id != actor.id:
        return _error("Archived email file not found.", 404)

    resolved = DocumentService.resolve_stored_path(log.raw_file_path)
    allowed_bases = DocumentService.allowed_storage_bases(include_instance=False)
    if not any(DocumentService.path_is_under(resolved, base) for base in allowed_bases):
        return _error("Access denied.", 403)
    if not resolved.is_file():
        return _error("Archived email file is missing on disk.", 404)

    download_name = (log.raw_filename or resolved.name).replace('"', "")
    media_type = (
        "application/vnd.ms-outlook"
        if download_name.lower().endswith(".msg")
        else "message/rfc822"
    )
    return FileResponse(
        path=str(resolved),
        media_type=media_type,
        filename=download_name,
        content_disposition_type="attachment",
        headers=_RAW_DOWNLOAD_HEADERS,
    )
