"""Pydantic v2 API contracts for Insurer Commission Agreements and Earnings Adjustments."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import Field, field_validator, model_validator

from app.validation import LenientModel, StrictModel

_PAYMENT_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _coerce_tx_types(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, list):
        parts = [str(item).strip().upper() for item in value if str(item).strip()]
        return ",".join(dict.fromkeys(parts)) or None
    if isinstance(value, str):
        parts = [part.strip().upper() for part in value.split(",") if part.strip()]
        return ",".join(dict.fromkeys(parts)) or None
    raise ValueError("transaction_types must be a comma-separated string or list of strings.")


def _validate_finite_decimal(value: Decimal) -> Decimal:
    if not value.is_finite():
        raise ValueError("Value must be a finite number.")
    return value


# ---------------------------------------------------------------------------
# Insurer Commission Agreements (/api/commissions/agreements/*)
# ---------------------------------------------------------------------------


class CompanyAgreementResponse(LenientModel):
    id: int
    insurance_company_id: int
    insurance_company_name: str | None
    line_of_business_id: int
    line_of_business_name: str | None
    label: str | None
    commission_rate: float
    commission_rate_percent: float
    effective_date: str
    end_date: str | None
    transaction_types: str | None
    is_active: bool
    priority: int
    notes: str | None
    created_at: str | None
    updated_at: str | None
    created_by: int | None


class CompanyAgreementCreateRequest(StrictModel):
    insurance_company_id: int = Field(ge=1)
    line_of_business_id: int = Field(ge=1)
    commission_rate: Decimal = Field(ge=Decimal("0"), le=Decimal("1"))
    effective_date: date
    end_date: date | None = None
    label: str | None = Field(default=None, max_length=100)
    transaction_types: str | None = Field(default=None, max_length=100)
    priority: int = Field(default=1, ge=0)
    notes: str | None = Field(default=None, max_length=2000)
    check_conflicts: bool = True
    auto_close_previous: bool = False

    @field_validator("commission_rate")
    @classmethod
    def _check_rate_finite(cls, value: Decimal) -> Decimal:
        return _validate_finite_decimal(value)

    @field_validator("transaction_types", mode="before")
    @classmethod
    def _normalize_tx(cls, value: Any) -> str | None:
        return _coerce_tx_types(value)

    @model_validator(mode="after")
    def _check_dates(self) -> CompanyAgreementCreateRequest:
        if self.end_date is not None and self.end_date < self.effective_date:
            raise ValueError("end_date must be on or after effective_date.")
        return self


class CompanyAgreementUpdateRequest(StrictModel):
    insurance_company_id: int | None = Field(default=None, ge=1)
    line_of_business_id: int | None = Field(default=None, ge=1)
    commission_rate: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("1"))
    effective_date: date | None = None
    end_date: date | None = None
    label: str | None = Field(default=None, max_length=100)
    transaction_types: str | None = Field(default=None, max_length=100)
    priority: int | None = Field(default=None, ge=0)
    notes: str | None = Field(default=None, max_length=2000)
    check_conflicts: bool = True

    @field_validator("commission_rate")
    @classmethod
    def _check_rate_finite(cls, value: Decimal | None) -> Decimal | None:
        return _validate_finite_decimal(value) if value is not None else None

    @field_validator("transaction_types", mode="before")
    @classmethod
    def _normalize_tx(cls, value: Any) -> str | None:
        return _coerce_tx_types(value)

    @model_validator(mode="after")
    def _check_dates(self) -> CompanyAgreementUpdateRequest:
        if (
            self.effective_date is not None
            and self.end_date is not None
            and self.end_date < self.effective_date
        ):
            raise ValueError("end_date must be on or after effective_date.")
        return self


class EndCompanyAgreementRequest(StrictModel):
    end_date: date
    notes: str | None = Field(default=None, max_length=1000)


class AgreementConflictCheckRequest(StrictModel):
    insurance_company_id: int = Field(ge=1)
    line_of_business_id: int = Field(ge=1)
    effective_date: date
    end_date: date | None = None
    transaction_types: str | None = Field(default=None, max_length=100)
    exclude_agreement_id: int | None = Field(default=None, ge=1)

    @field_validator("transaction_types", mode="before")
    @classmethod
    def _normalize_tx(cls, value: Any) -> str | None:
        return _coerce_tx_types(value)

    @model_validator(mode="after")
    def _check_dates(self) -> AgreementConflictCheckRequest:
        if self.end_date is not None and self.end_date < self.effective_date:
            raise ValueError("end_date must be on or after effective_date.")
        return self


class CompanyAgreementsListResponse(LenientModel):
    success: bool = True
    agreements: list[CompanyAgreementResponse]
    count: int
    total: int
    page: int
    per_page: int
    pages: int


class CompanyAgreementDetailResponse(LenientModel):
    success: bool = True
    agreement: CompanyAgreementResponse


class CompanyAgreementMutationResponse(LenientModel):
    success: bool = True
    agreement: CompanyAgreementResponse
    message: str


class CompanyAgreementDeleteResponse(LenientModel):
    success: bool = True
    message: str


class AgreementConflictCheckResponse(LenientModel):
    success: bool = True
    has_conflicts: bool
    conflicts: list[CompanyAgreementResponse]
    count: int


# ---------------------------------------------------------------------------
# Earnings Adjustments (/api/earnings-adjustments/*)
# ---------------------------------------------------------------------------


class EarningsAdjustmentResponse(LenientModel):
    id: int
    payment_month: str
    amount: float
    description: str | None
    user_id: int | None
    branch_id: int | None
    created_by: str | None
    created_at: str | None
    updated_at: str | None


class EarningsAdjustmentCreateRequest(StrictModel):
    payment_month: str = Field(min_length=7, max_length=7)
    amount: Decimal
    description: str | None = Field(default=None, max_length=500)
    user_id: int | None = Field(default=None, ge=1)
    branch_id: int | None = Field(default=None, ge=1)

    @field_validator("payment_month")
    @classmethod
    def _check_month(cls, value: str) -> str:
        cleaned = value.strip()
        if not _PAYMENT_MONTH_RE.match(cleaned):
            raise ValueError("payment_month must be a valid YYYY-MM string (e.g. '2026-03').")
        return cleaned

    @field_validator("amount")
    @classmethod
    def _check_amount(cls, value: Decimal) -> Decimal:
        return _validate_finite_decimal(value)


class EarningsAdjustmentUpdateRequest(StrictModel):
    payment_month: str | None = Field(default=None, min_length=7, max_length=7)
    amount: Decimal | None = None
    description: str | None = Field(default=None, max_length=500)
    user_id: int | None = Field(default=None, ge=1)
    branch_id: int | None = Field(default=None, ge=1)

    @field_validator("payment_month")
    @classmethod
    def _check_month(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not _PAYMENT_MONTH_RE.match(cleaned):
            raise ValueError("payment_month must be a valid YYYY-MM string (e.g. '2026-03').")
        return cleaned

    @field_validator("amount")
    @classmethod
    def _check_amount(cls, value: Decimal | None) -> Decimal | None:
        return _validate_finite_decimal(value) if value is not None else None


class EarningsAdjustmentsListResponse(LenientModel):
    success: bool = True
    data: list[EarningsAdjustmentResponse]


class EarningsAdjustmentEnvelope(LenientModel):
    success: bool = True
    data: EarningsAdjustmentResponse


class EarningsAdjustmentDeleteResponse(LenientModel):
    success: bool = True
    deleted_id: int
