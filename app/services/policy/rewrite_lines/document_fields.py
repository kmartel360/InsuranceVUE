"""Build document-field definitions from a line's Pydantic v2 contract model."""

from __future__ import annotations

import types
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Union, get_args, get_origin

from pydantic import BaseModel


def _unwrap_annotation(annotation: Any) -> Any:
    """Strip ``Annotated`` and ``T | None`` wrappers to expose the underlying runtime type."""
    current = annotation
    while True:
        origin = get_origin(current)
        if origin is Annotated:
            current = get_args(current)[0]
            continue
        if origin in (Union, types.UnionType):
            non_none = [arg for arg in get_args(current) if arg is not type(None)]
            if len(non_none) == 1:
                current = non_none[0]
                continue
        return current


def _is_model_type(candidate: Any) -> bool:
    return isinstance(candidate, type) and issubclass(candidate, BaseModel)


def _label(key: str, field_info: Any) -> str:
    extra = getattr(field_info, "json_schema_extra", None)
    if isinstance(extra, dict) and extra.get("label"):
        return str(extra["label"])
    return key.replace("_", " ").replace("-", " ").title()


def _scalar_type(key: str, annotation: Any) -> str:
    unwrapped = _unwrap_annotation(annotation)
    if unwrapped is bool:
        return "boolean"
    if unwrapped is int:
        return "number"
    if unwrapped in (float, Decimal):
        return (
            "currency"
            if any(
                word in key.lower()
                for word in ("premium", "limit", "deductible", "amount", "price", "value")
            )
            else "number"
        )
    if unwrapped in (date, datetime):
        return "date"
    return "string"


def schema_fields(model_cls: type[BaseModel], prefix: str = "contract") -> list[dict[str, str]]:
    """Return stable paths, including fields in lists with no current rows."""
    definitions: list[dict[str, str]] = []

    def visit(current_model: type[BaseModel], path: str) -> None:
        for key, field_info in current_model.model_fields.items():
            field_path = f"{path}.{key}"
            annotation = _unwrap_annotation(field_info.annotation)
            origin = get_origin(annotation)

            if origin is list:
                definitions.append(
                    {
                        "path": field_path,
                        "label": _label(key, field_info),
                        "type": "array",
                    }
                )
                args = get_args(annotation)
                inner = _unwrap_annotation(args[0]) if args else Any
                if _is_model_type(inner):
                    visit(inner, f"{field_path}[]")
            elif _is_model_type(annotation):
                visit(annotation, field_path)
            elif origin is dict or annotation is dict:
                continue
            else:
                definitions.append(
                    {
                        "path": field_path,
                        "label": _label(key, field_info),
                        "type": _scalar_type(key, annotation),
                    }
                )

    visit(model_cls, prefix)
    return definitions
