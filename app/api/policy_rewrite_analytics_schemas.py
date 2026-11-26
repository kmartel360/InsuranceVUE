"""Query, command, and response contracts for rewrite reporting endpoints (Pydantic v2)."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import ConfigDict, Field, field_validator

from app.validation import LenientModel, StrictModel

_MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"
_MonthStr = Annotated[str, Field(pattern=_MONTH_PATTERN)]


# ---------------------------------------------------------------------------
# Request contracts
# ---------------------------------------------------------------------------


class RewriteEarningsQuerySchema(StrictModel):
    fiscal_year: Annotated[int, Field(ge=2000, le=2100)]


class RewriteEarningsMonthQuerySchema(StrictModel):
    month: _MonthStr


class RewriteBookOfBusinessQuerySchema(StrictModel):
    active_only: bool = True


class RewriteBookOfBusinessPdfQuerySchema(StrictModel):
    active_only: bool = True
    segment: Literal["all", "personal", "commercial"] = "all"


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


# ---------------------------------------------------------------------------
# Response contracts (source of truth for OpenAPI -> TypeScript generation)
# ---------------------------------------------------------------------------


class RewriteEarningsSummary(LenientModel):
    new_business: float
    renewal: float
    transaction_commission: float
    adjustment: float
    total: float
    policy_count: int


class RewriteEarningsMonthly(LenientModel):
    month: str
    new_business: float
    renewal: float
    total: float
    policy_count: int
    adjustment: float


class RewriteEarningsBreakdown(LenientModel):
    name: str
    new_business: float
    renewal: float
    total: float
    count: int


class RewriteEarningsResponse(LenientModel):
    fiscal_year: int
    available_fiscal_years: list[int] = Field(default_factory=list)
    period: str
    summary: RewriteEarningsSummary
    monthly: list[RewriteEarningsMonthly]
    by_line_of_business: list[RewriteEarningsBreakdown]
    by_company: list[RewriteEarningsBreakdown]


class RewriteEarningsTransaction(LenientModel):
    id: int
    ledger: Literal["policy", "lifecycle"]
    policy_number: str | None
    client_customer_code: str
    client_name: str | None
    client_sort_name: str | None = None
    company_name: str | None
    lob_name: str | None
    transaction_type: str
    is_renewal: bool
    effective_date: str
    statement_month: str
    premium: float
    commission_rate: float | None
    commission: float
    reconciled: bool
    reconciled_at: str | None
    reconciled_by: str | None


class RewriteEarningsAdjustmentLine(LenientModel):
    id: int
    amount: float
    description: str | None


class RewriteEarningsMonthDetail(LenientModel):
    month: str
    statement_month: str
    transactions: list[RewriteEarningsTransaction]
    adjustments: list[RewriteEarningsAdjustmentLine]
    transaction_commission: float
    adjustment: float
    total_commission: float


class RewriteReconciliationResult(LenientModel):
    id: int
    ledger: Literal["policy", "lifecycle"]
    reconciled: bool
    reconciled_at: str | None
    reconciled_by: str | None


class RewriteDashboardMonthStats(LenientModel):
    period: str
    newbusinesspremium: float
    newbusinesscommission: float
    renewalpremium: float
    renewalcommission: float
    totalpremium: float
    totalcommission: float
    adjustment: float
    adjustedcommission: float


class RewritePolicyCounts(LenientModel):
    total: int
    active: int


class RewriteCommissionTrendPoint(LenientModel):
    month: str
    label: str
    commission: float


class RewriteBookDateRange(LenientModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore", from_attributes=True)

    from_date: str = Field(alias="from")
    to: str


class RewriteBookAgent(LenientModel):
    id: int
    name: str | None


class RewriteBookSegment(LenientModel):
    count: int
    premium: float
    commission: float
    unique_accounts: int = 0


class RewriteBookSummary(LenientModel):
    total_policies: int
    total_premium: float
    total_commission: float
    company_count: int
    unique_accounts: int = 0
    personal: RewriteBookSegment
    commercial: RewriteBookSegment


class RewriteBookRenewalWindow(LenientModel):
    policy_count: int = 0
    premium: float = 0.0


class RewriteBookRenewalExposure(LenientModel):
    days_0_30: RewriteBookRenewalWindow = Field(default_factory=RewriteBookRenewalWindow)
    days_31_60: RewriteBookRenewalWindow = Field(default_factory=RewriteBookRenewalWindow)
    days_61_90: RewriteBookRenewalWindow = Field(default_factory=RewriteBookRenewalWindow)


class RewriteBookLob(LenientModel):
    name: str
    business_segment: str | None = None
    policy_count: int
    total_premium: float
    total_commission: float


class RewriteBookCompany(LenientModel):
    id: int | None
    name: str
    policy_count: int
    total_premium: float
    total_commission: float
    lines_of_business: list[RewriteBookLob]


class RewriteBookOfBusinessResponse(LenientModel):
    date_range: RewriteBookDateRange
    agent: RewriteBookAgent | None
    summary: RewriteBookSummary
    renewal_exposure: RewriteBookRenewalExposure | None = None
    companies: list[RewriteBookCompany]


# Envelopes matching {"success": true, "data": ...}
class RewriteEarningsEnvelope(LenientModel):
    success: Literal[True] = True
    data: RewriteEarningsResponse


class RewriteEarningsMonthDetailEnvelope(LenientModel):
    success: Literal[True] = True
    data: RewriteEarningsMonthDetail


class RewriteBookOfBusinessEnvelope(LenientModel):
    success: Literal[True] = True
    data: RewriteBookOfBusinessResponse


class RewriteReconciliationEnvelope(LenientModel):
    success: Literal[True] = True
    data: RewriteReconciliationResult


class RewriteDashboardStatsEnvelope(LenientModel):
    success: Literal[True] = True
    data: dict[str, RewriteDashboardMonthStats]


class RewritePolicyCountsEnvelope(LenientModel):
    success: Literal[True] = True
    data: RewritePolicyCounts


class RewriteCommissionTrendEnvelope(LenientModel):
    success: Literal[True] = True
    data: list[RewriteCommissionTrendPoint]


class RewriteDashboardSummaryEnvelope(LenientModel):
    success: Literal[True] = True
    data: dict[str, Any]
