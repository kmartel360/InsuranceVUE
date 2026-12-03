"""Shared Pydantic v2 base models, constrained domain types, and helpers."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Annotated, Any, TypeVar

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
)
from pydantic import (
    ValidationError as PydanticValidationError,
)

from .errors import DomainValidationError, pydantic_errors_to_dict

ModelT = TypeVar("ModelT", bound=BaseModel)

_TWO_PLACES = Decimal("0.01")


def _coerce_finite_decimal(value: Any) -> Decimal:
    if isinstance(value, bool):
        raise ValueError("Must be a finite decimal value.")
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, (int, float, str)):
        try:
            dec = Decimal(str(value))
        except (InvalidOperation, ValueError) as exc:
            raise ValueError("Must be a finite decimal value.") from exc
    else:
        raise ValueError("Must be a finite decimal value.")
    if not dec.is_finite():
        raise ValueError("Must be a finite decimal value.")
    return dec


def _quantize_money(value: Decimal) -> Decimal:
    try:
        quantized = value.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValueError("Must be a valid monetary amount.") from exc
    if quantized == 0:
        return Decimal("0.00")
    return quantized


PositiveStrictInt = Annotated[int, Field(strict=True, ge=1, le=2_147_483_647)]
NonNegativeStrictInt = Annotated[int, Field(strict=True, ge=0, le=2_147_483_647)]

FiniteDecimal = Annotated[
    Decimal,
    BeforeValidator(_coerce_finite_decimal),
]

MoneyDecimal = Annotated[
    Decimal,
    BeforeValidator(_coerce_finite_decimal),
    AfterValidator(_quantize_money),
    PlainSerializer(float, return_type=float, when_used="json"),
]


class StrictModel(BaseModel):
    """Default base for strict command/request contracts (equivalent to ``unknown = RAISE``)."""

    model_config = ConfigDict(
        extra="forbid",
        from_attributes=True,
    )


class LenientModel(BaseModel):
    """Base for contracts that ignore unknown fields (equivalent to ``unknown = EXCLUDE``)."""

    model_config = ConfigDict(
        extra="ignore",
        from_attributes=True,
    )


def validate_payload(
    model_cls: type[ModelT],
    data: Any,
    *,
    strict: bool | None = None,
) -> ModelT:
    """Validate a mapping against ``model_cls``, raising ``DomainValidationError`` on failure."""
    if not isinstance(data, Mapping):
        raise DomainValidationError({"_schema": ["Invalid input type."]})
    try:
        return model_cls.model_validate(dict(data), strict=strict)
    except PydanticValidationError as exc:
        raise DomainValidationError(pydantic_errors_to_dict(exc)) from exc


def dump_json(model: BaseModel, **kwargs: Any) -> dict[str, Any]:
    """Serialize a Pydantic model to JSON-ready Python primitives (ISO dates, etc.)."""
    return model.model_dump(mode="json", **kwargs)
