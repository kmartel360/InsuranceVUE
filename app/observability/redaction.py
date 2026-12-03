"""Automatic secret, credential, and sensitive-field redaction for logs."""

from __future__ import annotations

import os
import re
import traceback
from collections.abc import Mapping, MutableMapping
from typing import Any

REDACTED = "[REDACTED]"

_SENSITIVE_KEY_SUBSTRINGS = (
    "password",
    "passwd",
    "secret",
    "token",
    "authorization",
    "cookie",
    "csrf",
    "api_key",
    "apikey",
    "bank_account",
    "account_number",
    "routing_number",
    "transit_number",
    "institution_number",
    "credit_card",
    "card_number",
    "cvv",
    "private_key",
    "encryption_key",
    "fernet",
)

_SENSITIVE_EXACT_KEYS = frozenset({"sin", "ssn", "pwd", "auth"})

# Redact Bearer credentials, raw 3-segment JWTs, API keys, SIN/SSN & grouped PANs in free text.
_BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_API_KEY_RE = re.compile(r"\b(?:AIza[0-9A-Za-z_-]{35}|gh[opsu]_[0-9A-Za-z_]{20,})\b")
_SIN_SSN_RE = re.compile(r"\b\d{3}[- ]\d{3}[- ]\d{3}\b")
_PAN_RE = re.compile(r"\b(?:\d{4}[- ]){3}\d{4}\b")


def _is_sensitive_key(key: Any) -> bool:
    if not isinstance(key, str):
        return False
    lowered = key.lower().replace("-", "_")
    if lowered in _SENSITIVE_EXACT_KEYS:
        return True
    return any(fragment in lowered for fragment in _SENSITIVE_KEY_SUBSTRINGS)


def _scrub_string(value: str) -> str:
    scrubbed = _BEARER_RE.sub(f"Bearer {REDACTED}", value)
    scrubbed = _JWT_RE.sub(REDACTED, scrubbed)
    scrubbed = _API_KEY_RE.sub(REDACTED, scrubbed)
    scrubbed = _SIN_SSN_RE.sub(REDACTED, scrubbed)
    return _PAN_RE.sub(REDACTED, scrubbed)


def error_location(exc: BaseException) -> str | None:
    """Return a PII-free ``filename:lineno:func`` diagnostic location for an exception."""
    tb = exc.__traceback__
    if tb is None:
        return None
    frames = traceback.extract_tb(tb)
    if not frames:
        return None
    # Prefer the innermost application frame under app/ when available
    app_frames = [f for f in frames if f"{os.sep}app{os.sep}" in f.filename]
    target = app_frames[-1] if app_frames else frames[-1]
    return f"{os.path.basename(target.filename)}:{target.lineno}:{target.name}"


def redact_sensitive_data(value: Any, *, _depth: int = 0) -> Any:
    """Return a copy of ``value`` with sensitive keys, Bearer headers, and JWTs scrubbed."""
    if _depth > 8:
        return value
    if isinstance(value, str):
        return _scrub_string(value)
    if isinstance(value, Mapping):
        return {
            k: (REDACTED if _is_sensitive_key(k) else redact_sensitive_data(v, _depth=_depth + 1))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact_sensitive_data(item, _depth=_depth + 1) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_sensitive_data(item, _depth=_depth + 1) for item in value)
    return value


def redact_processor(
    _logger: Any,
    _method_name: str,
    event_dict: MutableMapping[str, Any],
) -> MutableMapping[str, Any]:
    """Structlog processor scrubbing sensitive fields and tokens from every log record."""
    for key in list(event_dict.keys()):
        if key in ("timestamp", "level", "logger", "request_id", "method", "path", "user_id"):
            continue
        if _is_sensitive_key(key):
            event_dict[key] = REDACTED
        else:
            event_dict[key] = redact_sensitive_data(event_dict[key])
    return event_dict
