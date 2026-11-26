"""Shared FastAPI dependencies: SQLAlchemy session bridge, JWT/CSRF auth, and error mapping."""

from __future__ import annotations

import secrets
from collections.abc import AsyncIterator, Callable
from typing import Any

import jwt
import sqlalchemy as sa
from fastapi import Depends, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from sqlalchemy.orm import Session

import models
from app.config import get_config
from app.extensions import db
from app.observability import bind_actor, get_logger
from app.services.auth.permissions import user_has_permission
from app.services.auth.rbac import user_is_admin
from app.validation.errors import _clean_message, _insert_error

logger = get_logger(__name__)

_REQUEST_LOC_PREFIXES = {"body", "query", "path", "header", "cookie"}
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def request_validation_errors_to_dict(exc: RequestValidationError) -> dict[str, Any]:
    """Convert FastAPI ``RequestValidationError`` to Marshmallow's wire dict contract.

    Strips FastAPI's leading parameter-location segment (``query``/``body``/``path``)
    so ``frontend-primevue`` sees the exact same ``{field: [msgs], "_schema": [msgs]}``
    shape as existing Flask endpoints.
    """
    result: dict[Any, Any] = {}
    for err in exc.errors():
        raw_loc = tuple(err.get("loc", ()))
        if raw_loc and raw_loc[0] in _REQUEST_LOC_PREFIXES:
            raw_loc = raw_loc[1:]
        loc = tuple(part for part in raw_loc if part != "__root__")
        message = _clean_message(str(err.get("msg", "Invalid value.")))
        _insert_error(result, loc, message)
    return result or {"_schema": ["Validation failed."]}


async def get_db(request: Request) -> AsyncIterator[Session]:
    """Yield the shared SQLAlchemy session inside the mounted Flask app context.

    Defined as an ``async`` generator so ``flask_app.app_context()`` is entered
    and popped on the same asyncio task ``contextvars.Context`` while all
    downstream sync dependencies and sync route handlers inherit that context
    in Starlette's threadpool.
    """
    flask_app = request.app.state.flask_app
    with flask_app.app_context():
        try:
            yield db.session()
        except Exception:
            db.session.rollback()
            raise
        finally:
            db.session.remove()


def _extract_access_token(request: Request) -> tuple[str, bool]:
    """Return ``(token, from_cookie)`` from the request."""
    cookie_token = request.cookies.get("access_token", "")
    if cookie_token:
        return cookie_token, True
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header.split(" ", 1)[1], False
    return "", False


def _enforce_csrf_if_cookie_auth(request: Request, *, from_cookie: bool, user_id: int | None = None) -> None:
    if not from_cookie or request.method in _SAFE_METHODS:
        return
    if request.url.path in ("/api/auth/logout", "/api/auth/login"):
        return
    csrf_cookie = request.cookies.get("csrf_token", "")
    csrf_header = request.headers.get("X-CSRF-Token", "")
    if not csrf_cookie or not csrf_header or not secrets.compare_digest(csrf_cookie, csrf_header):
        logger.warning("auth.csrf.failed", user_id=user_id)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": "CSRF validation failed"},
        )


def resolve_user_from_request(request: Request, session: Session) -> models.User | None:
    """Verify the HS256 access JWT and return the active ``User``, or ``None``."""
    token, from_cookie = _extract_access_token(request)
    if not token:
        return None

    secret = str(get_config("SECRET_KEY", "change-me") or "change-me")
    try:
        payload = jwt.decode(token, secret, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        logger.debug("auth.token.expired")
        return None
    except jwt.InvalidTokenError:
        logger.warning("auth.token.invalid")
        return None

    if payload.get("type") != "access":
        logger.warning("auth.token.wrong_type")
        return None

    jti = payload.get("jti")
    if jti:
        revoked = session.execute(
            sa.select(models.TokenBlacklist.id).where(models.TokenBlacklist.jti == jti).limit(1)
        ).scalar_one_or_none()
        if revoked is not None:
            logger.warning("auth.token.revoked", user_id=payload.get("user_id"))
            return None

    user_id = payload.get("user_id")
    if not isinstance(user_id, int):
        return None

    user = session.get(models.User, user_id)
    if user is None or not user.active:
        logger.warning("auth.user.inactive_or_missing", user_id=user_id)
        return None

    _enforce_csrf_if_cookie_auth(request, from_cookie=from_cookie, user_id=user.id)
    bind_actor(user.id, user.email)
    request.state.user_id = user.id
    request.state.user_email = user.email
    return user


async def get_optional_current_user(
    request: Request,
    session: Session = Depends(get_db),
) -> models.User | None:
    return resolve_user_from_request(request, session)


async def get_current_user(
    request: Request,
    session: Session = Depends(get_db),
) -> models.User:
    """Require an authenticated active user (with CSRF check on cookie mutations).

    Defined as ``async def`` so ``bind_actor()`` writes to the request's asyncio
    task ``contextvars.Context``—ensuring downstream sync route handlers (run in
    Starlette's threadpool), ``AuditLog.operator``, and the outer ``http.request``
    access log all inherit ``user_id`` and ``user_email``.
    """
    user = resolve_user_from_request(request, session)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "success": False,
                "error": "Unauthorized",
                "message": "Authentication required.",
            },
        )
    return user


def is_admin_user(user: models.User | None) -> bool:
    return user_is_admin(user)


def require_admin(user: models.User = Depends(get_current_user)) -> models.User:
    if not is_admin_user(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "success": False,
                "error": "Forbidden",
                "message": "Admin access required.",
            },
        )
    return user


def require_permission(permission_key: str) -> Callable[..., models.User]:
    """Dependency factory enforcing a canonical IAM permission key (admins always pass)."""

    def _check(user: models.User = Depends(get_current_user)) -> models.User:
        if not user_has_permission(user, permission_key):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "success": False,
                    "error": "Forbidden",
                    "message": f"Permission '{permission_key}' required.",
                },
            )
        return user

    return _check
