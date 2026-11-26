"""Shared FastAPI router primitives: audited route class, security headers, and CORS helpers."""

from __future__ import annotations

import os
from collections.abc import Callable
from enum import Enum
from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.routing import APIRoute
from flask import Flask

from app.extensions import db
from app.observability import get_logger

logger = get_logger(__name__)

_CORS_PROD = (
    "https://insure.kmartel.com,https://insurance.kmartel.com,"
    "https://api.kmartel.com,https://localhost,capacitor://localhost"
)
_CORS_DEV = "http://localhost:5173,http://localhost:3000,http://localhost:3001,http://localhost:8080"
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def allowed_cors_origins() -> list[str]:
    default = (
        f"{_CORS_PROD},{_CORS_DEV}"
        if os.getenv("FLASK_ENV", "production") == "development"
        else _CORS_PROD
    )
    raw = (os.getenv("CORS_ORIGINS") or "").strip() or default
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def apply_security_headers(request: Request, response: Response) -> None:
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store, no-cache, must-revalidate, private")
        response.headers.setdefault("Pragma", "no-cache")


def apply_cors_headers(request: Request, response: Response, allowed: list[str]) -> None:
    origin = request.headers.get("origin", "")
    if not origin or origin not in allowed:
        return
    if "access-control-allow-origin" not in response.headers:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Expose-Headers"] = (
            "Content-Type, Authorization, X-CSRF-Token, X-Request-ID"
        )
        response.headers["Vary"] = "Origin"


def _log_fastapi_mutation(flask_app: Flask, request: Request, status_code: int) -> None:
    if request.method in _SAFE_METHODS or not request.url.path.startswith("/api/"):
        return
    try:
        from app.utils.audit import create_audit_log

        with flask_app.app_context():
            create_audit_log(
                db,
                operation=request.method.lower(),
                entity_type="api_request",
                entity_id=request.url.path[:128],
                note=f"status={status_code}",
            )
            db.session.commit()
    except Exception:
        with flask_app.app_context():
            db.session.rollback()
        logger.exception("Failed to write FastAPI API audit log entry")


class AuditedAPIRoute(APIRoute):
    """Route class applied exclusively to FastAPI-native endpoints.

    Because mounted Flask routes bypass FastAPI's ``APIRoute`` layer, security
    headers, CORS headers, and mutation audit logs are never duplicated on
    legacy Flask-proxied requests.
    """

    def get_route_handler(self) -> Callable[..., Any]:
        original = super().get_route_handler()

        async def custom_route_handler(request: Request) -> Response:
            request.state.handled_by = "fastapi"
            response = await original(request)
            apply_security_headers(request, response)
            apply_cors_headers(request, response, request.app.state.cors_origins)
            _log_fastapi_mutation(request.app.state.flask_app, request, response.status_code)
            return response

        return custom_route_handler


def create_router(*, prefix: str, tags: list[str | Enum]) -> APIRouter:
    """Create a FastAPI router pre-wired with ``AuditedAPIRoute``."""
    return APIRouter(prefix=prefix, tags=tags, route_class=AuditedAPIRoute)
