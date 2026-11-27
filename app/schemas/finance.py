"""Pydantic v2 API contracts for Personal Finance & Tax (Track D).

Covers Budgets, Debts, Tax Categories, Tax Profiles, Vehicle Expenses, and
Home Office Expenses.
"""

from __future__ import annotations

from datetime import date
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


# ---------------------------------------------------------------------------
# Vehicle Expenses
# ---------------------------------------------------------------------------


class VehicleExpenseResponse(LenientModel):
    id: int
    user_id: int
    year: int
    vehicle_description: str | None
    purchase_date: str | None
    purchase_price: float
    sale_date: str | None
    sale_price: float
    odometer_start: int
    odometer_end: int
    business_km: int
    personal_km: int
    total_km: int
    business_percent: float
    cca_class: str | None
    cca_rate: float
    ucc_beginning: float
    cca_claimed: float
    ucc_ending: float
    fuel: float
    insurance: float
    license_registration: float
    maintenance_repairs: float
    lease_payments: float
    loan_interest: float
    total_expenses: float
    deductible_expenses: float
    deductible_cca: float
    total_deduction: float
    created_at: str | None
    updated_at: str | None


class VehicleExpenseListResponse(LenientModel):
    data: list[VehicleExpenseResponse]
    total: int
    page: int
    per_page: int


class VehicleExpenseCreateRequest(LenientModel):
    year: int = Field(ge=2000, le=2100)
    vehicle_description: str = Field(min_length=1, max_length=256)
    purchase_date: date | None = None
    purchase_price: float = 0.0
    sale_date: date | None = None
    sale_price: float = 0.0
    odometer_start: int = 0
    odometer_end: int = 0
    business_km: int = 0
    personal_km: int = 0
    cca_class: str = "10"
    cca_rate: float = 0.30
    ucc_beginning: float = 0.0
    cca_claimed: float = 0.0
    ucc_ending: float = 0.0
    fuel: float = 0.0
    insurance: float = 0.0
    license_registration: float = 0.0
    maintenance_repairs: float = 0.0
    lease_payments: float = 0.0
    loan_interest: float = 0.0


class VehicleExpenseUpdateRequest(LenientModel):
    year: int | None = Field(default=None, ge=2000, le=2100)
    vehicle_description: str | None = Field(default=None, min_length=1, max_length=256)
    purchase_date: date | None = None
    purchase_price: float | None = None
    sale_date: date | None = None
    sale_price: float | None = None
    odometer_start: int | None = None
    odometer_end: int | None = None
    business_km: int | None = None
    personal_km: int | None = None
    cca_class: str | None = None
    cca_rate: float | None = None
    ucc_beginning: float | None = None
    cca_claimed: float | None = None
    ucc_ending: float | None = None
    fuel: float | None = None
    insurance: float | None = None
    license_registration: float | None = None
    maintenance_repairs: float | None = None
    lease_payments: float | None = None
    loan_interest: float | None = None


class VehicleCCACalculateRequest(LenientModel):
    half_year_rule: bool = False


class VehicleCCACalculateResponse(LenientModel):
    cca_claimed: float
    deductible_cca: float
    ucc_ending: float
    business_percent: float
    vehicle: VehicleExpenseResponse


# ---------------------------------------------------------------------------
# Home Office Expenses
# ---------------------------------------------------------------------------


class HomeOfficeExpenseResponse(LenientModel):
    id: int
    user_id: int
    year: int
    home_type: str | None
    total_square_feet: float
    office_square_feet: float
    business_percent: float
    rent: float
    mortgage_interest: float
    property_tax: float
    home_insurance: float
    electricity: float
    heat: float
    water: float
    maintenance: float
    other_expenses: float
    total_expenses: float
    deductible_amount: float
    created_at: str | None
    updated_at: str | None


class HomeOfficeExpenseCreateRequest(LenientModel):
    year: int = Field(ge=2000, le=2100)
    home_type: str = "rent"
    total_square_feet: float = 0.0
    office_square_feet: float = 0.0
    rent: float = 0.0
    mortgage_interest: float = 0.0
    property_tax: float = 0.0
    home_insurance: float = 0.0
    electricity: float = 0.0
    heat: float = 0.0
    water: float = 0.0
    maintenance: float = 0.0
    other_expenses: float = 0.0


class HomeOfficeExpenseUpdateRequest(LenientModel):
    year: int | None = Field(default=None, ge=2000, le=2100)
    home_type: str | None = None
    total_square_feet: float | None = None
    office_square_feet: float | None = None
    rent: float | None = None
    mortgage_interest: float | None = None
    property_tax: float | None = None
    home_insurance: float | None = None
    electricity: float | None = None
    heat: float | None = None
    water: float | None = None
    maintenance: float | None = None
    other_expenses: float | None = None
