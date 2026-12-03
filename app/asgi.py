"""Pure FastAPI ASGI entrypoint (zero Flask / WSGI dependencies).

Production runs via:
    gunicorn -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:5000 app.asgi:app

Tests call ``create_asgi_app(runtime)`` directly so importing this module
never triggers production ``create_app()`` initialization as a side effect.
"""

from __future__ import annotations

import os
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import sqlalchemy as sa
from dotenv import load_dotenv
from fastapi import FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlalchemy.orm.exc import StaleDataError
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app import AppRuntime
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
from app.services.redis_client import (
    check_redis_connection,
    log_redis_startup_status,
    reset_redis_client,
)
from app.utils.core.optimistic_locking import VersionMismatchError
from app.validation import DomainValidationError

logger = get_logger(__name__)
_DOCS_PATHS = ("/docs", "/docs/oauth2-redirect", "/openapi.json")
_DEFAULT_MAX_BODY_BYTES = 105 * 1024 * 1024

_SECURITY_TXT = """\
Contact: mailto:security@kmartel.com
Expires: 2027-10-16T00:00:00.000Z
Preferred-Languages: en
"""


class _BodyTooLargeError(Exception):
    """Internal signal raised when a streamed request body exceeds max bytes."""


class _MaxBodySizeMiddleware:
    """Pure ASGI middleware enforcing a global maximum request body size."""

    def __init__(self, app: ASGIApp, *, max_bytes: int, cors_origins: list[str]) -> None:
        self.app = app
        self.max_bytes = max_bytes
        self.cors_origins = cors_origins

    def _build_413(self, scope: Scope) -> JSONResponse:
        request = Request(scope)
        limit_mb = max(1, round(self.max_bytes / (1024 * 1024)))
        response = JSONResponse(
            {
                "success": False,
                "error": "Payload Too Large",
                "message": f"Request body exceeds maximum allowed size ({limit_mb} MB).",
            },
            status_code=413,
        )
        req_id = sanitize_request_id(request.headers.get("x-request-id"))
        response.headers["X-Request-ID"] = req_id
        apply_security_headers(request, response)
        apply_cors_headers(request, response, self.cors_origins)
        from app.services.auth.rate_limit import _client_ip

        logger.warning(
            "http.request",
            request_id=req_id,
            method=request.method,
            path=request.url.path,
            status_code=413,
            client_ip=_client_ip(request),
            handler="max_body_size",
        )
        return response

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or self.max_bytes <= 0:
            await self.app(scope, receive, send)
            return

        for header_name, header_val in scope.get("headers", ()):
            if header_name.lower() == b"content-length":
                try:
                    if int(header_val.decode("ascii")) > self.max_bytes:
                        response = self._build_413(scope)
                        await response(scope, receive, send)
                        return
                except ValueError:
                    pass
                break

        bytes_seen = 0
        response_started = False

        async def _limited_receive() -> Message:
            nonlocal bytes_seen
            message = await receive()
            if message["type"] == "http.request":
                bytes_seen += len(message.get("body", b""))
                if bytes_seen > self.max_bytes:
                    raise _BodyTooLargeError
            return message

        async def _tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, _limited_receive, _tracking_send)
        except _BodyTooLargeError:
            if not response_started:
                response = self._build_413(scope)
                await response(scope, receive, send)


def _preflight_response(request: Request, allowed: list[str]) -> Response:
    origin = request.headers.get("origin", "")
    allow_origin = origin if origin in allowed else None
    headers: dict[str, str] = {
        "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, Authorization, X-CSRF-Token, X-Operator, X-Request-ID",
        "Vary": "Origin, Access-Control-Request-Headers",
    }
    if allow_origin:
        headers["Access-Control-Allow-Origin"] = allow_origin
        headers["Access-Control-Allow-Credentials"] = "true"
    response = Response(content="", status_code=200 if allow_origin else 403, headers=headers)
    apply_security_headers(request, response)
    return response


def build_openapi_schema() -> dict[str, Any]:
    """Build the FastAPI OpenAPI 3.1 schema without initializing PostgreSQL."""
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


def create_asgi_app(runtime: AppRuntime | None = None) -> FastAPI:
    """Create the native FastAPI ASGI application."""
    if runtime is None:
        env_path = Path(__file__).resolve().parents[1] / ".env"
        if env_path.exists():
            load_dotenv(env_path)
        from app import create_app

        runtime = create_app()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        if not runtime.config.get("TESTING"):
            logger.info("app.shutdown.cleanup")
            reset_redis_client()
            db.dispose()

    fastapi_app = FastAPI(
        title="Insurance Client Management API",
        version="2.0",
        docs_url="/docs",
        redoc_url=None,
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )
    fastapi_app.state.runtime = runtime
    fastapi_app.state.cors_origins = allowed_cors_origins()

    if not runtime.config.get("TESTING"):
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
                def _check_docs_access() -> tuple[bool, bool]:
                    with db.session_scope() as session:
                        user = resolve_user_from_request(request, session)
                        return user is not None, is_admin_user(user)

                authenticated, allowed = await run_in_threadpool(_check_docs_access)
                if not authenticated:
                    response = JSONResponse(
                        {"error": "Admin authentication required to view API docs"},
                        status_code=401,
                    )
                elif not allowed:
                    response = JSONResponse(
                        {"error": "Admin privileges required to view API docs"},
                        status_code=403,
                    )
                else:
                    response = await call_next(request)
            else:
                response = await call_next(request)
        except _BodyTooLargeError:
            # Handled cleanly by outer _MaxBodySizeMiddleware (logs structured 413 warning).
            clear_request_context()
            raise
        except Exception:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            request.state._unhandled_logged = True
            logger.exception(
                "http.request.unhandled_error",
                duration_ms=duration_ms,
                handler=getattr(request.state, "handled_by", "fastapi"),
            )
            clear_request_context()
            raise

        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        handler = getattr(request.state, "handled_by", "fastapi")
        response.headers["X-Request-ID"] = req_id
        apply_security_headers(request, response)
        if request.method != "OPTIONS":
            apply_cors_headers(request, response, fastapi_app.state.cors_origins)

        if request.method != "OPTIONS":
            from app.services.auth.rate_limit import _client_ip

            user_agent = (request.headers.get("user-agent") or "")[:200]
            log_fields: dict[str, Any] = {
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "handler": handler,
                "client_ip": _client_ip(request),
            }
            if user_agent:
                log_fields["user_agent"] = user_agent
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
        request: Request,
        exc: RequestValidationError,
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
        request: Request,
        exc: DomainValidationError,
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
        request: Request,
        exc: VersionMismatchError,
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
        request: Request,
        _exc: StaleDataError,
    ) -> JSONResponse:
        # Note: get_db()'s session_scope() already rolled back and removed the
        # request-scoped SQLAlchemy session before control reached this handler;
        # avoid calling sync db.session.rollback() on the asyncio event loop.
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
        request: Request,
        exc: StarletteHTTPException,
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
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        if not getattr(request.state, "_unhandled_logged", False):
            logger.exception(
                "http.request.unhandled_outer_error",
                method=request.method,
                path=request.url.path,
                exc_info=exc,
            )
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

    @fastapi_app.get("/", include_in_schema=False)
    def root_index() -> PlainTextResponse:
        return PlainTextResponse("Insurance Client Management API")

    @fastapi_app.get("/.well-known/security.txt", include_in_schema=False)
    def security_txt() -> PlainTextResponse:
        return PlainTextResponse(_SECURITY_TXT)

    @fastapi_app.get("/healthz", include_in_schema=False)
    def healthz() -> dict[str, str]:
        """Liveness probe for Docker / load balancers (no external I/O)."""
        return {"status": "ok"}

    @fastapi_app.get("/readyz", include_in_schema=False)
    def readyz(request: Request, strict: bool = Query(default=False)) -> JSONResponse:
        """Readiness probe verifying PostgreSQL and (when configured) Redis."""
        db_ok = False
        db_error: str | None = None
        admin_caller = False
        with db.session_scope() as session:
            try:
                session.execute(sa.text("SELECT 1"))
                db_ok = True
                admin_caller = is_admin_user(resolve_user_from_request(request, session))
            except Exception as exc:
                db_error = exc.__class__.__name__

        redis_status = check_redis_connection()
        redis_degraded = bool(redis_status["configured"] and not redis_status["connected"])

        if not db_ok or (strict and redis_degraded):
            overall = "unavailable"
            status_code = 503
        elif redis_degraded:
            overall = "degraded"
            status_code = 200
        else:
            overall = "ok"
            status_code = 200

        db_check: dict[str, Any] = {"connected": db_ok}
        redis_check: dict[str, Any] = {
            "configured": bool(redis_status["configured"]),
            "connected": bool(redis_status["connected"]),
        }
        if admin_caller:
            db_check["error"] = db_error
            redis_check = redis_status

        return JSONResponse(
            {
                "status": overall,
                "checks": {
                    "database": db_check,
                    "redis": redis_check,
                },
            },
            status_code=status_code,
        )

    for router in all_routers():
        fastapi_app.include_router(router)

    # Response compression for JSON/text payloads >= 1 KB (large analytics/lists/OpenAPI)
    fastapi_app.add_middleware(GZipMiddleware, minimum_size=1024)

    # Global request body-size limit
    raw_max_body = os.getenv("MAX_REQUEST_BODY_BYTES", "").strip()
    if raw_max_body.isdigit():
        max_body_bytes = int(raw_max_body)
    else:
        max_body_bytes = int(runtime.config.get("MAX_CONTENT_LENGTH") or _DEFAULT_MAX_BODY_BYTES)
    fastapi_app.add_middleware(
        _MaxBodySizeMiddleware,
        max_bytes=max_body_bytes,
        cors_origins=fastapi_app.state.cors_origins,
    )

    return fastapi_app


_cached_app: FastAPI | None = None


def __getattr__(name: str) -> Any:
    global _cached_app
    if name == "app":
        if _cached_app is None:
            _cached_app = create_asgi_app()
        return _cached_app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
