"""Pydantic v2 request and response contracts for System Settings and Document Settings."""

from __future__ import annotations

from typing import Any

from app.schemas.auth import AuthProviderInfo
from app.validation import LenientModel


class SystemSettingValueRequest(LenientModel):
    value: Any


class SystemSettingResponse(LenientModel):
    id: int
    key: str
    value: Any
    value_type: str
    category: str
    description: str | None = None
    is_editable: bool
    created_at: str | None = None
    updated_at: str | None = None


class SystemSettingsGroupedResponse(LenientModel):
    data: dict[str, list[SystemSettingResponse]]
    total: int
    page: int
    per_page: int


class SystemSettingsCategoryResponse(LenientModel):
    category: str
    data: list[SystemSettingResponse]
    total: int
    page: int
    per_page: int


class SystemSettingEnvelope(LenientModel):
    data: SystemSettingResponse


class SystemSettingUpdateResponse(LenientModel):
    message: str
    data: SystemSettingResponse


class AppTimezoneResponse(LenientModel):
    timezone: str


class TokenPolicyResponse(LenientModel):
    access_token_hours: int
    refresh_token_days: int
    password_reset_hours: int


class RedisStatusResponse(LenientModel):
    configured: bool
    connected: bool
    latency_ms: float | None = None
    server_version: str | None = None
    error: str | None = None


class SystemOperationalStatusResponse(LenientModel):
    environment: str
    timezone: str
    token_policy: TokenPolicyResponse
    auth_providers: list[AuthProviderInfo]
    google_oauth_configured: bool
    github_copilot_configured: bool
    smtp_configured: bool
    redis: RedisStatusResponse
