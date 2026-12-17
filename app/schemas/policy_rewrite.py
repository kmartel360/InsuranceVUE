"""Pydantic v2 API contracts for Policy Rewrite Quotes, Options, Intake & Auto/Home Catalogues."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator

from app.validation import LenientModel, MoneyDecimal, PositiveStrictInt, StrictModel

_STATEMENT_MONTH_RE = re.compile(r"^[0-9]{4}-(0[1-9]|1[0-2])$")
_SIX_DIGIT_RE = re.compile(r"^[0-9]{6}$")
_ISO_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

AutoOwnershipLiteral = Literal["owned", "leased", "financed"]
ProspectCoverageTypeLiteral = Literal["auto", "home"]


# ---------------------------------------------------------------------------
# Query Models (StrictModel rejects unknown query params, coerces HTTP query strings)
# ---------------------------------------------------------------------------


class RewriteAutoCoverageCatalogueQuery(StrictModel):
    effective_date: str
    ownership: AutoOwnershipLiteral = "owned"
    commercial: bool = False

    @field_validator("effective_date")
    @classmethod
    def _validate_effective_date(cls, value: str) -> str:
        if not _ISO_DATE_RE.fullmatch(value):
            raise ValueError("Use a calendar date in YYYY-MM-DD format.")
        try:
            parsed = date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("Use a calendar date in YYYY-MM-DD format.") from exc
        from app.services.policy.rewrite_auto.coverage_catalogue import MINIMUM_EFFECTIVE_DATE

        if parsed < MINIMUM_EFFECTIVE_DATE:
            raise ValueError("This catalogue supports June 1, 2016 onward.")
        return value


class RewriteHomeCoverageCatalogueQuery(StrictModel):
    policy_type: str | None = None


class RewriteAutoDriverHistoryQuery(StrictModel):
    exclude_id: int | None = Field(default=None, ge=1)


class RewriteQuoteListQuery(StrictModel):
    coverage_type: str | None = Field(default=None, min_length=1, max_length=50)


class RewriteProspectQuoteOptionsQuery(StrictModel):
    coverage_type: ProspectCoverageTypeLiteral
    start_date: date
    existing_customer_code: str | None = None

    @field_validator("existing_customer_code")
    @classmethod
    def _validate_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not _SIX_DIGIT_RE.fullmatch(value):
            raise ValueError("existing_customer_code must be a 6-digit customer code.")
        return value


# ---------------------------------------------------------------------------
# Quote Write / Lifecycle Command Models
# ---------------------------------------------------------------------------


class RewritePolicyInformationInput(StrictModel):
    mailing_same_as_account: bool = True
    mailing_address1: str | None = Field(default=None, max_length=256)
    mailing_address2: str | None = Field(default=None, max_length=256)
    mailing_city: str | None = Field(default=None, max_length=128)
    mailing_province: str | None = Field(default=None, max_length=64)
    mailing_postal_code: str | None = Field(default=None, max_length=32)
    risk_same_as_mailing: bool = True
    risk_address1: str | None = Field(default=None, max_length=256)
    risk_address2: str | None = Field(default=None, max_length=256)
    risk_city: str | None = Field(default=None, max_length=128)
    risk_province: str | None = Field(default=None, max_length=64)
    risk_postal_code: str | None = Field(default=None, max_length=32)


_MAX_PREMIUM = Decimal("9999999999.99")


class PolicyRewriteQuoteCreateRequest(StrictModel):
    insurance_company_id: PositiveStrictInt
    line_of_business_id: PositiveStrictInt
    commission_agreement_id: PositiveStrictInt
    start_date: date
    expiry_date: date
    named_insured_ids: list[PositiveStrictInt] = Field(min_length=1, max_length=50)
    contract_data: dict[str, Any]
    contract_type: Literal["commercial"] | None = None
    policy_information: RewritePolicyInformationInput | None = None
    policy_number: str | None = Field(default=None, max_length=64)
    premium: MoneyDecimal | None = Field(default=None, ge=Decimal("0"), le=_MAX_PREMIUM)
    statement_month: str | None = None
    notes: str | None = Field(default=None, max_length=4000)

    @field_validator("policy_number")
    @classmethod
    def _normalize_policy_number(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("statement_month")
    @classmethod
    def _validate_statement_month(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not _STATEMENT_MONTH_RE.fullmatch(value):
            raise ValueError("statement_month must be in YYYY-MM format.")
        return value

    @model_validator(mode="after")
    def _validate_dates_and_ids(self) -> PolicyRewriteQuoteCreateRequest:
        if self.expiry_date <= self.start_date:
            raise ValueError("Expiry must be after the effective date.")
        if len(self.named_insured_ids) != len(set(self.named_insured_ids)):
            raise ValueError("Named insureds must not contain duplicates.")
        return self


class PolicyRewriteQuoteUpdateRequest(PolicyRewriteQuoteCreateRequest):
    version: PositiveStrictInt


class PolicyRewriteProspectQuoteInput(StrictModel):
    """Line-neutral quote payload for prospect intake (named insureds resolved from members)."""

    insurance_company_id: PositiveStrictInt
    line_of_business_id: PositiveStrictInt
    commission_agreement_id: PositiveStrictInt
    start_date: date
    expiry_date: date
    contract_data: dict[str, Any]
    policy_information: RewritePolicyInformationInput | None = None
    policy_number: str | None = Field(default=None, max_length=64)
    premium: MoneyDecimal | None = Field(default=None, ge=Decimal("0"), le=_MAX_PREMIUM)
    statement_month: str | None = None
    notes: str | None = Field(default=None, max_length=4000)

    @field_validator("policy_number")
    @classmethod
    def _normalize_policy_number(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("statement_month")
    @classmethod
    def _validate_statement_month(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not _STATEMENT_MONTH_RE.fullmatch(value):
            raise ValueError("statement_month must be in YYYY-MM format.")
        return value

    @model_validator(mode="before")
    @classmethod
    def _reject_null_optional_nested(cls, data: Any) -> Any:
        if isinstance(data, dict) and "policy_information" in data and data["policy_information"] is None:
            raise ValueError("policy_information may not be null.")
        return data

    @model_validator(mode="after")
    def _validate_dates(self) -> PolicyRewriteProspectQuoteInput:
        if self.expiry_date <= self.start_date:
            raise ValueError("Expiry must be after the effective date.")
        return self

    def to_command_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "insurance_company_id": self.insurance_company_id,
            "line_of_business_id": self.line_of_business_id,
            "commission_agreement_id": self.commission_agreement_id,
            "start_date": self.start_date,
            "expiry_date": self.expiry_date,
            "contract_data": dict(self.contract_data),
            "policy_number": self.policy_number,
            "premium": self.premium,
            "statement_month": self.statement_month,
            "notes": self.notes,
        }
        if "contract_type" in self.model_fields_set and self.contract_type is not None:
            out["contract_type"] = self.contract_type
        if "policy_information" in self.model_fields_set and self.policy_information is not None:
            out["policy_information"] = self.policy_information.model_dump()
        return out


class PolicyRewriteAssetCorrectionRequest(StrictModel):
    version: PositiveStrictInt
    contract_data: dict[str, Any]
    policy_information: RewritePolicyInformationInput | None = None
    refresh_account_address: bool = False


class PolicyRewriteConvertContractTypeRequest(StrictModel):
    version: PositiveStrictInt
    target_contract_type: Literal["garage_auto"]


class PolicyRewriteFinancialInput(StrictModel):
    statement_month: str = Field(min_length=7, max_length=7)

    @field_validator("statement_month")
    @classmethod
    def _validate_month(cls, value: str) -> str:
        if not _STATEMENT_MONTH_RE.fullmatch(value):
            raise ValueError("statement_month must be in YYYY-MM format.")
        return value


class PolicyRewriteFinancialFinalizeRequest(PolicyRewriteFinancialInput):
    version: PositiveStrictInt


class PolicyRewriteQuoteIssueRequest(StrictModel):
    version: PositiveStrictInt
    # Omitted uses quote.statement_month; explicit null leaves financials pending.
    financials: PolicyRewriteFinancialInput | None = None


class PolicyRewriteQuoteVersionCommand(StrictModel):
    version: PositiveStrictInt


# ---------------------------------------------------------------------------
# Response Models
# ---------------------------------------------------------------------------


class RewriteTransactionResponse(LenientModel):
    id: int
    transaction_type: str
    effective_date: str
    premium: float | None
    statement_month: str | None
    status: str
    insurer_rate: Any
    reconciled: bool
    gross_commission: float | None
    brokerage_amount: float | None
    branch_amount: float | None
    agent_amount: float | None


class RewriteQuoteOptionAgreementResponse(LenientModel):
    id: int
    insurance_company_id: int
    insurance_company_name: str | None
    line_of_business_id: int
    line_of_business_name: str | None
    line_of_business_segment: str | None = None
    label: str | None
    commission_rate: float
    eligible: bool
    eligibility_error: str | None


class RewriteQuoteOptionLineResponse(LenientModel):
    id: int
    name: str


class RewriteQuoteOptionsData(LenientModel):
    start_date: str
    agreements: list[RewriteQuoteOptionAgreementResponse]
    lines_of_business: list[RewriteQuoteOptionLineResponse]
    broker_information: dict[str, Any] | None = None


class RewriteQuoteOptionsEnvelope(LenientModel):
    success: bool = True
    data: RewriteQuoteOptionsData


class RewriteReviewResultData(LenientModel):
    quote_id: int
    quote_version: int
    revision_id: int
    reviewed_at: str


class RewriteReviewResultEnvelope(LenientModel):
    success: bool = True
    data: RewriteReviewResultData


class RewriteFinalizeFinancialsData(LenientModel):
    quote_id: int
    version: int
    transaction: RewriteTransactionResponse | None


class RewriteFinalizeFinancialsEnvelope(LenientModel):
    success: bool = True
    data: RewriteFinalizeFinancialsData


class RewriteEnvelope(LenientModel):
    success: bool = True
    data: Any


class RewriteDriverHistoryEnvelope(LenientModel):
    success: bool = True
    data: dict[str, Any] | None
    candidates: list[dict[str, Any]] | None = None

