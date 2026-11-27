"""Pydantic v2 API contracts for Personal Finance & Tax (Track D).

Covers Budgets, Debts, Tax Categories, Tax Profiles, Vehicle Expenses, and
Home Office Expenses.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from app.validation import LenientModel

BudgetTypeLiteral = Literal["income", "expense"]
DebtTypeLiteral = Literal["credit_card", "loc", "other"]


# ---------------------------------------------------------------------------
# Budgets
# ---------------------------------------------------------------------------


class BudgetMonthResponse(LenientModel):
    id: int
    budget_id: int
    month: int
    amount: float
    actual_amount: float | None
    notes: str | None
    created_at: str | None
    updated_at: str | None


class BudgetResponse(LenientModel):
    id: int
    user_id: int
    category: str
    budget_type: BudgetTypeLiteral
    budget_group: str | None
    tax_category_id: int | None
    tax_category_value: str | None
    tax_category_label: str | None
    year: int
    is_deductible: bool
    description: str | None
    created_at: str | None
    updated_at: str | None
    monthly: list[BudgetMonthResponse] | None = None


class BudgetPaginationMeta(LenientModel):
    page: int
    limit: int
    total: int
    pages: int
    has_next: bool
    has_prev: bool


class BudgetPaginatedResponse(LenientModel):
    data: list[BudgetResponse]
    pagination: BudgetPaginationMeta


class BudgetCreateRequest(LenientModel):
    category: str = Field(min_length=1, max_length=128)
    budget_type: BudgetTypeLiteral = "expense"
    budget_group: str | None = Field(default=None, max_length=64)
    tax_category_id: int | None = None
    year: int = Field(ge=2000, le=2100)
    is_deductible: bool = False
    description: str | None = Field(default=None, max_length=256)
    initial_amount: float = 0.0


class BudgetUpdateRequest(LenientModel):
    category: str | None = Field(default=None, min_length=1, max_length=128)
    budget_type: BudgetTypeLiteral | None = None
    budget_group: str | None = Field(default=None, max_length=64)
    tax_category_id: int | None = None
    year: int | None = Field(default=None, ge=2000, le=2100)
    is_deductible: bool | None = None
    description: str | None = Field(default=None, max_length=256)


class BudgetMonthUpdateRequest(LenientModel):
    amount: float = 0.0
    notes: str = ""


class BudgetMonthActualRequest(LenientModel):
    actual_amount: float | None = None


class BudgetCopyYearRequest(LenientModel):
    from_year: int | None = None
    to_year: int | None = None


class BudgetCopyYearResponse(LenientModel):
    message: str
    copied_count: int


class BudgetProjectionMonth(LenientModel):
    month: int
    amount: float
    notes: str | None = None


class BudgetProjectionItemResponse(LenientModel):
    id: int | None = None
    category: str
    tax_category_id: int | None = None
    tax_category_value: str | None = None
    tax_category_label: str | None = None
    year: int
    is_deductible: bool
    description: str | None = None
    monthly: list[BudgetProjectionMonth]
    projected_annual_total: float | None = None
    prior_year_annual_total: float | None = None


class BudgetProjectionResponse(LenientModel):
    year: int
    is_projection: bool
    prior_year: int | None = None
    budgets: list[dict[str, Any]]
    message: str | None = None


# ---------------------------------------------------------------------------
# Debts
# ---------------------------------------------------------------------------


class DebtResponse(LenientModel):
    id: int
    user_id: int
    name: str
    debt_type: DebtTypeLiteral
    balance: float
    interest_rate: float
    minimum_payment: float
    credit_limit: float | None
    notes: str | None
    is_active: bool
    created_at: str | None
    updated_at: str | None


class DebtCreateRequest(LenientModel):
    name: str = Field(min_length=1, max_length=128)
    debt_type: DebtTypeLiteral = "credit_card"
    balance: float
    interest_rate: float
    minimum_payment: float
    credit_limit: float | None = None
    notes: str | None = Field(default=None, max_length=512)
    is_active: bool = True


class DebtUpdateRequest(LenientModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    debt_type: DebtTypeLiteral | None = None
    balance: float | None = None
    interest_rate: float | None = None
    minimum_payment: float | None = None
    credit_limit: float | None = None
    notes: str | None = Field(default=None, max_length=512)
    is_active: bool | None = None


# ---------------------------------------------------------------------------
# Tax Categories & Tax Profiles
# ---------------------------------------------------------------------------


class TaxCategoryOptionResponse(LenientModel):
    title: str
    value: int


class TaxProfileResponse(LenientModel):
    id: int | None = None
    user_id: int
    year: int
    marital_status: str | None
    spouse_income: float
    number_of_children: int
    children_under_7: int
    vehicle_business_percent: float
    home_office_business_percent: float
    rrsp_contributions: float
    childcare_expenses: float
    medical_expenses: float
    tuition_fees: float
    other_income: float
    tax_installments_paid: float
    advertising: float
    insurance: float
    interest_bank_charges: float
    professional_fees: float
    office_expenses: float
    supplies: float
    meals_entertainment: float
    rent: float
    salaries_wages: float
    telephone_utilities: float
    travel: float
    other_expenses: float
    cca: float
    vehicle_fuel: float
    vehicle_license: float
    vehicle_maintenance: float
    created_at: str | None = None
    updated_at: str | None = None


class TaxProfileUpsertRequest(LenientModel):
    year: int | None = Field(default=None, ge=2000, le=2100)
    marital_status: str | None = None
    spouse_income: float | None = None
    number_of_children: int | None = None
    children_under_7: int | None = None
    vehicle_business_percent: float | None = None
    home_office_business_percent: float | None = None
    rrsp_contributions: float | None = None
    childcare_expenses: float | None = None
    medical_expenses: float | None = None
    tuition_fees: float | None = None
    other_income: float | None = None
    tax_installments_paid: float | None = None
    advertising: float | None = None
    insurance: float | None = None
    interest_bank_charges: float | None = None
    professional_fees: float | None = None
    office_expenses: float | None = None
    supplies: float | None = None
    meals_entertainment: float | None = None
    rent: float | None = None
    salaries_wages: float | None = None
    telephone_utilities: float | None = None
    travel: float | None = None
    other_expenses: float | None = None
    cca: float | None = None
    vehicle_fuel: float | None = None
    vehicle_license: float | None = None
    vehicle_maintenance: float | None = None


class FinanceMessageResponse(LenientModel):
    message: str
