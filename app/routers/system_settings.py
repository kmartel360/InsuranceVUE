"""FastAPI System Settings & Document Settings router.

Replaces the legacy Flask ``app/api/system_settings.py`` module.
"""

from __future__ import annotations

from typing import Any

from fastapi import Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

import models
from app.fastapi_deps import get_current_user, get_db, require_admin
from app.routers.base import create_router
from app.schemas.auth import MessageResponse
from app.schemas.system_settings import (
    AppTimezoneResponse,
    SystemOperationalStatusResponse,
    SystemSettingEnvelope,
    SystemSettingsCategoryResponse,
    SystemSettingsGroupedResponse,
    SystemSettingUpdateResponse,
    SystemSettingValueRequest,
)
from app.services.system_settings_service import (
    SystemSettingsError,
    clear_settings_cache,
    get_app_timezone_name,
    get_operational_status,
    get_setting,
    list_settings,
    update_setting,
)

router = create_router(prefix="/api/system-settings", tags=["System Settings"])


def _handle_error(exc: SystemSettingsError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"error": exc.message})


@router.get(
    "",
    response_model=SystemSettingsGroupedResponse | SystemSettingsCategoryResponse,
)
def get_system_settings(
    category: str | None = Query(default=None),
    include_non_editable: bool = Query(default=True),
    search: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=100, ge=1, le=500),
    _admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    return list_settings(
        session,
        category=category.strip() if category else None,
        include_non_editable=include_non_editable,
        search=search.strip(),
        page=page,
        per_page=per_page,
    )


@router.get("/timezone", response_model=AppTimezoneResponse)
def get_app_timezone(
    _current_user: models.User = Depends(get_current_user),
    _session: Session = Depends(get_db),
) -> Any:
    return {"timezone": get_app_timezone_name()}


@router.get("/status", response_model=SystemOperationalStatusResponse)
def get_system_status(
    _admin: models.User = Depends(require_admin),
    _session: Session = Depends(get_db),
) -> Any:
    return get_operational_status()


@router.post("/cache/clear", response_model=MessageResponse)
def clear_cache_endpoint(
    admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    clear_settings_cache(session, actor=admin)
    return {"message": "Settings cache cleared successfully"}


@router.get("/{setting_id}", response_model=SystemSettingEnvelope)
def get_system_setting(
    setting_id: int,
    _admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return {"data": get_setting(session, setting_id)}
    except SystemSettingsError as exc:
        return _handle_error(exc)


@router.put("/{setting_id}", response_model=SystemSettingUpdateResponse)
def update_system_setting(
    setting_id: int,
    payload: SystemSettingValueRequest,
    admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        updated = update_setting(session, setting_id, payload.value, actor=admin)
    except SystemSettingsError as exc:
        return _handle_error(exc)
    return {"message": "Setting updated successfully", "data": updated}
