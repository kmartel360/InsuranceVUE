"""FastAPI router for General Account Document Templates (`/api/document-templates` & `/api/template-fields`).

Replaces the legacy Flask ``app/api/template.py`` blueprint while adding:
- Explicit ``templates.manage`` RBAC on upload, update, delete, field-mapping, and history routes
- Account visibility scoping (``account_in_scope``) on document generation for a client
- Batched ``GROUP BY`` query for generation counts & last-generated timestamps (no N+1)
- Committed ``AuditLog`` entries on upload, update, delete, and field-mapping mutations
"""

from __future__ import annotations

import math
import os
from typing import Annotated, Any

import sqlalchemy as sa
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

import models
from app.extensions import db
from app.fastapi_deps import get_current_user, get_db, require_permission
from app.observability import get_logger
from app.routers.base import AuditedAPIRoute
from app.schemas.document_templates import (
    DocumentGenerationHistoryResponse,
    DocumentGenerationLogItemResponse,
    DocumentTemplateDeleteResponse,
    DocumentTemplateDetailResponse,
    DocumentTemplateFieldMappingsRequest,
    DocumentTemplateListResponse,
    DocumentTemplateSummaryResponse,
    DocumentTemplateUpdateRequest,
    DocumentTemplateUpdateResponse,
    DocumentTemplateUploadResponse,
    GeneratedTemplateDocumentResponse,
    GenerateTemplateDocumentEnvelope,
    GenerateTemplateDocumentRequest,
    SuggestFieldMappingsRequest,
    TemplateAvailableTablesResponse,
    TemplateSuggestResponse,
    TemplateTableFieldsResponse,
)
from app.services.auth.rbac import account_in_scope, member_in_scope
from app.utils.core.audit import create_audit_log
from app.utils.documents.field_resolver import FieldResolver
from app.utils.documents.template_service import TemplateService
from app.utils.uploads import UploadedFile

logger = get_logger(__name__)

router = APIRouter(
    prefix="/api",
    tags=["document-templates"],
    route_class=AuditedAPIRoute,
)

_TemplateModel: Any = models.DocumentTemplate
_GenLogModel: Any = models.DocumentGenerationLog


def _parse_bool_flag(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in ("true", "1", "yes", "on")


def _parse_optional_int(value: str | None) -> int | None:
    if value is None or not str(value).strip():
        return None
    try:
        return int(str(value).strip())
    except ValueError:
        return None


def _resolve_coverage_template_id(session: Session, document_template_id: int | None) -> int | None:
    if not document_template_id:
        return None
    template = session.get(models.DocumentTemplate, document_template_id)
    return int(template.coverage_template_id) if template and template.coverage_template_id else None


def _serialize_template_detail(template: Any) -> DocumentTemplateDetailResponse:
    field_mappings = template.field_mappings or {
        "database_fields": [],
        "custom_fields": [],
        "extracted_variables": [],
    }
    return DocumentTemplateDetailResponse(
        id=int(template.id),
        name=str(template.name),
        description=template.description,
        category=template.category,
        template_filename=template.template_filename,
        template_path=template.template_path,
        file_size=template.file_size,
        uploaded_at=template.uploaded_at.isoformat() if template.uploaded_at else None,
        uploaded_by=template.uploaded_by,
        field_mappings=field_mappings,
        is_active=bool(template.is_active),
        requires_policy=bool(template.requires_policy),
        policy_type=template.policy_type,
        default_filename_pattern=template.default_filename_pattern,
        show_coverages=bool(template.show_coverages),
        show_certificate_holder=bool(template.show_certificate_holder),
        show_named_insured=bool(template.show_named_insured),
        template_type=str(getattr(template, "template_type", "docx") or "docx"),
        template_purpose=template.template_purpose,
        coverage_template_id=template.coverage_template_id,
        version=int(template.version or 1),
        created_at=template.created_at.isoformat() if template.created_at else None,
        updated_at=template.updated_at.isoformat() if template.updated_at else None,
    )


@router.get("/document-templates", response_model=DocumentTemplateListResponse)
def list_document_templates(
    category: Annotated[str | None, Query()] = None,
    is_active: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    per_page: Annotated[int, Query(ge=1, le=500)] = 25,
    _actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> DocumentTemplateListResponse:
    stmt = sa.select(models.DocumentTemplate)

    if category:
        stmt = stmt.where(_TemplateModel.category == category)
    if is_active is not None:
        stmt = stmt.where(_TemplateModel.is_active == _parse_bool_flag(is_active))
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(
            sa.or_(
                _TemplateModel.name.ilike(pattern),
                _TemplateModel.description.ilike(pattern),
            )
        )

    total = int(
        session.execute(sa.select(sa.func.count()).select_from(stmt.subquery())).scalar_one()
    )
    pages = math.ceil(total / per_page) if total > 0 else 0
    items: list[Any] = list(
        session.execute(
            stmt.order_by(_TemplateModel.name).offset((page - 1) * per_page).limit(per_page)
        )
        .scalars()
        .all()
    )

    # Batch generation stats in a single GROUP BY query (eliminates 2*N queries)
    template_ids = [int(t.id) for t in items]
    stats_by_id: dict[int, tuple[int, Any]] = {}
    if template_ids:
        rows = session.execute(
            sa.select(
                _GenLogModel.template_id,
                sa.func.count(_GenLogModel.id),
                sa.func.max(_GenLogModel.generated_at),
            )
            .where(
                _GenLogModel.template_id.in_(template_ids),
                _GenLogModel.success.is_(True),
            )
            .group_by(_GenLogModel.template_id)
        ).all()
        for tid, cnt, last_dt in rows:
            stats_by_id[int(tid)] = (int(cnt or 0), last_dt)

    result_items: list[DocumentTemplateSummaryResponse] = []
    for template in items:
        gen_count, last_gen_at = stats_by_id.get(int(template.id), (0, None))
        mappings = template.field_mappings or {}
        field_count = len(mappings.get("database_fields", []))
        extracted_vars = list(mappings.get("extracted_variables", []))
        result_items.append(
            DocumentTemplateSummaryResponse(
                id=int(template.id),
                name=str(template.name),
                description=template.description,
                category=template.category,
                template_filename=template.template_filename,
                file_size=template.file_size,
                uploaded_at=template.uploaded_at.isoformat() if template.uploaded_at else None,
                uploaded_by=template.uploaded_by,
                is_active=bool(template.is_active),
                requires_policy=bool(template.requires_policy),
                policy_type=template.policy_type,
                show_coverages=bool(template.show_coverages),
                show_certificate_holder=bool(template.show_certificate_holder),
                show_named_insured=bool(template.show_named_insured),
                template_type=str(getattr(template, "template_type", "docx") or "docx"),
                template_purpose=template.template_purpose,
                coverage_template_id=template.coverage_template_id,
                version=int(template.version or 1),
                field_count=field_count,
                extracted_variables=extracted_vars,
                generation_count=gen_count,
                last_generated_at=last_gen_at.isoformat() if last_gen_at else None,
                created_at=template.created_at.isoformat() if template.created_at else None,
                updated_at=template.updated_at.isoformat() if template.updated_at else None,
            )
        )

    return DocumentTemplateListResponse(
        data=result_items,
        total=total,
        page=page,
        per_page=per_page,
        pages=pages,
    )


@router.post(
    "/document-templates/upload",
    status_code=201,
    response_model=DocumentTemplateUploadResponse,
)
def upload_document_template(
    file: Annotated[UploadFile | None, File()] = None,
    name: Annotated[str | None, Form()] = None,
    description: Annotated[str | None, Form()] = None,
    category: Annotated[str | None, Form()] = None,
    requires_policy: Annotated[str | None, Form()] = None,
    policy_type: Annotated[str | None, Form()] = None,
    show_coverages: Annotated[str | None, Form()] = None,
    show_certificate_holder: Annotated[str | None, Form()] = None,
    show_named_insured: Annotated[str | None, Form()] = None,
    template_purpose: Annotated[str | None, Form()] = None,
    coverage_template_id: Annotated[str | None, Form()] = None,
    actor: models.User = Depends(require_permission("templates.manage")),
    session: Session = Depends(get_db),
) -> DocumentTemplateUploadResponse | JSONResponse:
    if file is None:
        return JSONResponse({"error": "No file provided", "message": "No file provided"}, status_code=400)
    if not file.filename:
        return JSONResponse({"error": "No file selected", "message": "No file selected"}, status_code=400)
    if not name or not name.strip():
        return JSONResponse(
            {"error": "Validation failed", "details": {"name": ["Missing data for required field."]}},
            status_code=422,
        )

    storage = UploadedFile.from_upload_file(file)

    is_valid, error_msg = TemplateService.validate_file(storage)
    if not is_valid:
        return JSONResponse({"error": error_msg, "message": error_msg}, status_code=400)

    metadata = {
        "name": name.strip(),
        "description": description or None,
        "category": (category or "general").strip() or "general",
        "requires_policy": _parse_bool_flag(requires_policy, default=False),
        "policy_type": policy_type or None,
        "show_coverages": _parse_bool_flag(show_coverages, default=False),
        "show_certificate_holder": _parse_bool_flag(show_certificate_holder, default=False),
        "show_named_insured": _parse_bool_flag(show_named_insured, default=False),
        "template_purpose": template_purpose or None,
        "coverage_template_id": _parse_optional_int(coverage_template_id),
        "uploaded_by": actor.email,
    }

    try:
        template: Any = TemplateService.save_template(storage, metadata)
        create_audit_log(
            db,
            operation="create",
            entity_type="document_template",
            entity_id=str(template.id),
            changes={"name": template.name, "category": template.category},
        )
        session.commit()
    except ValueError as exc:
        session.rollback()
        return JSONResponse({"error": str(exc), "message": str(exc)}, status_code=400)
    except Exception:
        session.rollback()
        logger.exception("document_templates.upload.failed")
        return JSONResponse({"error": "Upload failed", "message": "Upload failed"}, status_code=500)

    extracted_vars = list((template.field_mappings or {}).get("extracted_variables", []))
    return DocumentTemplateUploadResponse(
        message="Template uploaded successfully",
        template={
            "id": int(template.id),
            "name": str(template.name),
            "description": template.description,
            "category": template.category,
            "template_filename": template.template_filename,
            "file_size": template.file_size,
            "extracted_variables": extracted_vars,
            "is_active": bool(template.is_active),
            "requires_policy": bool(template.requires_policy),
            "template_type": str(getattr(template, "template_type", "docx") or "docx"),
            "version": int(template.version or 1),
            "uploaded_at": template.uploaded_at.isoformat() if template.uploaded_at else None,
            "uploaded_by": template.uploaded_by,
        },
    )


@router.get("/document-templates/{template_id}", response_model=DocumentTemplateDetailResponse)
def get_document_template(
    template_id: int,
    _actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> DocumentTemplateDetailResponse | JSONResponse:
    template = session.get(models.DocumentTemplate, template_id)
    if template is None:
        return JSONResponse({"error": "Template not found"}, status_code=404)
    return _serialize_template_detail(template)


@router.put("/document-templates/{template_id}", response_model=DocumentTemplateUpdateResponse)
def update_document_template(
    template_id: int,
    payload: DocumentTemplateUpdateRequest,
    actor: models.User = Depends(require_permission("templates.manage")),
    session: Session = Depends(get_db),
) -> DocumentTemplateUpdateResponse | JSONResponse:
    template: Any = session.get(models.DocumentTemplate, template_id)
    if template is None:
        return JSONResponse({"error": "Template not found"}, status_code=404)

    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] is not None:
        existing = session.execute(
            sa.select(models.DocumentTemplate).where(
                _TemplateModel.name == data["name"],
                _TemplateModel.id != template_id,
            )
        ).scalar_one_or_none()
        if existing is not None:
            return JSONResponse(
                {"error": f"Template with name '{data['name']}' already exists"},
                status_code=409,
            )

    direct_fields = (
        "name",
        "description",
        "category",
        "is_active",
        "requires_policy",
        "default_filename_pattern",
        "show_coverages",
        "show_certificate_holder",
        "show_named_insured",
    )
    for field in direct_fields:
        if field in data:
            setattr(template, field, data[field])
    if "policy_type" in data:
        template.policy_type = data["policy_type"] or None
    if "template_purpose" in data:
        template.template_purpose = data["template_purpose"] or None
    if "coverage_template_id" in data:
        template.coverage_template_id = data["coverage_template_id"] or None

    template.version = int(template.version or 1) + 1
    create_audit_log(
        db,
        operation="update",
        entity_type="document_template",
        entity_id=str(template.id),
        changes={"fields": sorted(data.keys()), "version": template.version},
    )
    session.commit()

    return DocumentTemplateUpdateResponse(
        message="Template updated successfully",
        template={
            "id": int(template.id),
            "name": str(template.name),
            "description": template.description,
            "category": template.category,
            "is_active": bool(template.is_active),
            "requires_policy": bool(template.requires_policy),
            "template_purpose": template.template_purpose,
            "coverage_template_id": template.coverage_template_id,
            "version": int(template.version),
        },
    )


@router.delete("/document-templates/{template_id}", response_model=DocumentTemplateDeleteResponse)
def delete_document_template(
    template_id: int,
    actor: models.User = Depends(require_permission("templates.manage")),
    session: Session = Depends(get_db),
) -> DocumentTemplateDeleteResponse | JSONResponse:
    template: Any = session.get(models.DocumentTemplate, template_id)
    if template is None:
        return JSONResponse({"error": "Template not found"}, status_code=404)

    template_name = str(template.name)
    file_path = template.template_path
    session.delete(template)
    create_audit_log(
        db,
        operation="delete",
        entity_type="document_template",
        entity_id=str(template_id),
        changes={"name": template_name},
    )
    session.commit()

    if file_path and os.path.exists(file_path):
        try:
            os.remove(file_path)
        except OSError:
            logger.warning("document_templates.delete.file_cleanup_failed", path=file_path)

    return DocumentTemplateDeleteResponse(message="Template deleted successfully")


@router.post(
    "/document-templates/{template_id}/field-mappings",
    response_model=DocumentTemplateDetailResponse,
)
def update_document_template_field_mappings(
    template_id: int,
    payload: DocumentTemplateFieldMappingsRequest,
    actor: models.User = Depends(require_permission("templates.manage")),
    session: Session = Depends(get_db),
) -> DocumentTemplateDetailResponse | JSONResponse:
    template: Any = session.get(models.DocumentTemplate, template_id)
    if template is None:
        return JSONResponse({"error": "Template not found"}, status_code=404)

    for mapping in payload.database_fields:
        table = mapping.get("source_table")
        field = mapping.get("source_field")
        if table and field:
            is_valid, error = FieldResolver.validate_mapping(table, field)
            if not is_valid:
                return JSONResponse({"error": error}, status_code=400)

    existing_mappings = template.field_mappings or {}
    extracted_vars = list(existing_mappings.get("extracted_variables", []))

    template.field_mappings = {
        "database_fields": payload.database_fields,
        "custom_fields": payload.custom_fields,
        "extracted_variables": extracted_vars,
    }
    template.version = int(template.version or 1) + 1
    create_audit_log(
        db,
        operation="update",
        entity_type="document_template",
        entity_id=str(template.id),
        changes={
            "database_fields_count": len(payload.database_fields),
            "custom_fields_count": len(payload.custom_fields),
            "version": template.version,
        },
    )
    session.commit()
    return _serialize_template_detail(template)


@router.get("/template-fields/available-tables", response_model=TemplateAvailableTablesResponse)
def get_available_template_tables(
    document_template_id: Annotated[int | None, Query(ge=1)] = None,
    _actor: models.User = Depends(require_permission("templates.manage")),
    session: Session = Depends(get_db),
) -> TemplateAvailableTablesResponse:
    coverage_template_id = _resolve_coverage_template_id(session, document_template_id)
    tables = FieldResolver.get_available_tables(coverage_template_id=coverage_template_id)
    return TemplateAvailableTablesResponse(tables=list(tables))


@router.get(
    "/template-fields/table/{table_name}/fields",
    response_model=TemplateTableFieldsResponse,
)
def get_template_table_fields(
    table_name: str,
    document_template_id: Annotated[int | None, Query(ge=1)] = None,
    _actor: models.User = Depends(require_permission("templates.manage")),
    session: Session = Depends(get_db),
) -> TemplateTableFieldsResponse | JSONResponse:
    coverage_template_id = _resolve_coverage_template_id(session, document_template_id)
    try:
        fields = FieldResolver.get_table_fields(table_name, coverage_template_id=coverage_template_id)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    return TemplateTableFieldsResponse(fields=list(fields))


@router.post("/template-fields/suggest", response_model=TemplateSuggestResponse)
def suggest_template_field_mappings(
    payload: SuggestFieldMappingsRequest,
    _actor: models.User = Depends(require_permission("templates.manage")),
    session: Session = Depends(get_db),
) -> TemplateSuggestResponse:
    coverage_template_id = _resolve_coverage_template_id(session, payload.document_template_id)
    if payload.variables:
        suggestions = FieldResolver.suggest_mappings_bulk(
            payload.variables,
            top_n=payload.top_n,
            coverage_template_id=coverage_template_id,
        )
    else:
        suggestions = FieldResolver.suggest_mappings(
            payload.variable or "",
            top_n=payload.top_n,
            coverage_template_id=coverage_template_id,
        )
    return TemplateSuggestResponse(suggestions=suggestions)


@router.post(
    "/document-templates/{template_id}/generate",
    status_code=201,
    response_model=GenerateTemplateDocumentEnvelope,
)
def generate_document_from_template(
    template_id: int,
    payload: GenerateTemplateDocumentRequest,
    actor: models.User = Depends(require_permission("documents.generate")),
    session: Session = Depends(get_db),
) -> GenerateTemplateDocumentEnvelope | JSONResponse:
    if payload.client_code:
        account = session.get(models.Account, payload.client_code)
        if account is None or not account_in_scope(actor, account):
            return JSONResponse({"error": "Account not found"}, status_code=404)

    if payload.policy_id is not None:
        quote = session.get(models.PolicyRewriteQuote, payload.policy_id)
        if quote is None:
            return JSONResponse({"error": "Policy not found"}, status_code=404)
        if payload.client_code and quote.client_customer_code != payload.client_code:
            return JSONResponse({"error": "Policy not found"}, status_code=404)
        policy_account = session.get(models.Account, quote.client_customer_code)
        if policy_account is None or not account_in_scope(actor, policy_account):
            return JSONResponse({"error": "Policy not found"}, status_code=404)

    cert_holder_id: int | None = None
    if isinstance(payload.certificate_holder, dict):
        raw_id = payload.certificate_holder.get("id")
        cert_holder_id = int(raw_id) if raw_id is not None else None
    elif payload.certificate_holder is not None:
        cert_holder_id = payload.certificate_holder.id

    named_insured_id: int | None = None
    if isinstance(payload.named_insured, dict):
        raw_id = payload.named_insured.get("id")
        named_insured_id = int(raw_id) if raw_id is not None else None
    elif payload.named_insured is not None:
        named_insured_id = payload.named_insured.id

    if named_insured_id is not None:
        member = session.get(models.AccountMember, named_insured_id)
        if member is not None and not member_in_scope(actor, member, session=session):
            return JSONResponse({"error": "Named insured not found"}, status_code=404)

    try:
        document: Any = TemplateService.generate_document(
            template_id=template_id,
            client_code=payload.client_code,
            policy_id=payload.policy_id,
            custom_values=payload.custom_values,
            certificate_holder_id=cert_holder_id,
            named_insured_id=named_insured_id,
            generated_by=actor.email,
            generated_by_user_id=actor.id,
            activity_params=payload.activity_params,
            selected_vehicle_indices=payload.selected_vehicle_indices or None,
        )
    except ValueError as exc:
        session.rollback()
        return JSONResponse({"error": str(exc)}, status_code=400)
    except Exception:
        session.rollback()
        logger.exception("document_templates.generate.failed", template_id=template_id)
        return JSONResponse({"error": "Document generation failed"}, status_code=500)

    return GenerateTemplateDocumentEnvelope(
        message="Document generated successfully",
        document=GeneratedTemplateDocumentResponse(
            id=int(document.id),
            filename=str(document.filename),
            file_path=document.file_path,
            file_size=document.file_size,
            download_url=f"/api/documents/{document.id}/download",
            client_customer_code=document.client_customer_code,
            policy_id=document.policy_id,
            uploaded_at=document.uploaded_at.isoformat() if document.uploaded_at else None,
        ),
    )


@router.get(
    "/document-templates/{template_id}/generations",
    response_model=DocumentGenerationHistoryResponse,
)
def get_document_template_generation_history(
    template_id: int,
    page: Annotated[int, Query(ge=1)] = 1,
    per_page: Annotated[int, Query(ge=1, le=500)] = 25,
    _actor: models.User = Depends(require_permission("templates.manage")),
    session: Session = Depends(get_db),
) -> DocumentGenerationHistoryResponse:
    stmt = sa.select(models.DocumentGenerationLog).where(
        _GenLogModel.template_id == template_id
    )
    total = int(
        session.execute(sa.select(sa.func.count()).select_from(stmt.subquery())).scalar_one()
    )
    pages = math.ceil(total / per_page) if total > 0 else 0
    rows: list[Any] = list(
        session.execute(
            stmt.order_by(_GenLogModel.generated_at.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
        )
        .scalars()
        .all()
    )
    return DocumentGenerationHistoryResponse(
        logs=[
            DocumentGenerationLogItemResponse(
                id=int(log.id),
                generated_at=log.generated_at.isoformat() if log.generated_at else None,
                generated_by=log.generated_by,
                success=bool(log.success),
                error_message=log.error_message,
                client_customer_code=log.client_customer_code,
                policy_id=log.policy_id,
                document_id=log.document_id,
            )
            for log in rows
        ],
        total=total,
        page=page,
        per_page=per_page,
        pages=pages,
    )
