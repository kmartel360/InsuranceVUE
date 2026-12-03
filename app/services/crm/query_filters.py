"""Framework-agnostic ``filter[field_op]=value`` query-string parser for SQLAlchemy 2.0 statements."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import sqlalchemy as sa

from app.validation import DomainValidationError


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _convert_single_value(raw: str, column: Any, operator: str, *, field_name: str = "filter") -> Any:
    lowered = raw.strip().lower()
    if operator == "isnull":
        return lowered in ("true", "1", "yes")
    if lowered in ("null", "none"):
        return None

    col_type = getattr(getattr(column, "property", None), "columns", [None])[0]
    sql_type = getattr(col_type, "type", None)

    if isinstance(sql_type, sa.Boolean):
        if lowered in ("true", "1", "yes"):
            return True
        if lowered in ("false", "0", "no"):
            return False
        raise DomainValidationError({field_name: ["Expected a boolean filter value."]})
    if isinstance(sql_type, sa.Integer):
        try:
            return int(raw.strip())
        except ValueError as exc:
            raise DomainValidationError({field_name: ["Expected an integer filter value."]}) from exc
    if isinstance(sql_type, (sa.Numeric, sa.Float)):
        try:
            return Decimal(raw.strip())
        except InvalidOperation as exc:
            raise DomainValidationError({field_name: ["Expected a numeric filter value."]}) from exc
    if isinstance(sql_type, sa.DateTime):
        try:
            return datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
        except ValueError as exc:
            raise DomainValidationError({field_name: ["Expected an ISO datetime filter value."]}) from exc
    if isinstance(sql_type, sa.Date):
        try:
            return date.fromisoformat(raw.strip()[:10])
        except ValueError as exc:
            raise DomainValidationError({field_name: ["Expected an ISO date (YYYY-MM-DD) filter value."]}) from exc
    return raw


def _apply_operator(column: Any, operator: str, raw_value: str, *, field_name: str = "filter") -> Any | None:
    if operator in ("in", "notin"):
        parts = [
            _convert_single_value(part, column, "eq", field_name=field_name)
            for part in raw_value.split(",")
            if part.strip() != ""
        ]
        if not parts:
            return None
        return column.in_(parts) if operator == "in" else ~column.in_(parts)

    val = _convert_single_value(raw_value, column, operator, field_name=field_name)
    if operator == "eq":
        return column == val
    if operator == "ne":
        return column != val
    if operator == "gt":
        return column > val
    if operator == "gte":
        return column >= val
    if operator == "lt":
        return column < val
    if operator == "lte":
        return column <= val
    if operator == "contains":
        return column.like(f"%{_escape_like(str(val))}%", escape="\\")
    if operator == "icontains":
        return column.ilike(f"%{_escape_like(str(val))}%", escape="\\")
    if operator == "startswith":
        return column.like(f"{_escape_like(str(val))}%", escape="\\")
    if operator == "endswith":
        return column.like(f"%{_escape_like(str(val))}", escape="\\")
    if operator == "istartswith":
        return column.ilike(f"{_escape_like(str(val))}%", escape="\\")
    if operator == "iendswith":
        return column.ilike(f"%{_escape_like(str(val))}", escape="\\")
    if operator == "isnull":
        return column.is_(None) if val else column.is_not(None)
    return None


def apply_query_filters(
    stmt: Any,
    model: Any,
    params: Mapping[str, str],
    allowed_fields: Iterable[str],
) -> Any:
    """Apply ``filter[field_op]=value`` query parameters to a SQLAlchemy ``select`` statement."""
    allowed = set(allowed_fields)
    for key, value in params.items():
        if not (key.startswith("filter[") and key.endswith("]")):
            continue
        inner = key[7:-1]
        parts = inner.rsplit("_", 1)
        if len(parts) == 2 and parts[0] in allowed:
            field_name, operator = parts
        elif inner in allowed:
            field_name, operator = inner, "eq"
        else:
            continue

        column = getattr(model, field_name, None)
        if column is None:
            continue
        expr = _apply_operator(column, operator, value, field_name=field_name)
        if expr is not None:
            stmt = stmt.where(expr)
    return stmt
