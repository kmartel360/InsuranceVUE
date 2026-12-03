"""Pydantic v2 request and response contracts for Auth & IAM endpoints."""

from __future__ import annotations

import re
from typing import Annotated, Literal

from pydantic import Field, field_validator

from app.validation import LenientModel

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class LoginRequest(LenientModel):
    email: Annotated[str, Field(min_length=1, max_length=256)]
    password: Annotated[str, Field(min_length=1, max_length=256)]
    remember_me: bool = True
    include_tokens: bool = True

    @field_validator("email")
    @classmethod
    def validate_email_shape(cls, value: str) -> str:
        cleaned = value.strip()
        if not _EMAIL_RE.fullmatch(cleaned):
            raise ValueError("Not a valid email address.")
        return cleaned


class LogoutRequest(LenientModel):
    refresh_token: str = ""


class RefreshRequest(LenientModel):
    refresh_token: str = ""


class ForgotPasswordRequest(LenientModel):
    email: Annotated[str, Field(min_length=1, max_length=256)]

    @field_validator("email")
    @classmethod
    def validate_email_shape(cls, value: str) -> str:
        cleaned = value.strip()
        if not _EMAIL_RE.fullmatch(cleaned):
            raise ValueError("Not a valid email address.")
        return cleaned


class ResetPasswordRequest(LenientModel):
    reset_token: Annotated[str, Field(min_length=1)]
    new_password: Annotated[str, Field(min_length=12, max_length=256)]

    @field_validator("new_password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if not re.search(r"[A-Z]", value):
            raise ValueError("Password must contain at least one uppercase letter.")
        if not re.search(r"[a-z]", value):
            raise ValueError("Password must contain at least one lowercase letter.")
        if not re.search(r"[0-9]", value):
            raise ValueError("Password must contain at least one number.")
        return value


class AuthRoleResponse(LenientModel):
    id: int
    name: str


class AuthUserResponse(LenientModel):
    id: int
    email: str
    username: str | None
    active: bool
    is_admin: bool
    brokerage_id: int | None
    branch_id: int | None
    roles: list[AuthRoleResponse]
    permissions: list[str] = Field(default_factory=list)
    effective_scope: str = "none"


class LoginResponse(LenientModel):
    user: AuthUserResponse
    message: str
    csrf_token: str
    access_token: str | None = None
    refresh_token: str | None = None


class RefreshResponse(LenientModel):
    message: str
    csrf_token: str
    access_token: str | None = None
    refresh_token: str | None = None


class VerifyResponse(LenientModel):
    user: AuthUserResponse
    csrf_token: str


class MessageResponse(LenientModel):
    message: str


class GoogleAuthUrlResponse(LenientModel):
    auth_url: str


class GoogleSignInStatusResponse(LenientModel):
    linked: bool
    email: str | None


class AuthProviderInfo(LenientModel):
    id: str
    name: str
    kind: Literal["password", "oidc"]
    enabled: bool
    login_url: str | None = None
