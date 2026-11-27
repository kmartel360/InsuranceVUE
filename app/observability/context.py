"""Per-request correlation and verified actor state backed by ``contextvars``.

Shared seamlessly across FastAPI async middleware, Starlette threadpool workers,
mounted Flask routes, and ``app.utils.core.audit.get_operator()``.
"""

from __future__ import annotations

import re
import uuid
from contextvars import ContextVar

_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

request_id_var: ContextVar[str | None] = ContextVar("obs_request_id", default=None)
request_method_var: ContextVar[str | None] = ContextVar("obs_request_method", default=None)
request_path_var: ContextVar[str | None] = ContextVar("obs_request_path", default=None)
user_id_var: ContextVar[int | None] = ContextVar("obs_user_id", default=None)
user_email_var: ContextVar[str | None] = ContextVar("obs_user_email", default=None)
brokerage_id_var: ContextVar[int | None] = ContextVar("obs_brokerage_id", default=None)
branch_id_var: ContextVar[int | None] = ContextVar("obs_branch_id", default=None)


def new_request_id() -> str:
    """Return a compact 16-hex-character correlation ID."""
    return uuid.uuid4().hex[:16]


def sanitize_request_id(value: str | None) -> str:
    """Accept an inbound ``X-Request-ID`` if safe, else mint a fresh ID."""
    if value:
        cleaned = value.strip()
        if _VALID_REQUEST_ID.fullmatch(cleaned):
            return cleaned
    return new_request_id()


def bind_request_context(
    request_id: str,
    *,
    method: str | None = None,
    path: str | None = None,
) -> None:
    request_id_var.set(request_id)
    if method is not None:
        request_method_var.set(method)
    if path is not None:
        request_path_var.set(path)


def bind_actor(
    user_id: int | None,
    email: str | None,
    *,
    brokerage_id: int | None = None,
    branch_id: int | None = None,
) -> None:
    """Record the verified authenticated user and tenant scope for logs and ``AuditLog.operator``."""
    user_id_var.set(user_id)
    user_email_var.set(email)
    if brokerage_id is not None:
        brokerage_id_var.set(brokerage_id)
    if branch_id is not None:
        branch_id_var.set(branch_id)


def clear_request_context() -> None:
    request_id_var.set(None)
    request_method_var.set(None)
    request_path_var.set(None)
    user_id_var.set(None)
    user_email_var.set(None)
    brokerage_id_var.set(None)
    branch_id_var.set(None)


def get_request_id() -> str | None:
    return request_id_var.get()


def get_actor_id() -> int | None:
    return user_id_var.get()


def get_actor_email() -> str | None:
    return user_email_var.get()
