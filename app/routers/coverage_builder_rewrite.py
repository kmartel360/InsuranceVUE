"""FastAPI router for Coverage Builder Rewrite (Track B, Slice B4).

Replaces ``app/api/coverage_builder_rewrite.py`` (components, pages, forms, and
source-context blueprints) with native FastAPI routes, Pydantic v2 contracts,
IAM ``coverage_builder.manage`` permission enforcement, account scoping on
``source-context``, and structured ``structlog`` telemetry.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import structlog
from fastapi import Body, Depends, status
from fastapi.responses import JSONResponse
from marshmallow import ValidationError as MarshmallowValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

import models
from app.api.coverage_builder_rewrite_form_schemas import (
    RewriteFormDraftSchema,
    RewriteFormSaveSchema,
)
from app.api.coverage_builder_rewrite_page_schemas import (
    RewritePageDraftSchema,
    RewritePageSaveSchema,
)
from app.api.coverage_builder_rewrite_schemas import (
    RewriteDraftSchema,
    RewriteSaveSchema,
)
from app.fastapi_deps import get_db, require_permission
from app.routers.base import create_router
from app.schemas.coverage_builder_rewrite import (
    CoverageBuilderDetailEnvelope,
    CoverageBuilderEnvelope,
    CoverageBuilderPublishReadinessEnvelope,
    CoverageBuilderPublishRequest,
    CoverageBuilderSummaryListEnvelope,
)
from app.services import coverage_builder_rewrite as service
from app.services import coverage_builder_rewrite_forms as forms_service
from app.services import coverage_builder_rewrite_pages as pages_service
from app.services import coverage_builder_rewrite_source as source_service
from app.services.auth.rbac import account_in_scope
from app.utils.audit import get_operator

logger = structlog.get_logger(__name__)

router = create_router(prefix="/api/coverage-builder-rewrite", tags=["coverage-builder-rewrite"])

_create_schema = RewriteDraftSchema()
_save_schema = RewriteSaveSchema()
_page_create_schema = RewritePageDraftSchema()
_page_save_schema = RewritePageSaveSchema()
_form_create_schema = RewriteFormDraftSchema()
_form_save_schema = RewriteFormSaveSchema()


def _failure(
    message: str,
    status_code: int,
    *,
    label: str = "Coverage Builder Rewrite request failed",
    details: Any = None,
) -> JSONResponse:
    body: dict[str, Any] = {"success": False, "error": label, "message": message}
    if details is not None:
        body["details"] = details
    return JSONResponse(status_code=status_code, content=body)


def _validation_failure(error: MarshmallowValidationError, subject: str = "component") -> JSONResponse:
    return _failure(
        f"The {subject} definition is invalid.",
        422,
        label="Validation failed",
        details=error.messages,
    )


def _service_failure(error: service.CoverageBuilderRewriteError) -> JSONResponse:
    return _failure(
        str(error),
        error.status_code,
        label=(
            "Version conflict"
            if error.status_code == 409
            else "Coverage Builder Rewrite request failed"
        ),
        details=error.details,
    )


def _operator_for(actor: models.User) -> str:
    return actor.email or actor.username or get_operator()


def _library_write(
    session: Session,
    *,
    subject: str,
    serialize: Callable[[Any], dict[str, Any]],
    action: str,
    outcome: str,
    subject_id: int | None,
    operation: Callable[[], Any],
    status_code: int = 200,
    actor_id: int,
) -> JSONResponse:
    try:
        record = operation()
        serialized = serialize(record)
        logger.info(
            "coverage_builder_rewrite.write",
            subject=subject,
            action=action,
            subject_id=serialized.get("id", subject_id),
            actor_id=actor_id,
        )
        return JSONResponse(status_code=status_code, content={"success": True, "data": serialized})
    except MarshmallowValidationError as validation_error:
        return _validation_failure(validation_error, subject)
    except service.CoverageBuilderRewriteError as service_error:
        return _service_failure(service_error)
    except StaleDataError:
        session.rollback()
        logger.info(
            "coverage_builder_rewrite.stale_data",
            subject=subject,
            action=action,
            subject_id=subject_id,
        )
        return _failure(
            f"This {subject} changed in another session. Reload the saved draft before continuing.",
            409,
            label="Version conflict",
        )
    except IntegrityError:
        session.rollback()
        logger.exception(
            "coverage_builder_rewrite.conflict",
            subject=subject,
            action=action,
            subject_id=subject_id,
        )
        return _failure(f"The {subject} could not be {outcome}.", 409)
    except SQLAlchemyError:
        session.rollback()
        logger.exception(
            "coverage_builder_rewrite.failed",
            subject=subject,
            action=action,
            subject_id=subject_id,
        )
        return _failure(f"The {subject} could not be {outcome}.", 500)


# ---------------------------------------------------------------------------
# Components
# ---------------------------------------------------------------------------


@router.get("/components", response_model=CoverageBuilderSummaryListEnvelope)
def list_components_route(
    _actor: models.User = Depends(require_permission("coverage_builder.manage")),
    _session: Session = Depends(get_db),
) -> Any:
    return {"success": True, "data": service.list_components()}


@router.post(
    "/components",
    response_model=CoverageBuilderEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def create_component_route(
    payload: dict[str, Any] = Body(...),
    actor: models.User = Depends(require_permission("coverage_builder.manage")),
    session: Session = Depends(get_db),
) -> Any:
    return _library_write(
        session,
        subject="component",
        serialize=service.serialize_component,
        action="creation",
        outcome="created",
        subject_id=None,
        operation=lambda: service.create_component(
            _create_schema.load(payload), _operator_for(actor)
        ),
        status_code=201,
        actor_id=actor.id,
    )


@router.get("/components/{component_id}", response_model=CoverageBuilderDetailEnvelope)
def get_component_route(
    component_id: int,
    _actor: models.User = Depends(require_permission("coverage_builder.manage")),
    _session: Session = Depends(get_db),
) -> Any:
    component = service.get_component(component_id)
    if component is None:
        return _failure("Component not found.", 404, label="Not found")
    return {"success": True, "data": service.serialize_component(component)}


@router.put("/components/{component_id}", response_model=CoverageBuilderEnvelope)
def save_component_route(
    component_id: int,
    payload: dict[str, Any] = Body(...),
    actor: models.User = Depends(require_permission("coverage_builder.manage")),
    session: Session = Depends(get_db),
) -> Any:
    return _library_write(
        session,
        subject="component",
        serialize=service.serialize_component,
        action="save",
        outcome="saved",
        subject_id=component_id,
        operation=lambda: service.save_component(
            component_id, _save_schema.load(payload), _operator_for(actor)
        ),
        actor_id=actor.id,
    )


@router.post("/components/{component_id}/publish", response_model=CoverageBuilderEnvelope)
def publish_component_route(
    component_id: int,
    payload: CoverageBuilderPublishRequest,
    actor: models.User = Depends(require_permission("coverage_builder.manage")),
    session: Session = Depends(get_db),
) -> Any:
    return _library_write(
        session,
        subject="component",
        serialize=service.serialize_component,
        action="publish",
        outcome="published",
        subject_id=component_id,
        operation=lambda: service.publish_component(
            component_id, payload.version, _operator_for(actor)
        ),
        actor_id=actor.id,
    )


@router.post(
    "/components/{component_id}/publish-readiness",
    response_model=CoverageBuilderPublishReadinessEnvelope,
)
def publish_component_readiness_route(
    component_id: int,
    payload: CoverageBuilderPublishRequest,
    _actor: models.User = Depends(require_permission("coverage_builder.manage")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        readiness = service.publish_readiness(component_id, payload.version)
        return {"success": True, "data": readiness}
    except service.CoverageBuilderRewriteError as service_error:
        return _service_failure(service_error)
    except SQLAlchemyError:
        session.rollback()
        logger.exception(
            "coverage_builder_rewrite.publish_readiness_failed",
            component_id=component_id,
        )
        return _failure("Could not check whether the component is ready to publish.", 500)


@router.get(
    "/components/{component_id}/versions/{number}",
    response_model=CoverageBuilderEnvelope,
)
def get_published_component_version_route(
    component_id: int,
    number: int,
    _actor: models.User = Depends(require_permission("coverage_builder.manage")),
    _session: Session = Depends(get_db),
) -> Any:
    version = service.get_published_version(component_id, number)
    if version is None:
        return _failure("Published component version not found.", 404, label="Not found")
    return {"success": True, "data": service.serialize_snapshot(version)}


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------


@router.get("/pages", response_model=CoverageBuilderEnvelope)
def list_pages_route(
    _actor: models.User = Depends(require_permission("coverage_builder.manage")),
    _session: Session = Depends(get_db),
) -> Any:
    return {"success": True, "data": pages_service.list_pages()}


@router.post(
    "/pages",
    response_model=CoverageBuilderEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def create_page_route(
    payload: dict[str, Any] = Body(...),
    actor: models.User = Depends(require_permission("coverage_builder.manage")),
    session: Session = Depends(get_db),
) -> Any:
    return _library_write(
        session,
        subject="page",
        serialize=pages_service.serialize_page,
        action="creation",
        outcome="created",
        subject_id=None,
        operation=lambda: pages_service.create_page(
            _page_create_schema.load(payload), _operator_for(actor)
        ),
        status_code=201,
        actor_id=actor.id,
    )


@router.get("/pages/{page_id}", response_model=CoverageBuilderEnvelope)
def get_page_route(
    page_id: int,
    _actor: models.User = Depends(require_permission("coverage_builder.manage")),
    _session: Session = Depends(get_db),
) -> Any:
    page = pages_service.get_page(page_id)
    if page is None:
        return _failure("Page not found.", 404, label="Not found")
    return {"success": True, "data": pages_service.serialize_page(page)}


@router.put("/pages/{page_id}", response_model=CoverageBuilderEnvelope)
def save_page_route(
    page_id: int,
    payload: dict[str, Any] = Body(...),
    actor: models.User = Depends(require_permission("coverage_builder.manage")),
    session: Session = Depends(get_db),
) -> Any:
    return _library_write(
        session,
        subject="page",
        serialize=pages_service.serialize_page,
        action="save",
        outcome="saved",
        subject_id=page_id,
        operation=lambda: pages_service.save_page(
            page_id, _page_save_schema.load(payload), _operator_for(actor)
        ),
        actor_id=actor.id,
    )


@router.post("/pages/{page_id}/publish", response_model=CoverageBuilderEnvelope)
def publish_page_route(
    page_id: int,
    payload: CoverageBuilderPublishRequest,
    actor: models.User = Depends(require_permission("coverage_builder.manage")),
    session: Session = Depends(get_db),
) -> Any:
    return _library_write(
        session,
        subject="page",
        serialize=pages_service.serialize_page,
        action="publish",
        outcome="published",
        subject_id=page_id,
        operation=lambda: pages_service.publish_page(
            page_id, payload.version, _operator_for(actor)
        ),
        actor_id=actor.id,
    )


@router.get("/pages/{page_id}/versions/{number}", response_model=CoverageBuilderEnvelope)
def get_published_page_version_route(
    page_id: int,
    number: int,
    _actor: models.User = Depends(require_permission("coverage_builder.manage")),
    _session: Session = Depends(get_db),
) -> Any:
    version = pages_service.get_published_version(page_id, number)
    if version is None:
        return _failure("Published page version not found.", 404, label="Not found")
    return {"success": True, "data": pages_service.serialize_snapshot(version)}


# ---------------------------------------------------------------------------
# Forms
# ---------------------------------------------------------------------------


@router.get("/forms", response_model=CoverageBuilderEnvelope)
def list_forms_route(
    _actor: models.User = Depends(require_permission("coverage_builder.manage")),
    _session: Session = Depends(get_db),
) -> Any:
    return {"success": True, "data": forms_service.list_forms()}


@router.post(
    "/forms",
    response_model=CoverageBuilderEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def create_form_route(
    payload: dict[str, Any] = Body(...),
    actor: models.User = Depends(require_permission("coverage_builder.manage")),
    session: Session = Depends(get_db),
) -> Any:
    return _library_write(
        session,
        subject="form",
        serialize=forms_service.serialize_form,
        action="creation",
        outcome="created",
        subject_id=None,
        operation=lambda: forms_service.create_form(
            _form_create_schema.load(payload), _operator_for(actor)
        ),
        status_code=201,
        actor_id=actor.id,
    )


@router.get("/forms/{form_id}", response_model=CoverageBuilderEnvelope)
def get_form_route(
    form_id: int,
    _actor: models.User = Depends(require_permission("coverage_builder.manage")),
    _session: Session = Depends(get_db),
) -> Any:
    form = forms_service.get_form(form_id)
    if form is None:
        return _failure("Form not found.", 404, label="Not found")
    return {"success": True, "data": forms_service.serialize_form(form)}


@router.put("/forms/{form_id}", response_model=CoverageBuilderEnvelope)
def save_form_route(
    form_id: int,
    payload: dict[str, Any] = Body(...),
    actor: models.User = Depends(require_permission("coverage_builder.manage")),
    session: Session = Depends(get_db),
) -> Any:
    return _library_write(
        session,
        subject="form",
        serialize=forms_service.serialize_form,
        action="save",
        outcome="saved",
        subject_id=form_id,
        operation=lambda: forms_service.save_form(
            form_id, _form_save_schema.load(payload), _operator_for(actor)
        ),
        actor_id=actor.id,
    )


@router.post("/forms/{form_id}/publish", response_model=CoverageBuilderEnvelope)
def publish_form_route(
    form_id: int,
    payload: CoverageBuilderPublishRequest,
    actor: models.User = Depends(require_permission("coverage_builder.manage")),
    session: Session = Depends(get_db),
) -> Any:
    return _library_write(
        session,
        subject="form",
        serialize=forms_service.serialize_form,
        action="publish",
        outcome="published",
        subject_id=form_id,
        operation=lambda: forms_service.publish_form(
            form_id, payload.version, _operator_for(actor)
        ),
        actor_id=actor.id,
    )


@router.get("/forms/{form_id}/versions/{number}", response_model=CoverageBuilderEnvelope)
def get_published_form_version_route(
    form_id: int,
    number: int,
    _actor: models.User = Depends(require_permission("coverage_builder.manage")),
    _session: Session = Depends(get_db),
) -> Any:
    version = forms_service.get_published_version(form_id, number)
    if version is None:
        return _failure("Published form version not found.", 404, label="Not found")
    return {"success": True, "data": forms_service.serialize_snapshot(version)}


@router.api_route(
    "/components/{component_id}/versions/{number}",
    methods=["PUT", "PATCH", "DELETE"],
    include_in_schema=False,
)
@router.api_route(
    "/pages/{page_id}/versions/{number}",
    methods=["PUT", "PATCH", "DELETE"],
    include_in_schema=False,
)
@router.api_route(
    "/forms/{form_id}/versions/{number}",
    methods=["PUT", "PATCH", "DELETE"],
    include_in_schema=False,
)
def reject_version_mutation_route() -> JSONResponse:
    """Ensure immutable snapshot version URLs return 405 ahead of the Flask fallback mount."""
    return JSONResponse(
        status_code=405,
        headers={"Allow": "GET"},
        content={
            "success": False,
            "error": "Method Not Allowed",
            "message": "Published versions are immutable.",
        },
    )


# ---------------------------------------------------------------------------
# Source Context (read-only locked-field preview for an account in scope)
# ---------------------------------------------------------------------------


@router.get("/source-context/{customer_code}", response_model=CoverageBuilderEnvelope)
def get_source_context_route(
    customer_code: str,
    actor: models.User = Depends(require_permission("coverage_builder.manage")),
    session: Session = Depends(get_db),
) -> Any:
    account = session.get(models.Account, customer_code)
    if account is None or not account_in_scope(actor, account):
        return _failure("Account not found.", 404, label="Not found")
    context = source_service.build_source_context(customer_code)
    if context is None:
        return _failure("Account not found.", 404, label="Not found")
    return {"success": True, "data": context}
