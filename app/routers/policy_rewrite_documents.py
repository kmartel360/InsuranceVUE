"""FastAPI router for Policy Rewrite Document Templates, Proposals, Liability Slips & Generation.

Replaces the legacy Flask ``app/api/policy_rewrite_documents.py`` blueprint.
"""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
import uuid
from datetime import date
from pathlib import Path
from typing import Annotated, Any

import sqlalchemy as sa
from fastapi import Body, Depends, File, Form, Query, Response, UploadFile, status
from fastapi.responses import FileResponse, JSONResponse
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import models
from app.extensions import db
from app.fastapi_deps import get_db, require_admin, require_permission
from app.observability import error_location, get_logger
from app.routers.base import create_router
from app.schemas.policy_rewrite_documents import (
    RewriteAccountCertificatesListEnvelope,
    RewriteAutoBinderGenerateRequest,
    RewriteAutoRemarksPrintQuery,
    RewriteCertificateBatchReissueEnvelope,
    RewriteCertificateBatchReissueRequest,
    RewriteCertificateDeliverEnvelope,
    RewriteCertificateDeliverRequest,
    RewriteCertificateEnvelope,
    RewriteCertificateUpdateRequest,
    RewriteCommercialLiabilityCertGenerateRequest,
    RewriteCommercialVehicleSupplementGenerateRequest,
    RewriteDocumentFieldCatalogueEnvelope,
    RewriteDocumentFieldCatalogueQuery,
    RewriteDocumentFieldQuery,
    RewriteDocumentGenerateRequest,
    RewriteDocumentTemplateCreateRequest,
    RewriteDocumentTemplateDetailEnvelope,
    RewriteDocumentTemplateEnvelope,
    RewriteDocumentTemplateQuery,
    RewriteDocumentTemplatesListEnvelope,
    RewriteDocumentTemplateUpdateRequest,
    RewriteGeneratedDocumentEnvelope,
    RewriteHomeBinderGenerateRequest,
    RewriteLiabilitySlipsGenerateRequest,
    RewritePolicyChangeLetterGenerateRequest,
    RewritePolicyDocumentImportEnvelope,
    RewritePolicyDocumentImportRequest,
    RewritePolicyDocumentScanEnvelope,
    RewritePolicyMergeDocumentsRequest,
    RewriteQuoteCertificatesListEnvelope,
    RewriteQuoteDocumentFieldsEnvelope,
    RewriteQuoteDocumentsListEnvelope,
    RewriteQuoteEmailDraftEnvelope,
    RewriteQuoteProposalQuery,
    RewriteTemplateTestPreviewRequest,
    RewriteTemplateTestSourcesEnvelope,
    RewriteTemplateTestSourcesQuery,
)
from app.services.auth.rate_limit import rate_limit
from app.services.auth.rbac import account_in_scope, user_is_admin
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_documents import certificate_service, service
from app.services.policy.rewrite_documents.auto_binder import generate_auto_binder
from app.services.policy.rewrite_documents.auto_quote_proposal import (
    get_auto_quote_proposal_email_draft,
    print_auto_quote_proposal,
)
from app.services.policy.rewrite_documents.auto_remarks import print_auto_remarks
from app.services.policy.rewrite_documents.commercial_liability_cert import (
    generate_and_track_commercial_liability_cert,
)
from app.services.policy.rewrite_documents.commercial_vehicle_supplement import (
    generate_commercial_vehicle_supplement,
)
from app.services.policy.rewrite_documents.home_binder import generate_home_binder
from app.services.policy.rewrite_documents.home_quote_proposal import (
    get_home_quote_proposal_email_draft,
    print_home_quote_proposal,
)
from app.services.policy.rewrite_documents.liability_slips import generate_liability_slips
from app.services.policy.rewrite_documents.policy_change_letter import (
    generate_policy_change_letter,
)
from app.utils.core.audit import create_audit_log
from app.utils.documents.document_service import DocumentService
from app.utils.documents.pdf_conversion import convert_docx_to_pdf, convert_image_to_pdf
from app.utils.uploads import UploadedFile, secure_filename
from app.validation.errors import pydantic_errors_to_dict

logger = get_logger(__name__)

router = create_router(prefix="/api", tags=["Policy Rewrite Documents"])

_QUOTE_BASE = "/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}"


def _error_response(
    message: str,
    status_code: int,
    *,
    label: str = "Policy rewrite request failed",
    details: dict[str, Any] | None = None,
) -> JSONResponse:
    content: dict[str, Any] = {"success": False, "error": label, "message": message}
    if details is not None:
        content["details"] = details
    return JSONResponse(status_code=status_code, content=content)


def _pdf_response(pdf_stream: Any, filename: str, *, inline: bool = False) -> Response:
    disposition = "inline" if inline else "attachment"
    safe_name = filename.replace('"', "")
    return Response(
        content=pdf_stream.getvalue(),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disposition}; filename="{safe_name}"',
            "Access-Control-Expose-Headers": "Content-Disposition",
            "Cache-Control": "no-store",
        },
    )


def _scoped_account_quote(
    session: Session,
    *,
    user: models.User,
    customer_code: str,
    quote_id: int,
) -> tuple[Any | None, Any | None]:
    account = session.get(models.Account, customer_code)
    if account is None or not account_in_scope(user, account):
        return None, None
    quote = session.execute(
        sa.select(models.PolicyRewriteQuote).where(
            models.PolicyRewriteQuote.id == quote_id,
            models.PolicyRewriteQuote.client_customer_code == customer_code,
        )
    ).scalar_one_or_none()
    if quote is None:
        return None, None
    return account, quote


def _resolve_revision_or_cancellation(
    session: Session,
    *,
    quote: Any,
    revision_id: int | None,
    cancellation_id: int | None,
) -> tuple[Any | None, Any | None, JSONResponse | None]:
    if (revision_id is None) == (cancellation_id is None):
        return (
            None,
            None,
            _error_response(
                "Select exactly one revision or cancellation.",
                422,
                label="Validation failed",
            ),
        )
    if revision_id is not None:
        revision = session.execute(
            sa.select(models.PolicyRewriteRevision).where(
                models.PolicyRewriteRevision.id == revision_id,
                models.PolicyRewriteRevision.quote_id == quote.id,
            )
        ).scalar_one_or_none()
        if revision is None:
            return None, None, _error_response("Policy revision not found.", 404)
        return revision, None, None
    cancellation = session.execute(
        sa.select(models.PolicyRewriteCancellation).where(
            models.PolicyRewriteCancellation.id == cancellation_id,
            models.PolicyRewriteCancellation.quote_id == quote.id,
        )
    ).scalar_one_or_none()
    if cancellation is None:
        return None, None, _error_response("Policy cancellation not found.", 404)
    return None, cancellation, None


# ---------------------------------------------------------------------------
# Quote Proposals, Remarks & Email Drafts
# ---------------------------------------------------------------------------


@router.get(
    _QUOTE_BASE + "/auto-remarks",
    responses={200: {"content": {"application/pdf": {}}}},
)
def download_auto_remarks_route(
    customer_code: str,
    quote_id: int,
    query: Annotated[RewriteAutoRemarksPrintQuery, Query()],
    user: models.User = Depends(require_permission("documents.read")),
    session: Session = Depends(get_db),
) -> Response:
    account, quote = _scoped_account_quote(
        session, user=user, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)
    revision = None
    if query.revision_id is not None:
        revision, _cancellation, err = _resolve_revision_or_cancellation(
            session, quote=quote, revision_id=query.revision_id, cancellation_id=None
        )
        if err is not None:
            return err
    try:
        output = print_auto_remarks(
            quote,
            revision=revision,
            saved_quote=query.saved_quote,
            version=query.version,
        )
    except PolicyRewriteQuoteError as error:
        return _error_response(str(error), error.status_code)
    except Exception:
        logger.exception("rewrite.documents.auto_remarks_failed", quote_id=quote.id)
        return _error_response("The application remarks could not be printed.", 500)
    return _pdf_response(output, f"Auto Application Remarks - Quote {quote.id}.pdf", inline=False)


@router.get(
    _QUOTE_BASE + "/auto-quote-proposal",
    responses={200: {"content": {"application/pdf": {}}}},
)
def download_auto_quote_proposal_route(
    customer_code: str,
    quote_id: int,
    query: Annotated[RewriteQuoteProposalQuery, Query()],
    user: models.User = Depends(require_permission("documents.read")),
    session: Session = Depends(get_db),
) -> Response:
    account, quote = _scoped_account_quote(
        session, user=user, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)
    revision = None
    if query.revision_id is not None:
        revision, _cancellation, err = _resolve_revision_or_cancellation(
            session, quote=quote, revision_id=query.revision_id, cancellation_id=None
        )
        if err is not None:
            return err
    try:
        output, filename = print_auto_quote_proposal(
            quote,
            revision=revision,
            saved_quote=query.revision_id is None,
            version=query.version,
        )
    except PolicyRewriteQuoteError as error:
        return _error_response(str(error), error.status_code)
    except Exception:
        logger.exception("rewrite.documents.auto_proposal_failed", quote_id=quote.id)
        return _error_response("The quote proposal PDF could not be generated.", 500)
    return _pdf_response(output, filename, inline=query.inline)


@router.get(
    _QUOTE_BASE + "/auto-quote-proposal/email-draft",
    response_model=RewriteQuoteEmailDraftEnvelope,
)
def auto_quote_proposal_email_draft_route(
    customer_code: str,
    quote_id: int,
    query: Annotated[RewriteQuoteProposalQuery, Query()],
    user: models.User = Depends(require_permission("documents.read")),
    session: Session = Depends(get_db),
) -> Any:
    account, quote = _scoped_account_quote(
        session, user=user, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)
    revision = None
    if query.revision_id is not None:
        revision, _cancellation, err = _resolve_revision_or_cancellation(
            session, quote=quote, revision_id=query.revision_id, cancellation_id=None
        )
        if err is not None:
            return err
    try:
        draft = get_auto_quote_proposal_email_draft(
            quote,
            revision=revision,
            saved_quote=query.revision_id is None,
            version=query.version,
        )
    except PolicyRewriteQuoteError as error:
        return _error_response(str(error), error.status_code)
    except Exception:
        logger.exception("rewrite.documents.auto_email_draft_failed", quote_id=quote.id)
        return _error_response("The quote email draft could not be generated.", 500)
    return {"success": True, "data": draft}


@router.get(
    _QUOTE_BASE + "/home-quote-proposal",
    responses={200: {"content": {"application/pdf": {}}}},
)
def download_home_quote_proposal_route(
    customer_code: str,
    quote_id: int,
    query: Annotated[RewriteQuoteProposalQuery, Query()],
    user: models.User = Depends(require_permission("documents.read")),
    session: Session = Depends(get_db),
) -> Response:
    account, quote = _scoped_account_quote(
        session, user=user, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)
    revision = None
    if query.revision_id is not None:
        revision, _cancellation, err = _resolve_revision_or_cancellation(
            session, quote=quote, revision_id=query.revision_id, cancellation_id=None
        )
        if err is not None:
            return err
    try:
        output, filename = print_home_quote_proposal(
            quote,
            revision=revision,
            saved_quote=query.revision_id is None,
            version=query.version,
        )
    except PolicyRewriteQuoteError as error:
        return _error_response(str(error), error.status_code)
    except Exception:
        logger.exception("rewrite.documents.home_proposal_failed", quote_id=quote.id)
        return _error_response("The quote proposal PDF could not be generated.", 500)
    return _pdf_response(output, filename, inline=query.inline)


@router.get(
    _QUOTE_BASE + "/home-quote-proposal/email-draft",
    response_model=RewriteQuoteEmailDraftEnvelope,
)
def home_quote_proposal_email_draft_route(
    customer_code: str,
    quote_id: int,
    query: Annotated[RewriteQuoteProposalQuery, Query()],
    user: models.User = Depends(require_permission("documents.read")),
    session: Session = Depends(get_db),
) -> Any:
    account, quote = _scoped_account_quote(
        session, user=user, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)
    revision = None
    if query.revision_id is not None:
        revision, _cancellation, err = _resolve_revision_or_cancellation(
            session, quote=quote, revision_id=query.revision_id, cancellation_id=None
        )
        if err is not None:
            return err
    try:
        draft = get_home_quote_proposal_email_draft(
            quote,
            revision=revision,
            saved_quote=query.revision_id is None,
            version=query.version,
        )
    except PolicyRewriteQuoteError as error:
        return _error_response(str(error), error.status_code)
    except Exception:
        logger.exception("rewrite.documents.home_email_draft_failed", quote_id=quote.id)
        return _error_response("The quote email draft could not be generated.", 500)
    return {"success": True, "data": draft}


# ---------------------------------------------------------------------------
# Document Templates & Field Catalogue (/api/policy-rewrite/document-templates*)
# ---------------------------------------------------------------------------


@router.get(
    "/policy-rewrite/document-templates",
    response_model=RewriteDocumentTemplatesListEnvelope,
)
def list_document_templates_route(
    query: Annotated[RewriteDocumentTemplateQuery, Query()],
    user: models.User = Depends(require_permission("documents.read")),
    _session: Session = Depends(get_db),
) -> Any:
    if query.include_inactive and not user_is_admin(user):
        return _error_response("Admin access required.", 403, label="Forbidden")
    try:
        templates = service.list_templates(
            purpose=query.purpose,
            contract_type=query.contract_type,
            line_of_business_id=query.line_of_business_id,
            form_id=query.form_id,
            form_version=query.form_version,
            active_only=not query.include_inactive,
        )
    except PolicyRewriteQuoteError as error:
        return _error_response(str(error), error.status_code)
    return {
        "success": True,
        "data": [service._serialize_template(row) for row in templates],
    }


@router.get(
    "/policy-rewrite/document-templates/{template_id}",
    response_model=RewriteDocumentTemplateDetailEnvelope,
)
def get_document_template_route(
    template_id: int,
    user: models.User = Depends(require_permission("documents.read")),
    session: Session = Depends(get_db),
) -> Any:
    template = session.get(models.PolicyRewriteDocumentTemplate, template_id)
    if template is None or (not template.is_active and not user_is_admin(user)):
        return _error_response("Document template not found.", 404)
    try:
        data = service._serialize_template(template)
        data["template_fields"] = service.template_fields(template)
        data["pdf_fields"] = (
            list(service.pdf_field_metadata(service._template_path(template)).values())
            if template.file_type == "pdf_form"
            else []
        )
    except PolicyRewriteQuoteError as error:
        return _error_response(str(error), error.status_code)
    return {"success": True, "data": data}


@router.get("/policy-rewrite/document-templates/{template_id}/file")
def download_document_template_route(
    template_id: int,
    _actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Response:
    template = session.get(models.PolicyRewriteDocumentTemplate, template_id)
    if template is None:
        return _error_response("Document template not found.", 404)
    try:
        path = service._template_path(template)
    except PolicyRewriteQuoteError as error:
        return _error_response(str(error), error.status_code)
    if not path.is_file():
        return _error_response("The template file is missing.", 404)
    filename = str(template.original_filename).replace('"', "")
    disposition_name = (
        filename
        if all(ch.isalnum() or ch in "._-" for ch in filename)
        else f'"{filename}"'
    )
    return FileResponse(
        path=path,
        headers={
            "Content-Disposition": f"attachment; filename={disposition_name}",
            "Access-Control-Expose-Headers": "Content-Disposition",
        },
    )


@router.post(
    "/policy-rewrite/document-templates",
    response_model=RewriteDocumentTemplateEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def upload_document_template_route(
    file: UploadFile | None = File(default=None),
    metadata: str | None = Form(default=None),
    actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    if file is None:
        return _error_response("Choose a template file to upload.", 400)
    try:
        raw_metadata = json.loads(metadata or "")
    except (TypeError, ValueError):
        return _error_response("Template metadata must be valid JSON.", 422)
    try:
        validated = RewriteDocumentTemplateCreateRequest.model_validate(raw_metadata)
    except PydanticValidationError as exc:
        return _error_response(
            "Invalid document-template metadata.",
            422,
            label="Validation failed",
            details=pydantic_errors_to_dict(exc),
        )

    loaded = validated.model_dump()
    # Keep per-input optional fields clean (drop unset None optionals just like Marshmallow)
    loaded["input_fields"] = [
        item.model_dump(exclude_unset=True) for item in validated.input_fields
    ]
    loaded["field_mappings"] = {
        k: (v.model_dump(exclude_unset=True) if not isinstance(v, str) else v)
        for k, v in validated.field_mappings.items()
    }

    try:
        template = service.create_template(
            loaded,
            UploadedFile.from_upload_file(file),
            actor.email,
        )
        logger.info(
            "rewrite.document_template.created",
            template_id=template.id,
            actor_id=actor.id,
        )
        return {"success": True, "data": service._serialize_template(template)}
    except PolicyRewriteQuoteError as error:
        session.rollback()
        return _error_response(str(error), error.status_code)
    except IntegrityError:
        session.rollback()
        return _error_response(
            "A template with the same active replacement already exists.", 409
        )
    except Exception:
        session.rollback()
        logger.exception("rewrite.document_template.upload_failed")
        return _error_response("The document template could not be uploaded.", 500)


@router.put(
    "/policy-rewrite/document-templates/{template_id}",
    response_model=RewriteDocumentTemplateEnvelope,
)
def update_document_template_route(
    template_id: int,
    payload: RewriteDocumentTemplateUpdateRequest,
    actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    template = session.get(models.PolicyRewriteDocumentTemplate, template_id)
    if template is None:
        return _error_response("Document template not found.", 404)

    updates = payload.model_dump(exclude_unset=True)
    if payload.input_fields is not None:
        updates["input_fields"] = [
            item.model_dump(exclude_unset=True) for item in payload.input_fields
        ]
    if payload.field_mappings is not None:
        updates["field_mappings"] = {
            k: (v.model_dump(exclude_unset=True) if not isinstance(v, str) else v)
            for k, v in payload.field_mappings.items()
        }

    try:
        updated = service.update_template(template, updates)
        logger.info(
            "rewrite.document_template.updated",
            template_id=template_id,
            actor_id=actor.id,
        )
        return {"success": True, "data": service._serialize_template(updated)}
    except PolicyRewriteQuoteError as error:
        session.rollback()
        return _error_response(str(error), error.status_code)
    except IntegrityError:
        session.rollback()
        return _error_response("An active branded replacement already exists.", 409)
    except Exception:
        session.rollback()
        logger.exception("rewrite.document_template.update_failed", template_id=template_id)
        return _error_response("The document-template settings could not be saved.", 500)


@router.get(
    "/policy-rewrite/document-field-catalogue",
    response_model=RewriteDocumentFieldCatalogueEnvelope,
)
def document_field_catalogue_route(
    query: Annotated[RewriteDocumentFieldCatalogueQuery, Query()],
    _actor: models.User = Depends(require_admin),
    _session: Session = Depends(get_db),
) -> Any:
    try:
        catalogue = service.build_field_catalogue(**query.model_dump(exclude_none=True))
    except PolicyRewriteQuoteError as error:
        return _error_response(str(error), error.status_code)
    return {"success": True, "data": catalogue}


@router.get(
    "/policy-rewrite/document-templates/{template_id}/test-sources",
    response_model=RewriteTemplateTestSourcesEnvelope,
)
def list_template_test_sources_route(
    template_id: int,
    query: Annotated[RewriteTemplateTestSourcesQuery, Query()],
    actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    template = session.get(models.PolicyRewriteDocumentTemplate, template_id)
    if template is None:
        return _error_response("Document template not found.", 404)
    try:
        rows = service.list_test_sources(
            template,
            user=actor,
            q=query.q,
            contract_type=query.contract_type,
            line_of_business_id=query.line_of_business_id,
            form_id=query.form_id,
            form_version=query.form_version,
            use_draft_scope=query.use_draft_scope,
            limit=query.limit,
        )
    except PolicyRewriteQuoteError as error:
        return _error_response(str(error), error.status_code)
    return {"success": True, "data": rows}


@router.post(
    "/policy-rewrite/document-templates/{template_id}/test-preview",
    responses={200: {"content": {"application/pdf": {}}}},
)
def test_preview_document_template_route(
    template_id: int,
    payload: RewriteTemplateTestPreviewRequest,
    actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Response:
    template = session.get(models.PolicyRewriteDocumentTemplate, template_id)
    if template is None:
        return _error_response("Document template not found.", 404)

    account, quote = _scoped_account_quote(
        session,
        user=actor,
        customer_code=payload.customer_code,
        quote_id=payload.quote_id,
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)

    revision, cancellation, err = (
        (None, None, None)
        if payload.saved_quote
        else _resolve_revision_or_cancellation(
            session,
            quote=quote,
            revision_id=payload.revision_id,
            cancellation_id=payload.cancellation_id,
        )
    )
    if err is not None:
        return err

    draft_overrides: dict[str, Any] = {}
    dumped = payload.model_dump(exclude_unset=True)
    for key in (
        "purpose",
        "selection_type",
        "contract_type",
        "form_id",
        "form_version",
        "line_of_business_id",
        "blank_fields",
    ):
        if key in dumped:
            draft_overrides[key] = dumped[key]
    if payload.input_fields is not None:
        draft_overrides["input_fields"] = [
            item.model_dump(exclude_unset=True) for item in payload.input_fields
        ]
    if payload.field_mappings is not None:
        draft_overrides["field_mappings"] = {
            k: (v.model_dump(exclude_unset=True) if not isinstance(v, str) else v)
            for k, v in payload.field_mappings.items()
        }

    try:
        pdf_bytes, filename = service.render_test_preview(
            template,
            quote,
            revision=revision,
            cancellation=cancellation,
            saved_quote=payload.saved_quote,
            inputs=payload.inputs,
            selection_key=payload.selection_key,
            draft_overrides=draft_overrides,
        )
    except PolicyRewriteQuoteError as error:
        return _error_response(str(error), error.status_code)
    except Exception as error:
        logger.error(
            "rewrite.document_template.test_preview_failed",
            template_id=template_id,
            quote_id=quote.id,
            error_type=type(error).__name__,
            error_site=error_location(error),
        )
        return _error_response("The test preview could not be generated.", 500)

    safe_name = filename.replace('"', "")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{safe_name}"',
            "Access-Control-Expose-Headers": "Content-Disposition",
            "Cache-Control": "no-store",
        },
    )


# ---------------------------------------------------------------------------
# Quote Documents Listing, Fields, Liability Slips & Document Generation
# ---------------------------------------------------------------------------


@router.get(_QUOTE_BASE + "/documents", response_model=RewriteQuoteDocumentsListEnvelope)
def list_quote_documents_route(
    customer_code: str,
    quote_id: int,
    user: models.User = Depends(require_permission("documents.read")),
    session: Session = Depends(get_db),
) -> Any:
    account, quote = _scoped_account_quote(
        session, user=user, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)
    documents = service.list_generated_documents(quote)
    return {
        "success": True,
        "data": [document.to_dict() for document in documents],
        "total": len(documents),
    }


_POLICY_SCAN_IGNORED_FILENAMES: frozenset[str] = frozenset({"thumbs.db", "desktop.ini"})
_POLICY_ALLOWED_EXTENSIONS: frozenset[str] = frozenset(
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
        ".bmp",
        ".webp",
        ".tiff",
        ".tif",
        ".txt",
        ".csv",
    }
)


def _policy_path_is_under(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def _policy_resolve_path(stored_path: str) -> Path:
    raw = Path(stored_path)
    return raw.resolve() if raw.is_absolute() else (DocumentService.PROJECT_ROOT / raw).resolve()


def _policy_stored_relative_path(full_path: Path) -> str:
    resolved = full_path.resolve()
    try:
        return str(resolved.relative_to(DocumentService.PROJECT_ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(resolved)


def _policy_document_directories(account: Any, quote: Any) -> tuple[Path, list[Path]]:
    """Return (canonical_policy_dir, all_candidate_policy_dirs) strictly scoped to one policy."""
    customer_code = str(quote.client_customer_code)
    client_name = account.name or customer_code
    primary_policy_folder = quote.policy_number or f"rewrite-{quote.id}"
    canonical_dir = DocumentService.build_client_directory_path(
        client_customer_code=customer_code,
        client_name=client_name,
        policy_number=primary_policy_folder,
    ).resolve()

    safe_code = secure_filename(customer_code) or customer_code
    name_part = DocumentService.sanitize_client_name(client_name)
    client_dir_names: list[str] = []
    for name in (f"{name_part}_{safe_code}", f"{safe_code}_{name_part}", safe_code):
        if name and name not in client_dir_names:
            client_dir_names.append(name)

    policy_folders: list[str] = []
    for raw_folder in (quote.policy_number, f"rewrite-{quote.id}", str(quote.id)):
        if not raw_folder:
            continue
        safe_folder = secure_filename(str(raw_folder))
        if safe_folder and safe_folder not in policy_folders:
            policy_folders.append(safe_folder)

    upload_bases: list[Path] = []
    for candidate_base in (
        DocumentService._get_upload_dir().resolve(),
        (DocumentService.PROJECT_ROOT / "docs" / "clientdocuments").resolve(),
    ):
        if candidate_base not in upload_bases:
            upload_bases.append(candidate_base)

    candidates: list[Path] = []
    for base in upload_bases:
        for client_dir_name in client_dir_names:
            for policy_folder in policy_folders:
                candidate = (base / client_dir_name / policy_folder).resolve()
                if _policy_path_is_under(candidate, base) and candidate not in candidates:
                    candidates.append(candidate)

    if canonical_dir not in candidates:
        candidates.insert(0, canonical_dir)
    return canonical_dir, candidates


def _policy_display_directory(canonical_dir: Path) -> str:
    upload_base = DocumentService._get_upload_dir().resolve()
    try:
        return str(canonical_dir.relative_to(upload_base)).replace("\\", "/")
    except ValueError:
        return _policy_stored_relative_path(canonical_dir)


def _policy_validate_filename(filename: str | None) -> tuple[str, str]:
    if not filename:
        raise ValueError("No file selected")
    safe_name = secure_filename(filename)
    if not safe_name:
        raise ValueError("Invalid filename")
    _root, ext = os.path.splitext(safe_name)
    if ext.lower() not in _POLICY_ALLOWED_EXTENSIONS:
        raise ValueError(
            f'File type "{ext}" is not allowed. '
            f'Allowed types: {", ".join(sorted(_POLICY_ALLOWED_EXTENSIONS))}'
        )
    return safe_name, ext.lower()


@router.get(_QUOTE_BASE + "/documents/scan", response_model=RewritePolicyDocumentScanEnvelope)
def scan_policy_documents_route(
    customer_code: str,
    quote_id: int,
    user: models.User = Depends(require_permission("documents.read")),
    session: Session = Depends(get_db),
) -> Any:
    """Scan this policy's own storage directory for untracked files placed directly in the folder."""
    account, quote = _scoped_account_quote(
        session, user=user, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)

    canonical_dir, candidate_dirs = _policy_document_directories(account, quote)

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
            tracked_resolved.add(_policy_resolve_path(str(doc.file_path)))
        if doc.pdf_version_path:
            tracked_resolved.add(_policy_resolve_path(str(doc.pdf_version_path)))

    untracked_files: list[dict[str, Any]] = []
    seen_resolved: set[Path] = set()
    for policy_dir in candidate_dirs:
        if not policy_dir.exists():
            continue
        for root, dirs, files in os.walk(policy_dir):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            root_path = Path(root)
            for filename in sorted(files):
                if filename.startswith(".") or filename.lower() in _POLICY_SCAN_IGNORED_FILENAMES:
                    continue
                file_path = (root_path / filename).resolve()
                if file_path in tracked_resolved or file_path in seen_resolved:
                    continue
                seen_resolved.add(file_path)

                untracked_files.append(
                    {
                        "filename": filename,
                        "file_path": _policy_stored_relative_path(file_path),
                        "file_size": os.path.getsize(file_path),
                        "mime_type": DocumentService.resolve_safe_mime_type(
                            file_path.suffix, file_path
                        ),
                    }
                )

    return {
        "success": True,
        "data": {
            "directory": _policy_display_directory(canonical_dir),
            "count": len(untracked_files),
            "files": untracked_files,
        },
    }


@router.post(_QUOTE_BASE + "/documents/import", response_model=RewritePolicyDocumentImportEnvelope)
def import_policy_documents_route(
    customer_code: str,
    quote_id: int,
    payload: RewritePolicyDocumentImportRequest = Body(...),
    actor: models.User = Depends(require_permission("documents.upload")),
    session: Session = Depends(get_db),
) -> Any:
    """Register untracked files strictly inside this policy's own storage directory."""
    account, quote = _scoped_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)

    _canonical_dir, allowed_policy_dirs = _policy_document_directories(account, quote)

    imported_docs: list[Any] = []
    errors: list[str] = []
    actor_label = actor.email or actor.username or "system"

    for item in payload.files:
        try:
            full_path = _policy_resolve_path(item.file_path)
            if not any(_policy_path_is_under(full_path, d) for d in allowed_policy_dirs):
                errors.append(f"Path outside policy directory: {item.filename}")
                continue

            _policy_validate_filename(item.filename)

            if not full_path.is_file():
                errors.append(f"File not found: {item.filename}")
                continue

            normalized_rel = _policy_stored_relative_path(full_path)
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
                errors.append(
                    f"Category {item.document_category_id} not found for {item.filename}"
                )
                continue

            doc: Any = models.Document(
                document_type="client",
                client_customer_code=customer_code,
                policy_rewrite_quote_id=quote.id,
                document_category_id=item.document_category_id,
                filename=item.filename,
                stored_filename=item.filename,
                file_path=normalized_rel,
                file_size=os.path.getsize(full_path),
                mime_type=DocumentService.resolve_safe_mime_type(full_path.suffix, full_path),
                uploaded_by=actor_label,
                uploaded_at=date.today(),
                notes=item.notes,
            )
            session.add(doc)
            imported_docs.append(doc)
        except ValueError as exc:
            errors.append(f"Invalid file {item.filename}: {exc}")
        except Exception as exc:
            errors.append(f"Error importing {item.filename}: {exc}")

    if not imported_docs:
        session.rollback()
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "success": False,
                "error": errors[0] if errors else "No files were imported.",
                "message": errors[0] if errors else "No files were imported.",
                "data": {
                    "imported": 0,
                    "imported_count": 0,
                    "documents": [],
                    "errors": errors,
                },
            },
        )

    session.flush()
    create_audit_log(
        db=db,
        operation="import",
        entity_type="policy_rewrite_document",
        entity_id=quote.id,
        changes={
            "quote_id": quote.id,
            "count": len(imported_docs),
            "document_ids": [d.id for d in imported_docs],
            "client_customer_code": customer_code,
        },
        note=f"Imported {len(imported_docs)} document(s) for policy {quote.policy_number or quote.id}",
    )
    session.commit()
    logger.info(
        "rewrite.documents.imported",
        quote_id=quote.id,
        customer_code=customer_code,
        imported=len(imported_docs),
        actor_id=actor.id,
    )
    return {
        "success": True,
        "data": {
            "imported": len(imported_docs),
            "imported_count": len(imported_docs),
            "documents": [d.to_dict() for d in imported_docs],
            "errors": errors,
        },
    }


@router.post(
    _QUOTE_BASE + "/documents/merge",
    response_model=RewriteGeneratedDocumentEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def merge_policy_documents_route(
    customer_code: str,
    quote_id: int,
    payload: RewritePolicyMergeDocumentsRequest = Body(...),
    actor: models.User = Depends(require_permission("documents.upload")),
    session: Session = Depends(get_db),
) -> Any:
    """Merge multiple documents belonging to this policy into a single PDF stored on the policy."""
    account, quote = _scoped_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)

    output_filename = secure_filename(payload.output_filename) or "Merged_Document.pdf"
    if not output_filename.lower().endswith(".pdf"):
        output_filename += ".pdf"

    allowed_bases: list[Path] = []
    for base in (
        DocumentService._get_upload_dir().resolve(),
        (DocumentService.PROJECT_ROOT / "docs").resolve(),
    ):
        if base not in allowed_bases:
            allowed_bases.append(base)

    documents: list[dict[str, Any]] = []
    for doc_id in payload.document_ids:
        doc = session.get(models.Document, doc_id)
        if (
            doc is None
            or doc.client_customer_code != customer_code
            or doc.policy_rewrite_quote_id != quote.id
        ):
            return _error_response(f"Document {doc_id} not found on this policy.", 404)

        file_path = _policy_resolve_path(str(doc.file_path))
        if not any(_policy_path_is_under(file_path, base) for base in allowed_bases):
            return _error_response("Access denied.", 403, label="Forbidden")
        if not file_path.is_file():
            return _error_response(f"File not found for document {doc_id}.", 404)

        mime_lower = (doc.mime_type or "").lower()
        file_ext = doc.filename.lower().rsplit(".", 1)[-1] if "." in doc.filename else ""
        is_supported = (
            "pdf" in mime_lower
            or file_ext == "pdf"
            or ("image" in mime_lower and file_ext in ("jpg", "jpeg", "png"))
            or file_ext in ("jpg", "jpeg", "png")
            or ("wordprocessingml" in mime_lower or file_ext in ("docx", "doc"))
        )
        if not is_supported:
            return _error_response(
                f"Document {doc.filename} type is not supported for merging. Supported: PDF, JPG, PNG, DOC, DOCX.",
                400,
            )

        documents.append(
            {"doc": doc, "path": file_path, "mime_type": mime_lower, "extension": file_ext}
        )

    temp_files: list[str] = []
    output_path: Path | None = None
    try:
        from pypdf import PdfWriter

        merger = PdfWriter()
        try:
            for item in documents:
                try:
                    if "pdf" in item["mime_type"] or item["extension"] == "pdf":
                        pdf_to_add = str(item["path"])
                    elif "image" in item["mime_type"] or item["extension"] in ("jpg", "jpeg", "png"):
                        with tempfile.NamedTemporaryFile(
                            mode="wb", suffix=".pdf", delete=False
                        ) as tmp:
                            tmp_name = tmp.name
                        temp_files.append(tmp_name)
                        if not convert_image_to_pdf(item["path"], tmp_name):
                            raise RuntimeError(
                                f"Failed to convert image {item['doc'].filename} to PDF"
                            )
                        pdf_to_add = tmp_name
                    else:
                        with tempfile.NamedTemporaryFile(
                            mode="wb", suffix=".pdf", delete=False
                        ) as tmp:
                            tmp_name = tmp.name
                        temp_files.append(tmp_name)
                        if not convert_docx_to_pdf(item["path"], tmp_name):
                            raise RuntimeError(
                                f"Failed to convert Word document {item['doc'].filename} to PDF"
                            )
                        pdf_to_add = tmp_name

                    merger.append(pdf_to_add)
                except Exception:
                    logger.exception(
                        "rewrite.documents.merge.item_failed",
                        quote_id=quote.id,
                        document_id=item["doc"].id,
                        filename=item["doc"].filename,
                    )
                    return _error_response(f"Failed to process {item['doc'].filename}.", 400)

            output_dir, _candidates = _policy_document_directories(account, quote)
            DocumentService.ensure_directory(output_dir)

            name_without_ext = output_filename.rsplit(".", 1)[0]
            stored_filename = f"{name_without_ext}_{uuid.uuid4().hex[:12]}.pdf"
            output_path = output_dir / stored_filename

            with open(output_path, "wb") as output_file:
                merger.write(output_file)
            DocumentService.set_file_permissions(output_path)
        finally:
            merger.close()

        category_id = payload.category_id
        if category_id is not None:
            category = session.get(models.DocumentCategory, category_id)
            if category is None:
                output_path.unlink(missing_ok=True)
                return _error_response(f"Category {category_id} not found.", 404)
        else:
            category = (
                session.execute(
                    sa.select(models.DocumentCategory).where(
                        models.DocumentCategory.name == "Policy Documents"
                    )
                ).scalar_one_or_none()
                or session.execute(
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
                category = models.DocumentCategory(
                    name="Policy Documents",
                    description="Policy documents",
                    category_type="client_document",
                    is_active=True,
                    sort_order=999,
                )
                session.add(category)
                session.flush()
            category_id = category.id

        merge_notes = f"Merged from {len(documents)} documents"
        if payload.notes.strip():
            merge_notes = f"{payload.notes.strip()}. {merge_notes}"

        merged_doc: Any = models.Document(
            document_type="client",
            client_customer_code=customer_code,
            policy_rewrite_quote_id=quote.id,
            document_category_id=category_id,
            filename=output_filename,
            stored_filename=stored_filename,
            file_path=_policy_stored_relative_path(output_path),
            file_size=output_path.stat().st_size,
            mime_type="application/pdf",
            uploaded_by=actor.email or actor.username or "system",
            uploaded_at=date.today(),
            notes=merge_notes,
        )
        session.add(merged_doc)
        session.flush()

        create_audit_log(
            db=db,
            operation="merge_documents",
            entity_type="policy_rewrite_document",
            entity_id=merged_doc.id,
            changes={
                "quote_id": quote.id,
                "source_document_ids": payload.document_ids,
                "output_filename": output_filename,
                "client_customer_code": customer_code,
            },
            note=f"Merged {len(documents)} policy documents into {output_filename}",
        )
        session.commit()
        logger.info(
            "rewrite.documents.merged",
            quote_id=quote.id,
            document_id=merged_doc.id,
            source_count=len(documents),
            actor_id=actor.id,
        )
        return {
            "success": True,
            "data": {
                "document": merged_doc.to_dict(),
                "download_url": f"/api/documents/{merged_doc.id}/download",
            },
        }
    except Exception:
        session.rollback()
        if output_path is not None:
            with contextlib.suppress(OSError):
                output_path.unlink(missing_ok=True)
        logger.exception("rewrite.documents.merge_failed", quote_id=quote.id, actor_id=actor.id)
        return _error_response("The documents could not be merged.", 500)
    finally:
        for temp_file in temp_files:
            with contextlib.suppress(OSError):
                if os.path.exists(temp_file):
                    os.remove(temp_file)


@router.get(_QUOTE_BASE + "/document-fields", response_model=RewriteQuoteDocumentFieldsEnvelope)
def document_fields_route(
    customer_code: str,
    quote_id: int,
    query: Annotated[RewriteDocumentFieldQuery, Query()],
    user: models.User = Depends(require_permission("documents.read")),
    session: Session = Depends(get_db),
) -> Any:
    account, quote = _scoped_account_quote(
        session, user=user, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)

    revision, cancellation, err = (
        (None, None, None)
        if query.saved_quote
        else _resolve_revision_or_cancellation(
            session,
            quote=quote,
            revision_id=query.revision_id,
            cancellation_id=query.cancellation_id,
        )
    )
    if err is not None:
        return err
    try:
        context = service.build_document_context(
            quote, revision, cancellation=cancellation, saved_quote=query.saved_quote
        )
    except PolicyRewriteQuoteError as error:
        return _error_response(str(error), error.status_code)
    return {
        "success": True,
        "data": {
            "quote_version": quote.version,
            "revision_id": context["revision_id"],
            "cancellation_id": context["cancellation_id"],
            "revision_type": context["revision_type"],
            "contract_type": context["contract_type"],
            "fields": context["fields"],
            "assets": context["assets"],
        },
    }


@router.post(
    _QUOTE_BASE + "/liability-slips",
    response_model=RewriteGeneratedDocumentEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def generate_quote_liability_slips_route(
    customer_code: str,
    quote_id: int,
    payload: RewriteLiabilitySlipsGenerateRequest,
    actor: models.User = Depends(require_permission("documents.generate")),
    session: Session = Depends(get_db),
) -> Any:
    account, quote = _scoped_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)

    revision = None
    if not payload.saved_quote:
        revision, _cancellation, err = _resolve_revision_or_cancellation(
            session, quote=quote, revision_id=payload.revision_id, cancellation_id=None
        )
        if err is not None:
            return err

    try:
        document = generate_liability_slips(
            quote,
            payload.vehicle_keys,
            revision=revision,
            saved_quote=payload.saved_quote,
            version=payload.version,
        )
    except PolicyRewriteQuoteError as error:
        session.rollback()
        return _error_response(str(error), error.status_code)
    except Exception as error:
        session.rollback()
        logger.error(
            "rewrite.documents.liability_slips_failed",
            quote_id=quote_id,
            revision_id=payload.revision_id,
            error_type=type(error).__name__,
            error_site=error_location(error),
        )
        return _error_response("The liability slips could not be generated.", 500)
    return {
        "success": True,
        "data": {
            "document": document.to_dict(),
            "download_url": f"/api/documents/{document.id}/download",
        },
    }


@router.post(
    _QUOTE_BASE + "/auto-binder",
    response_model=RewriteGeneratedDocumentEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def generate_quote_auto_binder_route(
    customer_code: str,
    quote_id: int,
    payload: RewriteAutoBinderGenerateRequest,
    actor: models.User = Depends(require_permission("documents.generate")),
    session: Session = Depends(get_db),
) -> Any:
    account, quote = _scoped_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)

    revision = None
    if not payload.saved_quote:
        revision, _cancellation, err = _resolve_revision_or_cancellation(
            session, quote=quote, revision_id=payload.revision_id, cancellation_id=None
        )
        if err is not None:
            return err

    try:
        document = generate_auto_binder(
            quote,
            payload.vehicle_keys,
            revision=revision,
            saved_quote=payload.saved_quote,
            version=payload.version,
        )
    except PolicyRewriteQuoteError as error:
        session.rollback()
        return _error_response(str(error), error.status_code)
    except Exception as error:
        session.rollback()
        logger.error(
            "rewrite.documents.auto_binder_failed",
            quote_id=quote_id,
            revision_id=payload.revision_id,
            error_type=type(error).__name__,
            error_site=error_location(error),
        )
        return _error_response("The auto binder could not be generated.", 500)
    return {
        "success": True,
        "data": {
            "document": document.to_dict(),
            "download_url": f"/api/documents/{document.id}/download",
        },
    }


@router.post(
    _QUOTE_BASE + "/commercial-vehicle-supplement",
    response_model=RewriteGeneratedDocumentEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def generate_quote_commercial_vehicle_supplement_route(
    customer_code: str,
    quote_id: int,
    payload: RewriteCommercialVehicleSupplementGenerateRequest,
    actor: models.User = Depends(require_permission("documents.generate")),
    session: Session = Depends(get_db),
) -> Any:
    account, quote = _scoped_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)

    revision = None
    if not payload.saved_quote:
        revision, _cancellation, err = _resolve_revision_or_cancellation(
            session, quote=quote, revision_id=payload.revision_id, cancellation_id=None
        )
        if err is not None:
            return err

    try:
        document = generate_commercial_vehicle_supplement(
            quote,
            revision=revision,
            saved_quote=payload.saved_quote,
            version=payload.version,
        )
    except PolicyRewriteQuoteError as error:
        session.rollback()
        return _error_response(str(error), error.status_code)
    except Exception as error:
        session.rollback()
        logger.error(
            "rewrite.documents.commercial_vehicle_supplement_failed",
            quote_id=quote_id,
            revision_id=payload.revision_id,
            error_type=type(error).__name__,
            error_site=error_location(error),
        )
        return _error_response("The Commercial Vehicle Supplement could not be generated.", 500)
    return {
        "success": True,
        "data": {
            "document": document.to_dict(),
            "download_url": f"/api/documents/{document.id}/download",
        },
    }


@router.post(
    _QUOTE_BASE + "/changes/{change_id}/change-letter",
    response_model=RewriteGeneratedDocumentEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def generate_quote_policy_change_letter_route(
    customer_code: str,
    quote_id: int,
    change_id: int,
    payload: RewritePolicyChangeLetterGenerateRequest = Body(
        default_factory=RewritePolicyChangeLetterGenerateRequest
    ),
    actor: models.User = Depends(require_permission("documents.generate")),
    session: Session = Depends(get_db),
) -> Any:
    account, quote = _scoped_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)

    change = session.execute(
        sa.select(models.PolicyRewriteChange).where(
            models.PolicyRewriteChange.id == change_id,
            models.PolicyRewriteChange.quote_id == quote.id,
        )
    ).scalar_one_or_none()
    if change is None:
        return _error_response("Policy change not found.", 404)

    try:
        document = generate_policy_change_letter(
            quote,
            change,
            note=payload.note,
            driver_removal_reason=payload.driver_removal_reason,
            opcf_28a_required=payload.opcf_28a_required,
            actor=actor,
        )
    except PolicyRewriteQuoteError as error:
        session.rollback()
        return _error_response(str(error), error.status_code)
    except Exception as error:
        session.rollback()
        logger.error(
            "rewrite.documents.policy_change_letter_failed",
            quote_id=quote_id,
            change_id=change_id,
            error_type=type(error).__name__,
            error_site=error_location(error),
        )
        return _error_response("The policy change letter could not be generated.", 500)
    return {
        "success": True,
        "data": {
            "document": document.to_dict(),
            "download_url": f"/api/documents/{document.id}/download",
        },
    }


@router.post(
    _QUOTE_BASE + "/home-binder",
    response_model=RewriteGeneratedDocumentEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def generate_quote_home_binder_route(
    customer_code: str,
    quote_id: int,
    payload: RewriteHomeBinderGenerateRequest,
    actor: models.User = Depends(require_permission("documents.generate")),
    session: Session = Depends(get_db),
) -> Any:
    account, quote = _scoped_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)

    revision = None
    if not payload.saved_quote:
        revision, _cancellation, err = _resolve_revision_or_cancellation(
            session, quote=quote, revision_id=payload.revision_id, cancellation_id=None
        )
        if err is not None:
            return err

    try:
        document = generate_home_binder(
            quote,
            payload.location_keys,
            revision=revision,
            saved_quote=payload.saved_quote,
            version=payload.version,
        )
    except PolicyRewriteQuoteError as error:
        session.rollback()
        return _error_response(str(error), error.status_code)
    except Exception as error:
        session.rollback()
        logger.error(
            "rewrite.documents.home_binder_failed",
            quote_id=quote_id,
            revision_id=payload.revision_id,
            error_type=type(error).__name__,
            error_site=error_location(error),
        )
        return _error_response("The home binder could not be generated.", 500)
    return {
        "success": True,
        "data": {
            "document": document.to_dict(),
            "download_url": f"/api/documents/{document.id}/download",
        },
    }


@router.post(
    _QUOTE_BASE + "/commercial-liability-certificate",
    response_model=RewriteGeneratedDocumentEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def generate_quote_commercial_liability_cert_route(
    customer_code: str,
    quote_id: int,
    payload: RewriteCommercialLiabilityCertGenerateRequest,
    actor: models.User = Depends(require_permission("documents.generate")),
    session: Session = Depends(get_db),
) -> Any:
    account, quote = _scoped_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)

    revision = None
    if not payload.saved_quote:
        revision, _cancellation, err = _resolve_revision_or_cancellation(
            session, quote=quote, revision_id=payload.revision_id, cancellation_id=None
        )
        if err is not None:
            return err

    try:
        document, certificate = generate_and_track_commercial_liability_cert(
            quote,
            certificate_holder_id=payload.certificate_holder_id,
            additional_insured_id=payload.additional_insured_id,
            additional_insured_same_as_holder=payload.additional_insured_same_as_holder,
            description_line1=payload.description_line1,
            description_line2=payload.description_line2,
            cancellation_notice_days=payload.cancellation_notice_days,
            custom_coverages=[row.model_dump() for row in payload.custom_coverages],
            broker_fax=payload.broker_fax,
            revision=revision,
            saved_quote=payload.saved_quote,
            version=payload.version,
            actor=actor,
            reissued_from_id=payload.reissued_from_id,
            supersede_previous=payload.supersede_previous,
            delivery_email=payload.delivery_email,
            notes=payload.notes,
        )
    except PolicyRewriteQuoteError as error:
        session.rollback()
        return _error_response(str(error), error.status_code)
    except Exception as error:
        session.rollback()
        logger.error(
            "rewrite.documents.commercial_liability_cert_failed",
            quote_id=quote_id,
            revision_id=payload.revision_id,
            error_type=type(error).__name__,
            error_site=error_location(error),
        )
        return _error_response("The certificate of liability could not be generated.", 500)
    return {
        "success": True,
        "data": {
            "document": document.to_dict(),
            "download_url": f"/api/documents/{document.id}/download",
            "certificate": certificate_service.serialize_certificate(session, certificate, quote=quote),
        },
    }


_coi_deliver_rate_limit = rate_limit(
    "rewrite.certificate.deliver",
    limits=((20, 60), (150, 3600)),
)


@router.get(
    _QUOTE_BASE + "/certificates",
    response_model=RewriteQuoteCertificatesListEnvelope,
)
def list_quote_certificates_route(
    customer_code: str,
    quote_id: int,
    user: models.User = Depends(require_permission("documents.read")),
    session: Session = Depends(get_db),
) -> Any:
    account, quote = _scoped_account_quote(
        session, user=user, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)
    return {
        "success": True,
        "data": certificate_service.list_quote_certificates(session, quote),
    }


@router.get(
    "/accounts/{customer_code}/policy-rewrite/certificates",
    response_model=RewriteAccountCertificatesListEnvelope,
)
def list_account_certificates_route(
    customer_code: str,
    user: models.User = Depends(require_permission("documents.read")),
    session: Session = Depends(get_db),
) -> Any:
    account = session.get(models.Account, customer_code)
    if account is None or not account_in_scope(user, account):
        return _error_response("Account not found.", 404)
    return {
        "success": True,
        "data": certificate_service.list_account_certificates(session, customer_code),
    }


@router.post(
    _QUOTE_BASE + "/certificates/batch-reissue",
    response_model=RewriteCertificateBatchReissueEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def batch_reissue_certificates_route(
    customer_code: str,
    quote_id: int,
    payload: RewriteCertificateBatchReissueRequest,
    actor: models.User = Depends(require_permission("documents.generate")),
    session: Session = Depends(get_db),
) -> Any:
    account, quote = _scoped_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)

    revision = None
    if not payload.saved_quote:
        revision, _cancellation, err = _resolve_revision_or_cancellation(
            session, quote=quote, revision_id=payload.revision_id, cancellation_id=None
        )
        if err is not None:
            return err

    try:
        created = certificate_service.batch_reissue_certificates(
            session,
            quote,
            actor,
            [item.model_dump(exclude_unset=True) for item in payload.items],
            revision=revision,
            saved_quote=payload.saved_quote,
            version=payload.version,
        )
    except PolicyRewriteQuoteError as error:
        session.rollback()
        return _error_response(str(error), error.status_code)
    except Exception as error:
        session.rollback()
        logger.error(
            "rewrite.certificates.batch_reissue_failed",
            quote_id=quote_id,
            error_type=type(error).__name__,
            error_site=error_location(error),
        )
        return _error_response("Certificates could not be reissued.", 500)
    return {
        "success": True,
        "data": {"created": created, "count": len(created)},
    }


@router.patch(
    _QUOTE_BASE + "/certificates/{certificate_id}",
    response_model=RewriteCertificateEnvelope,
)
def update_quote_certificate_route(
    customer_code: str,
    quote_id: int,
    certificate_id: int,
    payload: RewriteCertificateUpdateRequest,
    actor: models.User = Depends(require_permission("documents.generate")),
    session: Session = Depends(get_db),
) -> Any:
    account, quote = _scoped_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)
    try:
        updated = certificate_service.update_certificate(
            session,
            quote=quote,
            certificate_id=certificate_id,
            status_value=payload.status,
            delivery_email=payload.delivery_email,
            notes=payload.notes,
            fields_set=set(payload.model_fields_set),
        )
    except PolicyRewriteQuoteError as error:
        session.rollback()
        return _error_response(str(error), error.status_code)
    return {"success": True, "data": updated}


@router.post(
    _QUOTE_BASE + "/certificates/{certificate_id}/deliver",
    response_model=RewriteCertificateDeliverEnvelope,
    responses={200: {"content": {"message/rfc822": {}}}},
    dependencies=[Depends(_coi_deliver_rate_limit)],
)
def deliver_quote_certificate_route(
    customer_code: str,
    quote_id: int,
    certificate_id: int,
    payload: RewriteCertificateDeliverRequest,
    actor: models.User = Depends(require_permission("documents.read")),
    session: Session = Depends(get_db),
) -> Any:
    account, quote = _scoped_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)
    try:
        result = certificate_service.deliver_certificate(
            session,
            quote=quote,
            certificate_id=certificate_id,
            actor=actor,
            method=payload.method,
            to_email=payload.to_email,
            cc_emails=payload.cc_emails,
            subject=payload.subject,
            body=payload.body,
            use_branded_html=payload.use_branded_html,
        )
    except PolicyRewriteQuoteError as error:
        session.rollback()
        return _error_response(str(error), error.status_code)

    if payload.method == "outlook_eml" and result.get("eml_bytes") is not None:
        safe_name = (result.get("eml_filename") or f"Certificate_{certificate_id}.eml").replace('"', "")
        return Response(
            content=result["eml_bytes"],
            media_type="message/rfc822",
            headers={
                "Content-Disposition": f'attachment; filename="{safe_name}"',
                "Access-Control-Expose-Headers": "Content-Disposition",
                "Cache-Control": "no-store",
            },
        )

    return {
        "success": True,
        "data": {
            "certificate": result["certificate"],
            "email_log_id": result["email_log_id"],
            "activity_id": result["activity_id"],
        },
    }


def _generate_document_common(
    session: Session,
    *,
    actor: models.User,
    customer_code: str,
    quote_id: int,
    payload: RewriteDocumentGenerateRequest,
    revision_id: int | None = None,
    cancellation_id: int | None = None,
) -> Any:
    account, quote = _scoped_account_quote(
        session, user=actor, customer_code=customer_code, quote_id=quote_id
    )
    if account is None or quote is None:
        return _error_response("Account or policy not found.", 404)

    saved_quote = revision_id is None and cancellation_id is None
    revision, cancellation, err = (
        (None, None, None)
        if saved_quote
        else _resolve_revision_or_cancellation(
            session,
            quote=quote,
            revision_id=revision_id,
            cancellation_id=cancellation_id,
        )
    )
    if err is not None:
        return err

    try:
        document = service.generate_document(
            quote,
            payload.template_id,
            revision=revision,
            cancellation=cancellation,
            inputs=payload.inputs,
            saved_quote=saved_quote,
            selection_key=payload.selection_key,
            overflow_confirmation=payload.overflow_confirmation,
        )
    except service.DocumentRowOverflow as error:
        session.rollback()
        return _error_response(
            str(error),
            error.status_code,
            label="DOCUMENT_ROW_OVERFLOW",
            details=error.details,
        )
    except PolicyRewriteQuoteError as error:
        session.rollback()
        return _error_response(str(error), error.status_code)
    except Exception as error:
        session.rollback()
        logger.error(
            "rewrite.documents.generate_failed",
            quote_id=quote_id,
            revision_id=revision_id,
            cancellation_id=cancellation_id,
            error_type=type(error).__name__,
            error_site=error_location(error),
        )
        return _error_response("The document could not be generated.", 500)

    logger.info(
        "rewrite.documents.generated",
        quote_id=quote_id,
        document_id=document.id,
        template_id=payload.template_id,
        actor_id=actor.id,
    )
    return {
        "success": True,
        "data": {
            "document": document.to_dict(),
            "download_url": f"/api/documents/{document.id}/download",
        },
    }


@router.post(
    _QUOTE_BASE + "/documents",
    response_model=RewriteGeneratedDocumentEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def generate_quote_document_route(
    customer_code: str,
    quote_id: int,
    payload: RewriteDocumentGenerateRequest,
    actor: models.User = Depends(require_permission("documents.generate")),
    session: Session = Depends(get_db),
) -> Any:
    return _generate_document_common(
        session, actor=actor, customer_code=customer_code, quote_id=quote_id, payload=payload
    )


@router.post(
    _QUOTE_BASE + "/revisions/{revision_id}/documents",
    response_model=RewriteGeneratedDocumentEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def generate_revision_document_route(
    customer_code: str,
    quote_id: int,
    revision_id: int,
    payload: RewriteDocumentGenerateRequest,
    actor: models.User = Depends(require_permission("documents.generate")),
    session: Session = Depends(get_db),
) -> Any:
    return _generate_document_common(
        session,
        actor=actor,
        customer_code=customer_code,
        quote_id=quote_id,
        payload=payload,
        revision_id=revision_id,
    )


@router.post(
    _QUOTE_BASE + "/cancellations/{cancellation_id}/documents",
    response_model=RewriteGeneratedDocumentEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def generate_cancellation_document_route(
    customer_code: str,
    quote_id: int,
    cancellation_id: int,
    payload: RewriteDocumentGenerateRequest,
    actor: models.User = Depends(require_permission("documents.generate")),
    session: Session = Depends(get_db),
) -> Any:
    return _generate_document_common(
        session,
        actor=actor,
        customer_code=customer_code,
        quote_id=quote_id,
        payload=payload,
        cancellation_id=cancellation_id,
    )
