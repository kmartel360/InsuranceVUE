"""FastAPI router for Prospects and Rewrite X-Dates (/api/prospects/*).

Replaces the legacy Flask ``app/api/prospects.py`` routes.
"""

from __future__ import annotations

from typing import Any

from fastapi import Depends, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import models
from app.fastapi_deps import get_db, require_permission
from app.observability import get_logger
from app.routers.base import create_router
from app.schemas.prospects import (
    ProspectConvertRequest,
    ProspectConvertResponse,
    ProspectCreateRequest,
    ProspectDeleteResponse,
    ProspectDetailResponse,
    ProspectEmailLogRequest,
    ProspectEmailLogResponse,
    ProspectsListResponse,
    ProspectStatusLiteral,
    ProspectUpdateRequest,
    XDateActionEnvelope,
    XDateActionRequest,
    XDatesListResponse,
)
from app.services.crm import (
    CrmServiceError,
    apply_prospect_x_date_action,
    convert_prospect,
    create_prospect,
    delete_prospect,
    get_prospect,
    list_prospects,
    list_upcoming_x_dates,
    log_prospect_email,
    update_prospect,
)
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError

logger = get_logger(__name__)

router = create_router(prefix="/api/prospects", tags=["Prospects"])


def _crm_error_response(exc: CrmServiceError) -> JSONResponse:
    error_label = "Not found" if exc.status_code == 404 else "Prospect operation failed"
    return JSONResponse(
        status_code=exc.status_code,
        content={"success": False, "error": error_label, "message": exc.message},
    )


@router.get("", response_model=ProspectsListResponse)
def list_prospects_route(
    status_param: str | None = Query(default=None, alias="status"),
    source: str | None = Query(default=None),
    assigned_user_id: int | None = Query(default=None, ge=1),
    brokerage_id: int | None = Query(default=None, ge=1),
    branch_id: int | None = Query(default=None, ge=1),
    search: str | None = Query(default=None),
    page: int | None = Query(default=None, ge=1),
    per_page: int = Query(default=50, ge=1, le=500),
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    return list_prospects(
        session,
        user=user,
        status_filter=status_param,
        source_filter=source,
        assigned_user_id=assigned_user_id,
        brokerage_id=brokerage_id,
        branch_id=branch_id,
        search=search,
        page=page,
        per_page=per_page,
    )


@router.post("", response_model=ProspectDetailResponse, status_code=status.HTTP_201_CREATED)
def create_prospect_route(
    payload: ProspectCreateRequest,
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    raw = payload.model_dump(exclude_unset=True)
    try:
        data = create_prospect(session, actor=actor, payload=raw)
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    return {"success": True, "data": data}


# Register /x-dates BEFORE /{prospect_id} so static path matches first
@router.get("/x-dates", response_model=XDatesListResponse)
def list_x_dates_route(
    days: int = Query(default=90, ge=0, le=365),
    lob: str | None = Query(default=None, max_length=128),
    status_param: ProspectStatusLiteral | None = Query(default=None, alias="status"),
    user: models.User = Depends(require_permission("clients.read")),
    _session: Session = Depends(get_db),
) -> Any:
    try:
        rows = list_upcoming_x_dates(
            user=user,
            days=days,
            lob=lob,
            status_filter=status_param,
        )
    except SQLAlchemyError:
        logger.exception("crm.prospect.x_dates_load_failed")
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": "Server error", "message": "Could not load X-Dates."},
        )
    return {"success": True, "data": rows}


@router.post("/x-dates/{quote_id}/action", response_model=XDateActionEnvelope)
def act_on_x_date_route(
    quote_id: int,
    payload: XDateActionRequest,
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        result = apply_prospect_x_date_action(
            session,
            actor=actor,
            quote_id=quote_id,
            action=payload.action,
            version=payload.version,
        )
    except PolicyRewriteQuoteError as exc:
        session.rollback()
        return JSONResponse(
            status_code=exc.status_code,
            content={"success": False, "error": "X-date action failed", "message": str(exc)},
        )
    except SQLAlchemyError:
        session.rollback()
        logger.exception("crm.prospect.x_date_action_failed", quote_id=quote_id)
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": "Server error", "message": "Could not update X-date."},
        )
    return {"success": True, "data": result}


@router.get("/{prospect_id}", response_model=ProspectDetailResponse)
def get_prospect_route(
    prospect_id: str,
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        data = get_prospect(session, user=user, prospect_id=prospect_id)
    except CrmServiceError as exc:
        return _crm_error_response(exc)
    return {"success": True, "data": data}


@router.put("/{prospect_id}", response_model=ProspectDetailResponse)
def update_prospect_route(
    prospect_id: str,
    payload: ProspectUpdateRequest,
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    updates = payload.model_dump(exclude_unset=True)
    try:
        data = update_prospect(session, actor=actor, prospect_id=prospect_id, updates=updates)
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    return {"success": True, "data": data}


@router.delete("/{prospect_id}", response_model=ProspectDeleteResponse)
def delete_prospect_route(
    prospect_id: str,
    actor: models.User = Depends(require_permission("clients.delete")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        delete_prospect(session, actor=actor, prospect_id=prospect_id)
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    return {"success": True, "message": "Prospect deleted."}


@router.post(
    "/{prospect_id}/convert",
    response_model=ProspectConvertResponse,
    status_code=status.HTTP_201_CREATED,
)
def convert_prospect_route(
    prospect_id: str,
    payload: ProspectConvertRequest,
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return convert_prospect(
            session,
            actor=actor,
            prospect_id=prospect_id,
            version=payload.version,
        )
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)


@router.post("/{prospect_id}/log-email", response_model=ProspectEmailLogResponse)
def log_prospect_email_route(
    prospect_id: str,
    payload: ProspectEmailLogRequest,
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return log_prospect_email(
            session,
            actor=actor,
            prospect_id=prospect_id,
            data=payload.model_dump(),
        )
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    except PolicyRewriteQuoteError as exc:
        session.rollback()
        return JSONResponse(
            status_code=exc.status_code,
            content={"success": False, "error": "Prospect follow-up failed", "message": str(exc)},
        )
    except SQLAlchemyError:
        session.rollback()
        logger.exception("crm.prospect.log_email_failed", prospect_id=prospect_id)
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": "Server error",
                "message": "The prospect follow-up could not be saved.",
            },
        )
