"""Typed System Settings & Document Settings domain service."""

from __future__ import annotations

import json
import os
import posixpath
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import sqlalchemy as sa
from sqlalchemy.orm import Session

import models
from app.config import get_config
from app.extensions import db
from app.observability import get_logger
from app.services.auth.auth_service import (
    REFRESH_TOKEN_EXPIRATION_DAYS,
    _access_token_expiry_hours,
    password_reset_expiry_hours,
)
from app.services.auth.oidc import list_enabled_providers
from app.utils.core.audit import create_audit_log
from app.utils.core.settings_service import SettingsService

logger = get_logger(__name__)

_PATH_KEYS = frozenset({
    "documents.client_storage_path",
    "documents.template_storage_path",
    "documents.generated_output_path",
})
_BLOCKED_ABS_ROOTS = frozenset({
    "etc",
    "proc",
    "sys",
    "root",
    "bin",
    "sbin",
    "usr",
    "dev",
    "boot",
    "lib",
    "lib64",
})


class SystemSettingsError(Exception):
    """Typed domain error for System Settings operations."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _naive_utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def serialize_setting(setting: models.SystemSettings) -> dict[str, Any]:
    return {
        "id": setting.id,
        "key": setting.key,
        "value": setting.get_typed_value(),
        "value_type": setting.value_type,
        "category": setting.category,
        "description": setting.description,
        "is_editable": bool(setting.is_editable),
        "created_at": setting.created_at.isoformat() if setting.created_at else None,
        "updated_at": setting.updated_at.isoformat() if setting.updated_at else None,
    }


def list_settings(
    session: Session,
    *,
    category: str | None = None,
    include_non_editable: bool = True,
    search: str = "",
    page: int = 1,
    per_page: int = 100,
) -> dict[str, Any]:
    stmt = sa.select(models.SystemSettings)
    if category:
        stmt = stmt.where(models.SystemSettings.category == category)
    if not include_non_editable:
        stmt = stmt.where(models.SystemSettings.is_editable.is_(True))
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(
            sa.or_(
                models.SystemSettings.key.ilike(pattern),
                models.SystemSettings.description.ilike(pattern),
            )
        )

    total = int(
        session.execute(sa.select(sa.func.count()).select_from(stmt.subquery())).scalar_one() or 0
    )
    rows = list(
        session.execute(
            stmt.order_by(models.SystemSettings.category, models.SystemSettings.key)
            .limit(per_page)
            .offset((page - 1) * per_page)
        )
        .scalars()
        .all()
    )

    if category:
        return {
            "category": category,
            "data": [serialize_setting(s) for s in rows],
            "total": total,
            "page": page,
            "per_page": per_page,
        }

    grouped: dict[str, list[dict[str, Any]]] = {}
    for setting in rows:
        grouped.setdefault(setting.category, []).append(serialize_setting(setting))
    return {
        "data": grouped,
        "total": total,
        "page": page,
        "per_page": per_page,
    }


def get_setting(session: Session, setting_id: int) -> dict[str, Any]:
    setting = session.get(models.SystemSettings, setting_id)
    if setting is None:
        raise SystemSettingsError("System setting not found", 404)
    return serialize_setting(setting)


def _coerce_and_validate_setting_value(setting: models.SystemSettings, raw_value: Any) -> Any:
    try:
        if setting.value_type == "int":
            if isinstance(raw_value, bool):
                raise ValueError("Boolean is not a valid integer.")
            typed_value: Any = int(raw_value)
        elif setting.value_type == "float":
            if isinstance(raw_value, bool):
                raise ValueError("Boolean is not a valid number.")
            typed_value = float(raw_value)
        elif setting.value_type == "bool":
            if isinstance(raw_value, str):
                lowered = raw_value.strip().lower()
                if lowered in ("true", "1", "yes"):
                    typed_value = True
                elif lowered in ("false", "0", "no"):
                    typed_value = False
                else:
                    raise ValueError("Expected true or false.")
            else:
                typed_value = bool(raw_value)
        elif setting.value_type == "json":
            if isinstance(raw_value, str):
                typed_value = json.loads(raw_value)
            else:
                json.dumps(raw_value)
                typed_value = raw_value
        else:
            typed_value = "" if raw_value is None else str(raw_value).strip()
    except (ValueError, TypeError) as exc:
        raise SystemSettingsError(f"Invalid value for type {setting.value_type}: {exc}", 400) from exc

    # Per-key domain invariants
    if setting.key == "system.timezone":
        if not typed_value:
            raise SystemSettingsError("Timezone is required.", 422)
        try:
            ZoneInfo(str(typed_value))
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise SystemSettingsError(f"Invalid IANA timezone '{typed_value}'.", 422) from exc

    elif setting.key == "documents.max_upload_size_mb":
        if not (1 <= int(typed_value) <= 100):
            raise SystemSettingsError("Max upload size must be between 1 and 100 MB.", 422)

    elif setting.key == "liability_slip_category_name":
        if not str(typed_value).strip():
            raise SystemSettingsError("Liability slip category name cannot be empty.", 422)

    elif setting.key in _PATH_KEYS:
        cleaned = str(typed_value).strip()
        if not cleaned:
            raise SystemSettingsError("Storage path cannot be empty.", 422)
        normalized = cleaned.replace("\\", "/")
        parts = normalized.split("/")
        if ".." in parts:
            raise SystemSettingsError("Storage path cannot contain parent directory traversal ('..').", 422)
        if normalized.startswith("/"):
            collapsed = posixpath.normpath(normalized)
            non_empty = [p for p in collapsed.split("/") if p]
            if not non_empty or non_empty[0].lower() in _BLOCKED_ABS_ROOTS:
                raise SystemSettingsError(
                    "Storage path cannot target a protected system directory.", 422
                )
        typed_value = cleaned

    return typed_value


def update_setting(
    session: Session,
    setting_id: int,
    raw_value: Any,
    *,
    actor: models.User,
) -> dict[str, Any]:
    setting = session.get(models.SystemSettings, setting_id)
    if setting is None:
        raise SystemSettingsError("System setting not found", 404)
    if not setting.is_editable:
        raise SystemSettingsError("This setting is read-only and cannot be modified.", 403)

    typed_value = _coerce_and_validate_setting_value(setting, raw_value)
    old_value = setting.value
    setting.set_typed_value(typed_value)
    setting.updated_at = _naive_utc_now()

    create_audit_log(
        db,
        operation="update",
        entity_type="system_settings",
        entity_id=setting.id,
        changes={
            "key": setting.key,
            "old_value": old_value,
            "new_value": setting.value,
        },
        note=f"Updated by {actor.email}",
    )
    session.commit()
    SettingsService.clear_cache()
    logger.info(
        "system_settings.updated",
        key=setting.key,
        setting_id=setting.id,
        actor_user_id=actor.id,
    )
    return serialize_setting(setting)


def clear_settings_cache(session: Session, *, actor: models.User) -> None:
    SettingsService.clear_cache()
    create_audit_log(
        db,
        operation="clear_cache",
        entity_type="system_settings",
        entity_id="cache",
        changes={"action": "settings_cache_cleared"},
        note=f"Cleared by {actor.email}",
    )
    session.commit()
    logger.info("system_settings.cache_cleared", actor_user_id=actor.id)


def get_app_timezone_name() -> str:
    tz = SettingsService.get("system.timezone", default="America/Toronto", category="system")
    return str(tz or "America/Toronto")


def get_operational_status() -> dict[str, Any]:
    google_configured = bool(
        (get_config("GOOGLE_CLIENT_ID") or os.environ.get("GOOGLE_CLIENT_ID"))
        and (get_config("GOOGLE_CLIENT_SECRET") or os.environ.get("GOOGLE_CLIENT_SECRET"))
    )
    smtp_configured = bool(
        os.environ.get("GMAIL_USER", "").strip() and os.environ.get("GMAIL_APP_PASSWORD", "").strip()
    )
    from app.config import get_app_env
    from app.services.redis_client import check_redis_connection

    return {
        "environment": get_app_env(),
        "timezone": get_app_timezone_name(),
        "token_policy": {
            "access_token_hours": _access_token_expiry_hours(),
            "refresh_token_days": REFRESH_TOKEN_EXPIRATION_DAYS,
            "password_reset_hours": password_reset_expiry_hours(),
        },
        "auth_providers": list_enabled_providers(),
        "google_oauth_configured": google_configured,
        "smtp_configured": smtp_configured,
        "redis": check_redis_connection(),
    }
