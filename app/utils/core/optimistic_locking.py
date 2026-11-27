"""Optimistic locking utilities for concurrent update protection."""

from __future__ import annotations

from typing import Any

from pydantic import TypeAdapter
from pydantic import ValidationError as PydanticValidationError

from app.validation import DomainValidationError, PositiveStrictInt

_POSITIVE_VERSION: TypeAdapter[int] = TypeAdapter(PositiveStrictInt)


class VersionMismatchError(Exception):
    """Raised when entity version doesn't match expected version."""

    def __init__(self, current_version: Any, provided_version: Any) -> None:
        self.current_version = current_version
        self.provided_version = provided_version
        super().__init__(
            f"Version mismatch: current={current_version}, provided={provided_version}"
        )


def required_version(payload: Any, field: str = "version") -> int:
    """Parse a strict positive version from a command payload."""
    if not isinstance(payload, dict) or field not in payload:
        raise DomainValidationError({field: ["Missing data for required field."]})
    value = payload.get(field)
    if value is None:
        raise DomainValidationError({field: ["Field may not be null."]})
    try:
        return _POSITIVE_VERSION.validate_python(value)
    except PydanticValidationError as exc:
        messages = [str(err.get("msg", "Not a valid integer.")) for err in exc.errors()]
        raise DomainValidationError({field: messages}) from exc


def require_current_version(entity: Any, payload: Any, field: str = "version") -> int:
    expected = required_version(payload, field)
    check_version(entity, expected)
    return expected


def check_version(entity: Any, expected_version: Any) -> None:
    """Check if entity version matches expected version."""
    if not hasattr(entity, "version"):
        return
    if entity.version != expected_version:
        raise VersionMismatchError(entity.version, expected_version)


def increment_version(entity: Any) -> None:
    """Increment entity version field."""
    if hasattr(entity, "version"):
        if entity.version is None:
            entity.version = 1
        else:
            entity.version += 1


def add_version_to_dict(entity: Any, data_dict: dict[str, Any]) -> dict[str, Any]:
    """Add version field to serialized dictionary."""
    if hasattr(entity, "version"):
        data_dict["version"] = entity.version
    return data_dict
