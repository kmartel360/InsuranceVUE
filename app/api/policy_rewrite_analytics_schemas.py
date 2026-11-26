"""Query and command contracts for rewrite reporting endpoints (Pydantic v2)."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field, field_validator

from app.validation import StrictModel

_MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"
_MonthStr = Annotated[str, Field(pattern=_MONTH_PATTERN)]


class RewriteEarningsQuerySchema(StrictModel):
    fiscal_year: Annotated[int, Field(ge=2000, le=2100)]


class RewriteEarningsMonthQuerySchema(StrictModel):
    month: _MonthStr


class RewriteBookOfBusinessQuerySchema(StrictModel):
    active_only: bool = True


class RewriteDashboardStatsQuerySchema(StrictModel):
    months: Annotated[list[_MonthStr], Field(min_length=1, max_length=36)]

    @field_validator("months", mode="before")
    @classmethod
    def split_months(cls, value: Any) -> Any:
        if isinstance(value, str):
            return [month.strip() for month in value.split(",") if month.strip()]
        if isinstance(value, list):
            expanded: list[Any] = []
            for item in value:
                if isinstance(item, str):
                    expanded.extend(month.strip() for month in item.split(",") if month.strip())
                else:
                    expanded.append(item)
            return expanded
        return value


class RewriteCommissionTrendQuerySchema(StrictModel):
    months: Annotated[int, Field(ge=1, le=24)] = 6


class RewriteReconcileSchema(StrictModel):
    reconciled: bool
