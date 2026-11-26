"""Request contracts for the rewrite renewal pipeline (Pydantic v2)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator

from app.services.policy.rewrite_renewal_pipeline_service import RENEWAL_STATUSES
from app.validation import DomainValidationError, PositiveStrictInt, StrictModel


class RewriteRenewalPipelineQuerySchema(StrictModel):
    month: Annotated[str, Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")] | None = None
    window: Literal["30", "60", "90"] | None = None

    @model_validator(mode="after")
    def validate_range(self) -> RewriteRenewalPipelineQuerySchema:
        if bool(self.month) == bool(self.window):
            raise ValueError("Provide exactly one of month or window.")
        if self.month is not None:
            try:
                start = datetime.strptime(self.month, "%Y-%m").date()
            except ValueError as error:
                raise DomainValidationError({"month": ["Use a valid YYYY-MM month."]}) from error
            if start.year >= 9999:
                raise DomainValidationError({"month": ["Choose a year before 9999."]})
        return self


class RewriteRenewalPipelineStatusSchema(StrictModel):
    version: PositiveStrictInt
    renewal_status: str

    @field_validator("renewal_status")
    @classmethod
    def validate_renewal_status(cls, value: str) -> str:
        if value not in RENEWAL_STATUSES:
            allowed = ", ".join(RENEWAL_STATUSES)
            raise ValueError(f"Must be one of: {allowed}.")
        return value
