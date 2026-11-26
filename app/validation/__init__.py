"""Framework-agnostic validation primitives and Pydantic v2 base contracts."""

from .errors import DomainValidationError, pydantic_errors_to_dict
from .pydantic_base import (
    FiniteDecimal,
    LenientModel,
    MoneyDecimal,
    NonNegativeStrictInt,
    PositiveStrictInt,
    StrictModel,
    dump_json,
    validate_payload,
)

__all__ = [
    "DomainValidationError",
    "FiniteDecimal",
    "LenientModel",
    "MoneyDecimal",
    "NonNegativeStrictInt",
    "PositiveStrictInt",
    "StrictModel",
    "dump_json",
    "pydantic_errors_to_dict",
    "validate_payload",
]
