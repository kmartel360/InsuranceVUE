"""ASGI entrypoint mounting the legacy Flask app behind FastAPI (Phase 2 Strangler).

Production runs via:
    gunicorn -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:5000 app.asgi:app

Tests call ``create_asgi_app(flask_app)`` directly so importing this module
never triggers production ``create_app()`` initialization as a side effect.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

from a2wsgi import WSGIMiddleware
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from flask import Flask
from sqlalchemy.orm.exc import StaleDataError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.extensions import db
from app.fastapi_deps import (
    is_admin_user,
    request_validation_errors_to_dict,
    resolve_user_from_request,
)
from app.observability import (
    bind_request_context,
    clear_request_context,
    get_logger,
    sanitize_request_id,
)
from app.routers import all_routers
from app.routers.base import allowed_cors_origins, apply_cors_headers, apply_security_headers
from app.services.redis_client import log_redis_startup_status
from app.utils.core.optimistic_locking import VersionMismatchError
from app.validation import DomainValidationError

logger = get_logger(__name__)
_DOCS_PATHS = ("/docs", "/openapi.json")


def _preflight_response(request: Request, allowed: list[str]) -> Response:
    origin = request.headers.get("origin", "")
    allow_origin = origin if origin in allowed else (origin or None)
    headers = {
        "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
        "Access-Control-Allow-Headers": request.headers.get(
            "access-control-request-headers",
            "Content-Type, Authorization, X-Operator, X-CSRF-Token",
        ),
    }
    if allow_origin:
        headers["Access-Control-Allow-Origin"] = allow_origin
        headers["Access-Control-Allow-Credentials"] = "true"
        headers["Vary"] = "Origin, Access-Control-Request-Headers"
    response = Response(content="", status_code=200, headers=headers)
    apply_security_headers(request, response)
    return response


def build_openapi_schema() -> dict[str, Any]:
    """Build the FastAPI OpenAPI 3.1 schema without initializing Flask or PostgreSQL.

    Used by ``scripts/export_openapi.py`` and CI drift checks so TypeScript
    contracts can be generated in any environment without a live database.
    """
    spec_app = FastAPI(
        title="Insurance Client Management API",
        version="2.0",
        docs_url=None,
        redoc_url=None,
        openapi_url="/openapi.json",
    )
    for router in all_routers():
        spec_app.include_router(router)
    return spec_app.openapi()


def create_asgi_app(flask_app: Flask | None = None) -> FastAPI:
    """Create the FastAPI ASGI application mounting ``flask_app`` at ``/``."""
    if flask_app is None:
        env_path = Path(__file__).resolve().parents[1] / ".env"
        if env_path.exists():
            load_dotenv(env_path)
        from app import create_app

        flask_app = create_app()

    fastapi_app = FastAPI(
        title="Insurance Client Management API",
        version="2.0",
        docs_url="/docs",
        redoc_url=None,
        openapi_url="/openapi.json",
    )
    fastapi_app.state.flask_app = flask_app
    fastapi_app.state.cors_origins = allowed_cors_origins()

    if not flask_app.config.get("TESTING"):
        log_redis_startup_status()

    @fastapi_app.middleware("http")
    async def gateway_guards(request: Request, call_next: Callable[..., Any]) -> Response:
        req_id = sanitize_request_id(request.headers.get("x-request-id"))
        request.state.request_id = req_id
        bind_request_context(req_id, method=request.method, path=request.url.path)
        started = time.perf_counter()

        try:
            if request.method == "OPTIONS" and request.url.path.startswith("/api/"):
                response = _preflight_response(request, fastapi_app.state.cors_origins)
            elif request.url.path in _DOCS_PATHS:
                with flask_app.app_context():
                    try:
                        user = resolve_user_from_request(request, db.session())
                        allowed = is_admin_user(user)
                    finally:
                        db.session.remove()
                if not allowed:
                    response = JSONResponse(
                        {"error": "Admin authentication required to view API docs"},
                        status_code=401,
                    )
                else:
                    response = await call_next(request)
            else:
                response = await call_next(request)
        except Exception:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.exception(
                "http.request.unhandled_error",
                duration_ms=duration_ms,
                handler=getattr(request.state, "handled_by", "flask"),
            )
            clear_request_context()
            raise

        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        handler = getattr(request.state, "handled_by", "flask")
        response.headers["X-Request-ID"] = req_id

        if request.method != "OPTIONS":
            log_fields: dict[str, Any] = {
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "handler": handler,
            }
            if response.status_code >= 500:
                logger.error("http.request", **log_fields)
            elif response.status_code >= 400:
                logger.warning("http.request", **log_fields)
            else:
                logger.info("http.request", **log_fields)

        clear_request_context()
        return response

    @fastapi_app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        request: Request, exc: RequestValidationError,
    ) -> JSONResponse:
        response = JSONResponse(
            {
                "success": False,
                "error": "Validation failed",
                "message": "Invalid request parameters.",
                "details": request_validation_errors_to_dict(exc),
            },
            status_code=422,
        )
        apply_security_headers(request, response)
        apply_cors_headers(request, response, fastapi_app.state.cors_origins)
        return response

    @fastapi_app.exception_handler(DomainValidationError)
    async def handle_domain_validation_error(
        request: Request, exc: DomainValidationError,
    ) -> JSONResponse:
        response = JSONResponse(
            {
                "success": False,
                "error": "Validation failed",
                "message": "Validation failed.",
                "details": exc.details,
            },
            status_code=exc.status_code,
        )
        apply_security_headers(request, response)
        apply_cors_headers(request, response, fastapi_app.state.cors_origins)
        return response

    @fastapi_app.exception_handler(VersionMismatchError)
    async def handle_version_mismatch_error(
        request: Request, exc: VersionMismatchError,
    ) -> JSONResponse:
        response = JSONResponse(
            {
                "success": False,
                "error": "Version conflict",
                "message": "The record changed. Reload and review before retrying.",
                "current_version": exc.current_version,
                "provided_version": exc.provided_version,
            },
            status_code=409,
        )
        apply_security_headers(request, response)
        apply_cors_headers(request, response, fastapi_app.state.cors_origins)
        return response

    @fastapi_app.exception_handler(StaleDataError)
    async def handle_stale_data_error(
        request: Request, _exc: StaleDataError,
    ) -> JSONResponse:
        with flask_app.app_context():
            db.session.rollback()
        response = JSONResponse(
            {
                "success": False,
                "error": "Version conflict",
                "message": "A record changed while this request was saving. Reload and review before retrying.",
            },
            status_code=409,
        )
        apply_security_headers(request, response)
        apply_cors_headers(request, response, fastapi_app.state.cors_origins)
        return response

    @fastapi_app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException,
    ) -> JSONResponse:
        if isinstance(exc.detail, dict):
            body: dict[str, Any] = exc.detail
        else:
            body = {"success": False, "error": str(exc.detail), "message": str(exc.detail)}
        response = JSONResponse(body, status_code=exc.status_code, headers=exc.headers)
        apply_security_headers(request, response)
        apply_cors_headers(request, response, fastapi_app.state.cors_origins)
        return response

    @fastapi_app.exception_handler(Exception)
    async def handle_unhandled_exception(
        request: Request, _exc: Exception,
    ) -> JSONResponse:
        with flask_app.app_context():
            db.session.rollback()
        response = JSONResponse(
            {
                "success": False,
                "error": "Internal Server Error",
                "message": "An unexpected server error occurred.",
            },
            status_code=500,
        )
        req_id = getattr(request.state, "request_id", None)
        if req_id:
            response.headers["X-Request-ID"] = req_id
        apply_security_headers(request, response)
        apply_cors_headers(request, response, fastapi_app.state.cors_origins)
        return response

    for router in all_routers():
        fastapi_app.include_router(router)

    # Mount the legacy Flask application as the fallback for all unmigrated routes.
    fastapi_app.mount("/", cast(Any, WSGIMiddleware(cast(Any, flask_app))))
    return fastapi_app


_cached_app: FastAPI | None = None


def __getattr__(name: str) -> Any:
    global _cached_app
    if name == "app":
        if _cached_app is None:
            _cached_app = create_asgi_app()
        return _cached_app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
