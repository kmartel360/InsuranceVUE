"""FastAPI router for Client Activities (/api/activities/*).

Replaces the legacy Flask ``app/api/activities.py`` routes.
"""

from __future__ import annotations

from typing import Any

from fastapi import Depends, Query, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

import models
from app.fastapi_deps import get_db, require_permission
from app.routers.base import create_router
from app.schemas.activities import (
    ActivitiesPaginatedResponse,
    ActivityBulkCloseResponse,
    ActivityBulkIdsRequest,
    ActivityBulkOpenResponse,
    ActivityCreateRequest,
    ActivityResponse,
    ActivityStatisticsResponse,
    ActivityUpdateRequest,
)
from app.services.crm import (
    CrmServiceError,
    bulk_close_activities,
    bulk_open_activities,
    create_activity,
    delete_activity,
    export_activities_ics,
    get_activity,
    get_activity_statistics,
    list_activities,
    update_activity,
)

router = create_router(prefix="/api/activities", tags=["Activities"])


def _handle_error(exc: CrmServiceError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"error": exc.message})


@router.get("", response_model=ActivitiesPaginatedResponse | list[ActivityResponse])
def list_activities_route(
    request: Request,
    page: int | None = Query(default=None, ge=1),
    limit: int | None = Query(default=None, ge=1, le=1000),
    per_page: int | None = Query(default=None, ge=1, le=1000),
    sort: str = Query(default="created_at"),
    order: str = Query(default="desc"),
    include: str | None = Query(default=None),
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    return list_activities(
        session,
        user=user,
        query_params=request.query_params,
        page=page,
        limit=limit,
        per_page=per_page,
        sort=sort,
        order=order,
        include=include,
    )


@router.get("/statistics", response_model=ActivityStatisticsResponse)
def get_activity_statistics_route(
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    return get_activity_statistics(session, user=user)


@router.get("/export.ics", response_class=Response)
def export_activities_ics_route(
    request: Request,
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Response:
    ics_content = export_activities_ics(session, user=user, query_params=request.query_params)
    return Response(
        content=ics_content,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="activities.ics"'},
    )


@router.post("/bulk-close", response_model=ActivityBulkCloseResponse)
def bulk_close_activities_route(
    payload: ActivityBulkIdsRequest,
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    closed_count = bulk_close_activities(session, actor=actor, activity_ids=payload.activity_ids)
    return {
        "message": f"Successfully closed {closed_count} activities",
        "closed_count": closed_count,
    }


@router.post("/bulk-open", response_model=ActivityBulkOpenResponse)
def bulk_open_activities_route(
    payload: ActivityBulkIdsRequest,
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    opened_count = bulk_open_activities(session, actor=actor, activity_ids=payload.activity_ids)
    return {
        "message": f"Successfully reopened {opened_count} activities",
        "opened_count": opened_count,
    }


@router.post("", response_model=ActivityResponse, status_code=status.HTTP_201_CREATED)
def create_activity_route(
    payload: ActivityCreateRequest,
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return create_activity(
            session,
            actor=actor,
            activity_type=payload.activity_type,
            title=payload.title,
            source=payload.source,
            description=payload.description,
            notes=payload.notes,
            status=payload.status,
            priority=payload.priority,
            client_customer_code=payload.client_customer_code,
            related_policy_id=payload.related_policy_id,
            related_document_id=payload.related_document_id,
            assigned_to_user_id=payload.assigned_to_user_id,
            follow_up_date=payload.follow_up_date,
            reminder_sent=payload.reminder_sent,
            sync_to_google=payload.sync_to_google,
        )
    except CrmServiceError as exc:
        return _handle_error(exc)


@router.get("/{activity_id}", response_model=ActivityResponse)
def get_activity_route(
    activity_id: int,
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return get_activity(session, user=user, activity_id=activity_id)
    except CrmServiceError as exc:
        return _handle_error(exc)


@router.put("/{activity_id}", response_model=ActivityResponse)
def update_activity_route(
    activity_id: int,
    payload: ActivityUpdateRequest,
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    updates = payload.model_dump(exclude_unset=True)
    sync_to_google = updates.pop("sync_to_google", None)
    try:
        return update_activity(
            session,
            actor=actor,
            activity_id=activity_id,
            updates=updates,
            sync_to_google=sync_to_google,
        )
    except CrmServiceError as exc:
        return _handle_error(exc)


@router.delete(
    "/{activity_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_activity_route(
    activity_id: int,
    actor: models.User = Depends(require_permission("clients.delete")),
    session: Session = Depends(get_db),
) -> Response:
    try:
        delete_activity(session, actor=actor, activity_id=activity_id)
    except CrmServiceError as exc:
        return _handle_error(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
