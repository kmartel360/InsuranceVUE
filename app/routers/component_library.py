"""FastAPI router for the Shared Component Library (`/api/template-management/section-library`).

Replaces the legacy Flask ``app/api/commercial_app/form_components.py`` routes while adding:
- Explicit ``templates.manage`` RBAC on create, update, soft-delete, and permanent-delete mutations
- Committed ``AuditLog`` entries on every mutation
- Batched ``JOIN`` on ``/usage`` (eliminating N+1 queries)
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

import models
from app.extensions import db as flask_db
from app.fastapi_deps import get_current_user, get_db, require_permission
from app.routers.base import AuditedAPIRoute
from app.schemas.component_library import (
    ComponentLibraryMessageResponse,
    FormComponentCreateRequest,
    FormComponentListResponse,
    FormComponentResponse,
    FormComponentReusabilityInfo,
    FormComponentUpdateRequest,
    FormComponentUsageEntryResponse,
    FormComponentUsageResponse,
)
from app.services.commercial_app.field_rename_service import cascade_component_rename
from app.utils.core.audit import create_audit_log

router = APIRouter(
    prefix="/api/template-management",
    tags=["component-library"],
    route_class=AuditedAPIRoute,
)

_ComponentModel: Any = models.FormComponent
_LinkModel: Any = models.TemplateSectionComponents
_SectionModel: Any = models.TemplateSection


def _fields_by_uid(field_schema: Any) -> dict[str, str]:
    """Map each field's stable ``_uid`` to its current name/key for diffing renames."""
    fields = (field_schema or {}).get("fields") or [] if isinstance(field_schema, dict) else []
    result: dict[str, str] = {}
    for field in fields:
        if not isinstance(field, dict):
            continue
        uid = field.get("_uid")
        key = field.get("name") or field.get("key")
        if uid and key:
            result[str(uid)] = str(key)
    return result


def _serialize_component(
    component: Any,
    *,
    rename_cascade: dict[str, Any] | None = None,
) -> dict[str, Any]:
    usage_count = int(component.usage_count or 0)
    used_in = component.used_in_components or []
    payload = FormComponentResponse(
        id=int(component.id),
        code=str(component.code),
        name=str(component.name),
        display_label=component.display_label,
        category=component.category,
        description=component.description,
        section_type=component.section_type,
        vue_component_name=component.vue_component_name,
        field_schema=component.field_schema,
        usage_count=usage_count,
        used_in_components=used_in,
        icon=component.icon,
        default_props=component.default_props,
        is_active=bool(component.is_active),
        created_at=component.created_at.isoformat() if component.created_at else None,
        updated_at=component.updated_at.isoformat() if component.updated_at else None,
        reusability_info=FormComponentReusabilityInfo(
            usage_count=usage_count,
            is_reusable=usage_count > 1,
            used_in_components=list(used_in) if isinstance(used_in, list) else [],
        ),
        _rename_cascade=rename_cascade,
    )
    data = payload.model_dump(by_alias=True)
    if rename_cascade is None:
        data.pop("_rename_cascade", None)
    return data


@router.get("/section-library", response_model=FormComponentListResponse)
def list_component_library(
    section_type: Annotated[str | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
    is_active: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int | None, Query(ge=1, le=500)] = None,
    per_page: Annotated[int | None, Query(ge=1, le=500)] = None,
    _actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    effective_limit = limit or per_page or 200
    query = session.query(models.FormComponent)
    if section_type:
        query = query.filter(_ComponentModel.section_type == section_type)
    if category:
        query = query.filter(_ComponentModel.category == category)
    if is_active is not None:
        query = query.filter(_ComponentModel.is_active == (is_active.strip().lower() == "true"))

    total = int(query.count())
    components = (
        query.order_by(_ComponentModel.category, _ComponentModel.name)
        .offset((page - 1) * effective_limit)
        .limit(effective_limit)
        .all()
    )

    all_categories = [
        str(row[0])
        for row in session.query(_ComponentModel.category)
        .filter(_ComponentModel.category.isnot(None))
        .distinct()
        .order_by(_ComponentModel.category)
        .all()
    ]

    return {
        "components": [_serialize_component(c) for c in components],
        "total": total,
        "page": page,
        "limit": effective_limit,
        "categories": all_categories,
    }


@router.get("/section-library/{component_id}", response_model=FormComponentResponse)
def get_component_library_item(
    component_id: int,
    _actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> dict[str, Any] | JSONResponse:
    component = session.get(models.FormComponent, component_id)
    if component is None:
        return JSONResponse({"error": "Component not found"}, status_code=404)
    return _serialize_component(component)


@router.post("/section-library", status_code=201, response_model=FormComponentResponse)
def create_component_library_item(
    payload: FormComponentCreateRequest,
    actor: models.User = Depends(require_permission("templates.manage")),
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    base_code = payload.code.strip()
    unique_code = base_code
    suffix = 2
    while (
        session.query(_ComponentModel.id)
        .filter(_ComponentModel.code == unique_code)
        .first()
        is not None
    ):
        unique_code = f"{base_code}_{suffix}"
        suffix += 1

    component: Any = _ComponentModel(
        code=unique_code,
        name=payload.name.strip(),
        display_label=payload.display_label,
        category=payload.category,
        description=payload.description,
        section_type=payload.section_type,
        vue_component_name=payload.vue_component_name,
        field_schema=payload.field_schema,
        icon=payload.icon,
        default_props=payload.default_props,
        is_active=payload.is_active,
    )
    session.add(component)
    session.flush()
    create_audit_log(
        flask_db,
        operation="create",
        entity_type="form_component",
        entity_id=str(component.id),
        changes={"code": component.code, "name": component.name},
    )
    session.commit()
    return _serialize_component(component)


@router.put("/section-library/{component_id}", response_model=FormComponentResponse)
def update_component_library_item(
    component_id: int,
    payload: FormComponentUpdateRequest,
    actor: models.User = Depends(require_permission("templates.manage")),
    session: Session = Depends(get_db),
) -> dict[str, Any] | JSONResponse:
    component: Any = session.get(models.FormComponent, component_id)
    if component is None:
        return JSONResponse({"error": "Component not found"}, status_code=404)

    data = payload.model_dump(exclude_unset=True)
    new_code = data["code"].strip() if isinstance(data.get("code"), str) else None
    if new_code and new_code != component.code:
        duplicate = (
            session.query(_ComponentModel.id)
            .filter(_ComponentModel.code == new_code, _ComponentModel.id != component_id)
            .first()
        )
        if duplicate is not None:
            return JSONResponse(
                {"errors": {"code": [f'Code "{new_code}" is already used by another component.']}},
                status_code=400,
            )

    old_code = str(component.code)
    old_fields_by_uid = _fields_by_uid(component.field_schema)

    for field, value in data.items():
        if field == "code" and isinstance(value, str):
            setattr(component, field, value.strip())
        else:
            setattr(component, field, value)

    new_fields_by_uid = _fields_by_uid(component.field_schema)
    key_renames = [
        (old_key, new_fields_by_uid[uid])
        for uid, old_key in old_fields_by_uid.items()
        if uid in new_fields_by_uid and new_fields_by_uid[uid] != old_key
    ]
    rename_summary = cascade_component_rename(old_code, str(component.code), key_renames)

    create_audit_log(
        flask_db,
        operation="update",
        entity_type="form_component",
        entity_id=str(component.id),
        changes={"fields": sorted(data.keys()), "code": component.code},
    )
    session.commit()

    cascade = (
        rename_summary
        if rename_summary.get("coverage_records_updated")
        or rename_summary.get("template_mappings_updated")
        else None
    )
    return _serialize_component(component, rename_cascade=cascade)


@router.delete(
    "/section-library/{component_id}",
    response_model=ComponentLibraryMessageResponse,
)
def deactivate_component_library_item(
    component_id: int,
    actor: models.User = Depends(require_permission("templates.manage")),
    session: Session = Depends(get_db),
) -> ComponentLibraryMessageResponse | JSONResponse:
    component: Any = session.get(models.FormComponent, component_id)
    if component is None:
        return JSONResponse({"error": "Component not found"}, status_code=404)

    component.is_active = False
    create_audit_log(
        flask_db,
        operation="deactivate",
        entity_type="form_component",
        entity_id=str(component.id),
        changes={"code": component.code, "is_active": False},
    )
    session.commit()
    return ComponentLibraryMessageResponse(message="Component deactivated successfully")


@router.delete(
    "/section-library/{component_id}/permanent",
    response_model=ComponentLibraryMessageResponse,
)
def permanently_delete_component_library_item(
    component_id: int,
    actor: models.User = Depends(require_permission("templates.manage")),
    session: Session = Depends(get_db),
) -> ComponentLibraryMessageResponse | JSONResponse:
    component: Any = session.get(models.FormComponent, component_id)
    if component is None:
        return JSONResponse({"error": "Component not found"}, status_code=404)

    code = str(component.code)
    session.delete(component)
    create_audit_log(
        flask_db,
        operation="delete",
        entity_type="form_component",
        entity_id=str(component_id),
        changes={"code": code, "permanent": True},
    )
    session.commit()
    return ComponentLibraryMessageResponse(message="Component permanently deleted")


@router.get(
    "/section-library/{component_id}/usage",
    response_model=FormComponentUsageResponse,
)
def get_component_library_item_usage(
    component_id: int,
    _actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> FormComponentUsageResponse | JSONResponse:
    component: Any = session.get(models.FormComponent, component_id)
    if component is None:
        return JSONResponse({"error": "Component not found"}, status_code=404)

    rows = (
        session.query(_LinkModel, _SectionModel)
        .join(_SectionModel, _LinkModel.wizard_step_id == _SectionModel.id)
        .filter(_LinkModel.form_component_id == component_id)
        .all()
    )
    sections = [
        FormComponentUsageEntryResponse(
            section_id=int(section.id),
            section_code=section.code,
            section_name=section.name,
            is_required=bool(link.is_required),
            order_position=link.order_position,
        )
        for link, section in rows
    ]
    return FormComponentUsageResponse(
        component_id=int(component.id),
        component_code=str(component.code),
        component_name=str(component.name),
        usage_count=len(sections),
        used_in_components=sections,
    )
