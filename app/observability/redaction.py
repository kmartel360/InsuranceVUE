"""Automatic secret, credential, and sensitive-field redaction for logs."""

from __future__ import annotations

import re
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

# Redact Bearer credentials and raw 3-segment JWTs embedded in free-text log strings.
_BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")


def _is_sensitive_key(key: Any) -> bool:
    if not isinstance(key, str):
        return False
    lowered = key.lower().replace("-", "_")
    if lowered in _SENSITIVE_EXACT_KEYS:
        return True
    return any(fragment in lowered for fragment in _SENSITIVE_KEY_SUBSTRINGS)


def _scrub_string(value: str) -> str:
    scrubbed = _BEARER_RE.sub(f"Bearer {REDACTED}", value)
    return _JWT_RE.sub(REDACTED, scrubbed)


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
