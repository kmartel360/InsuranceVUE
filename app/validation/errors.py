"""App-owned validation errors and Marshmallow-compatible dict wire formatting."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError as PydanticValidationError

_PYDANTIC_MSG_PREFIXES = (
    "Value error, ",
    "Assertion failed, ",
)


class DomainValidationError(Exception):
    """Structured domain or schema validation failure.

    ``messages`` and ``details`` follow the wire contract expected by ``frontend-primevue``:
    a mapping of field names (or ``"_schema"`` for cross-field/root errors) to
    lists of human-readable messages or nested field/index dicts.
    """

    def __init__(
        self,
        message: str | list[str] | dict[str, Any],
        field_name: str = "_schema",
        status_code: int = 422,
    ) -> None:
        self.status_code = status_code
        self.field_name = field_name
        if isinstance(message, dict):
            normalized: list[str] | dict[str, Any] = message
        elif isinstance(message, list):
            normalized = message if field_name == "_schema" else {field_name: message}
        else:
            normalized = [str(message)] if field_name == "_schema" else {field_name: [str(message)]}
        self.messages: list[str] | dict[str, Any] = normalized
        super().__init__(str(self.messages))

    @property
    def details(self) -> dict[str, Any]:
        """Return ``messages`` guaranteed to be a dict (never a bare list)."""
        raw = self.messages
        if isinstance(raw, dict):
            return raw
        if isinstance(raw, list):
            return {"_schema": raw}
        return {"_schema": [str(raw)]}


def _clean_message(msg: str) -> str:
    for prefix in _PYDANTIC_MSG_PREFIXES:
        if msg.startswith(prefix):
            return msg[len(prefix) :]
    return msg


def _insert_error(target: dict[Any, Any], loc: tuple[str | int, ...], message: str) -> None:
    if not loc:
        bucket = target.setdefault("_schema", [])
        if isinstance(bucket, list):
            bucket.append(message)
        return

    cursor: dict[Any, Any] = target
    for segment in loc[:-1]:
        existing = cursor.get(segment)
        if not isinstance(existing, dict):
            existing = {}
            cursor[segment] = existing
        cursor = existing

    leaf = loc[-1]
    existing_leaf = cursor.get(leaf)
    if existing_leaf is None:
        cursor[leaf] = [message]
    elif isinstance(existing_leaf, list):
        existing_leaf.append(message)
    elif isinstance(existing_leaf, dict):
        schema_bucket = existing_leaf.setdefault("_schema", [])
        if isinstance(schema_bucket, list):
            schema_bucket.append(message)


def pydantic_errors_to_dict(exc: PydanticValidationError) -> dict[str, Any]:
    """Convert Pydantic v2 ``ValidationError.errors()`` to the wire error dict contract.

    Examples:
        - Root error ``loc=()`` -> ``{"_schema": ["..."]}``
        - Field error ``loc=("fiscal_year",)`` -> ``{"fiscal_year": ["..."]}``
        - Nested list error ``loc=("rows", 0, "id")`` -> ``{"rows": {0: {"id": ["..."]}}}``
    """
    result: dict[Any, Any] = {}
    for err in exc.errors():
        raw_loc = err.get("loc", ())
        loc = tuple(part for part in raw_loc if part != "__root__")
        message = _clean_message(str(err.get("msg", "Invalid value.")))
        _insert_error(result, loc, message)
    return result or {"_schema": ["Validation failed."]}
