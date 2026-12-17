"""Pydantic v2 API contracts for Policy Rewrite Lifecycle.

Covers sequential policy changes (endorsements), cancellations/restorations/adjustments,
administrative corrections (transactions & policy numbers), and renewals / renewal pipeline.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field, StrictBool, field_validator, model_validator

from app.schemas.policy_rewrite import (
    PolicyRewriteFinancialInput,
    RewritePolicyInformationInput,
    RewriteTransactionResponse,
)
from app.validation import LenientModel, MoneyDecimal, PositiveStrictInt, StrictModel

_STATEMENT_MONTH_RE = re.compile(r"^[0-9]{4}-(0[1-9]|1[0-2])$")
_LOCAL_MINUTE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}$")
_MAX_SIGNED_MONEY = Decimal("9999999999.99")
_MIN_SIGNED_MONEY = Decimal("-9999999999.99")


def _parse_local_minute(value: Any) -> datetime:
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            raise ValueError("Use a local timestamp in YYYY-MM-DDTHH:MM format.")
        parsed = value
    elif isinstance(value, str) and _LOCAL_MINUTE_RE.fullmatch(value):
        try:
            parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M")
        except ValueError as exc:
            raise ValueError("Use a valid calendar timestamp in YYYY-MM-DDTHH:MM format.") from exc
    else:
        raise ValueError("Use a timestamp in YYYY-MM-DDTHH:MM format.")
    if not (1900 <= parsed.year <= 2100):
        raise ValueError("Timestamp year must be between 1900 and 2100.")
    return parsed


def _parse_optional_local_minute(value: Any) -> datetime | None:
    if value is None:
        return None
    return _parse_local_minute(value)


def _strip_string(value: Any) -> Any:
    return value.strip() if isinstance(value, str) else value


def _strip_optional_string(value: Any) -> Any:
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return value


def _validate_statement_month(value: str) -> str:
    if not _STATEMENT_MONTH_RE.fullmatch(value):
        raise ValueError("statement_month must be in YYYY-MM format.")
    year = int(value[:4])
    if not (1950 <= year <= 2100):
        raise ValueError("statement_month year must be between 1950 and 2100.")
    return value


LocalMinuteDatetime = Annotated[datetime, BeforeValidator(_parse_local_minute)]
OptionalLocalMinuteDatetime = Annotated[
    datetime | None, BeforeValidator(_parse_optional_local_minute)
]
SignedMoneyDecimal = Annotated[
    MoneyDecimal, Field(ge=_MIN_SIGNED_MONEY, le=_MAX_SIGNED_MONEY)
]
NonNegativeMoneyDecimal = Annotated[
    MoneyDecimal, Field(ge=Decimal("0"), le=_MAX_SIGNED_MONEY)
]


# ---------------------------------------------------------------------------
# Sequential Policy Changes (Endorsements)
# ---------------------------------------------------------------------------


class PolicyRewriteChangeCommandRequest(StrictModel):
    version: PositiveStrictInt


class PolicyRewriteChangeStartRequest(PolicyRewriteChangeCommandRequest):
    effective_at: LocalMinuteDatetime


class PolicyRewriteChangeUpdateRequest(PolicyRewriteChangeStartRequest):
    named_insured_ids: list[PositiveStrictInt] = Field(min_length=1, max_length=50)
    contract_data: dict[str, Any]
    policy_information: RewritePolicyInformationInput
    refresh_account_address: bool = False
    premium: SignedMoneyDecimal | None
    notes: str | None = Field(default=None, max_length=4000)

    @model_validator(mode="after")
    def _validate_unique_insureds(self) -> PolicyRewriteChangeUpdateRequest:
        if len(self.named_insured_ids) != len(set(self.named_insured_ids)):
            raise ValueError("Named insureds must not contain duplicates.")
        return self


class PolicyRewriteChangeReverseRequest(PolicyRewriteChangeCommandRequest):
    financials: PolicyRewriteFinancialInput | None


class PolicyRewriteChangeIssueRequest(PolicyRewriteChangeReverseRequest):
    bound_at: OptionalLocalMinuteDatetime = None
    generate_change_letter: StrictBool = True


class PolicyRewriteChangeFinalizeRequest(StrictModel):
    version: PositiveStrictInt
    statement_month: str = Field(min_length=7, max_length=7)
    premium: SignedMoneyDecimal

    @field_validator("statement_month")
    @classmethod
    def _validate_month(cls, value: str) -> str:
        return _validate_statement_month(value)


# ---------------------------------------------------------------------------
# Cancellations, Restorations & Lifecycle Adjustments
# ---------------------------------------------------------------------------


class PolicyRewriteCancellationPreviewRequest(PolicyRewriteChangeStartRequest):
    pass


class PolicyRewriteCancellationCreateRequest(PolicyRewriteCancellationPreviewRequest):
    affected_change_ids: list[PositiveStrictInt] = Field(max_length=500)
    premium: SignedMoneyDecimal | None
    financials: PolicyRewriteFinancialInput | None
    bound_at: OptionalLocalMinuteDatetime = None
    reason: Annotated[
        str | None, BeforeValidator(_strip_optional_string), Field(default=None, max_length=4000)
    ] = None


class PolicyRewriteRenewalCancellationRequest(PolicyRewriteChangeReverseRequest):
    affected_change_ids: list[PositiveStrictInt] = Field(max_length=500)
    bound_at: OptionalLocalMinuteDatetime = None
    reason: Annotated[
        str | None, BeforeValidator(_strip_optional_string), Field(default=None, max_length=4000)
    ] = None


class PolicyRewriteRestorationRequest(PolicyRewriteChangeReverseRequest):
    action: Literal["rescind", "reinstate"]


class PolicyRewriteAdjustmentRequest(PolicyRewriteChangeReverseRequest):
    premium: SignedMoneyDecimal
    reason: str = Field(min_length=1, max_length=4000)

    @field_validator("reason")
    @classmethod
    def _validate_non_blank_reason(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("A non-empty reason is required.")
        return value


# ---------------------------------------------------------------------------
# Administrative Corrections
# ---------------------------------------------------------------------------


class PolicyRewriteDraftRenewalSelection(StrictModel):
    id: PositiveStrictInt
    version: PositiveStrictInt


class PolicyRewriteTransactionEditRequest(StrictModel):
    version: PositiveStrictInt
    reason: Annotated[str, BeforeValidator(_strip_string), Field(min_length=1, max_length=2000)]
    premium: SignedMoneyDecimal | None
    statement_month: str | None
    commission_agreement_id: PositiveStrictInt | None = None
    clear_reconciliation: StrictBool

    @field_validator("statement_month")
    @classmethod
    def _validate_month(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_statement_month(value)


class PolicyRewritePolicyNumberEditRequest(StrictModel):
    version: PositiveStrictInt
    reason: Annotated[str, BeforeValidator(_strip_string), Field(min_length=1, max_length=2000)]
    policy_number: Annotated[str, BeforeValidator(_strip_string), Field(min_length=1, max_length=64)]
    draft_renewals: list[PolicyRewriteDraftRenewalSelection] = Field(max_length=100)

    @model_validator(mode="after")
    def _validate_unique_drafts(self) -> PolicyRewritePolicyNumberEditRequest:
        ids = [row.id for row in self.draft_renewals]
        if len(ids) != len(set(ids)):
            raise ValueError("Select each draft only once.")
        return self


# ---------------------------------------------------------------------------
# Renewals & Renewal Pipeline
# ---------------------------------------------------------------------------


class PolicyRewriteRenewalOptionsQuery(StrictModel):
    insurer_issued_at: OptionalLocalMinuteDatetime = None


class PolicyRewriteRenewalCreateRequest(PolicyRewriteChangeCommandRequest):
    insurer_issued_at: OptionalLocalMinuteDatetime = None
    commission_agreement_id: PositiveStrictInt | None = None
    expiry_date: date
    premium: NonNegativeMoneyDecimal


class PolicyRewriteRenewalIssueRequest(PolicyRewriteRenewalCreateRequest):
    financials: PolicyRewriteFinancialInput | None


# ---------------------------------------------------------------------------
# Typed Response Models
# ---------------------------------------------------------------------------


class RewriteFinalizeChangeData(LenientModel):
    version: int
    transaction: RewriteTransactionResponse | None


class RewriteFinalizeChangeEnvelope(LenientModel):
    success: bool = True
    data: RewriteFinalizeChangeData


class RewriteRenewalPipelineStatusData(LenientModel):
    id: int
    version: int
    renewal_status: str


class RewriteRenewalPipelineStatusEnvelope(LenientModel):
    success: bool = True
    data: RewriteRenewalPipelineStatusData
