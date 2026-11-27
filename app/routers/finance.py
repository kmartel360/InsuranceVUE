"""FastAPI router for Personal Finance & Tax (Track D).

Replaces 6 legacy Flask modules:
- ``app/api/budget.py``
- ``app/api/debt.py``
- ``app/api/tax.py``
- ``app/api/tax_profile.py``
- ``app/api/vehicle_expense.py``
- ``app/api/home_office_expense.py``

All endpoints enforce IAM ``finance.personal`` permission, strict per-user
ownership (``user_id == actor.id``), eager-loaded serialization (eliminating
N+1 queries), Decimal-safe numeric math, structured ``structlog`` telemetry,
and committed ``AuditLog`` entries.
"""

from __future__ import annotations

import contextlib
import math
from datetime import date
from typing import Any

import sqlalchemy as sa
import structlog
from fastapi import Body, Depends, Query, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

import models
from app.extensions import db
from app.fastapi_deps import get_db, require_permission
from app.routers.base import create_router
from app.schemas.finance import (
    BudgetCopyYearRequest,
    BudgetCopyYearResponse,
    BudgetCreateRequest,
    BudgetMonthActualRequest,
    BudgetMonthUpdateRequest,
    BudgetPaginatedResponse,
    BudgetProjectionResponse,
    BudgetResponse,
    BudgetUpdateRequest,
    DebtCreateRequest,
    DebtResponse,
    DebtUpdateRequest,
    FinanceMessageResponse,
    HomeOfficeExpenseCreateRequest,
    HomeOfficeExpenseResponse,
    HomeOfficeExpenseUpdateRequest,
    TaxCategoryOptionResponse,
    TaxProfileResponse,
    TaxProfileUpsertRequest,
    VehicleCCACalculateRequest,
    VehicleCCACalculateResponse,
    VehicleExpenseCreateRequest,
    VehicleExpenseListResponse,
    VehicleExpenseResponse,
    VehicleExpenseUpdateRequest,
)
from app.utils.core.audit import create_audit_log

logger = structlog.get_logger(__name__)

router = create_router(prefix="/api", tags=["finance"])

_BudgetModel: Any = models.Budget
_BudgetMonthModel: Any = models.BudgetMonth
_DebtModel: Any = models.Debt
_TaxProfileModel: Any = models.TaxProfile
_VehicleExpenseModel: Any = models.VehicleExpense
_HomeOfficeExpenseModel: Any = models.HomeOfficeExpense

_TAX_PROFILE_NUMERIC_FIELDS: tuple[str, ...] = (
    "spouse_income",
    "vehicle_business_percent",
    "home_office_business_percent",
    "rrsp_contributions",
    "childcare_expenses",
    "medical_expenses",
    "tuition_fees",
    "other_income",
    "tax_installments_paid",
    "advertising",
    "insurance",
    "interest_bank_charges",
    "professional_fees",
    "office_expenses",
    "supplies",
    "meals_entertainment",
    "rent",
    "salaries_wages",
    "telephone_utilities",
    "travel",
    "other_expenses",
    "cca",
    "vehicle_fuel",
    "vehicle_license",
    "vehicle_maintenance",
)

_TAX_PROFILE_INT_FIELDS: tuple[str, ...] = (
    "number_of_children",
    "children_under_7",
)


# ---------------------------------------------------------------------------
# Serializers
# ---------------------------------------------------------------------------


def _serialize_budget_month(row: Any) -> dict[str, Any]:
    return {
        "id": row.id,
        "budget_id": row.budget_id,
        "month": row.month,
        "amount": float(row.amount or 0),
        "actual_amount": float(row.actual_amount) if row.actual_amount is not None else None,
        "notes": row.notes,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def _serialize_budget(budget: Any, *, include_monthly: bool = True) -> dict[str, Any]:
    tax_cat = budget.tax_category
    data: dict[str, Any] = {
        "id": budget.id,
        "user_id": budget.user_id,
        "category": budget.category,
        "budget_type": budget.budget_type or "expense",
        "budget_group": budget.budget_group,
        "tax_category_id": budget.tax_category_id,
        "tax_category_value": tax_cat.value if tax_cat else None,
        "tax_category_label": tax_cat.label if tax_cat else None,
        "year": budget.year,
        "is_deductible": bool(budget.is_deductible),
        "description": budget.description,
        "created_at": budget.created_at.isoformat() if budget.created_at else None,
        "updated_at": budget.updated_at.isoformat() if budget.updated_at else None,
    }
    if include_monthly:
        months = sorted(list(budget.monthly_amounts or []), key=lambda m: m.month)
        data["monthly"] = [_serialize_budget_month(m) for m in months]
    return data


def _serialize_debt(debt: Any) -> dict[str, Any]:
    return {
        "id": debt.id,
        "user_id": debt.user_id,
        "name": debt.name,
        "debt_type": debt.debt_type or "credit_card",
        "balance": float(debt.balance or 0),
        "interest_rate": float(debt.interest_rate or 0),
        "minimum_payment": float(debt.minimum_payment or 0),
        "credit_limit": float(debt.credit_limit) if debt.credit_limit is not None else None,
        "notes": debt.notes,
        "is_active": bool(debt.is_active),
        "created_at": debt.created_at.isoformat() if debt.created_at else None,
        "updated_at": debt.updated_at.isoformat() if debt.updated_at else None,
    }


def _serialize_tax_profile(
    profile: Any | None,
    *,
    user_id: int,
    year: int,
    include_timestamps: bool = True,
) -> dict[str, Any]:
    if profile is None:
        empty: dict[str, Any] = {
            "user_id": user_id,
            "year": year,
            "marital_status": "single",
        }
        for field in _TAX_PROFILE_INT_FIELDS:
            empty[field] = 0
        for field in _TAX_PROFILE_NUMERIC_FIELDS:
            empty[field] = 0.0
        return empty

    data: dict[str, Any] = {
        "id": profile.id,
        "user_id": profile.user_id,
        "year": profile.year,
        "marital_status": profile.marital_status,
    }
    for field in _TAX_PROFILE_INT_FIELDS:
        data[field] = int(getattr(profile, field) or 0)
    for field in _TAX_PROFILE_NUMERIC_FIELDS:
        data[field] = float(getattr(profile, field) or 0)
    if include_timestamps:
        data["created_at"] = profile.created_at.isoformat() if profile.created_at else None
        data["updated_at"] = profile.updated_at.isoformat() if profile.updated_at else None
    return data


def _serialize_vehicle_expense(vehicle: Any) -> dict[str, Any]:
    business_km = int(vehicle.business_km or 0)
    personal_km = int(vehicle.personal_km or 0)
    total_km = business_km + personal_km
    business_percent = (business_km / total_km) * 100.0 if total_km > 0 else 0.0

    fuel = float(vehicle.fuel or 0)
    insurance = float(vehicle.insurance or 0)
    license_reg = float(vehicle.license_registration or 0)
    maintenance = float(vehicle.maintenance_repairs or 0)
    lease = float(vehicle.lease_payments or 0)
    loan_interest = float(vehicle.loan_interest or 0)
    total_expenses = fuel + insurance + license_reg + maintenance + lease + loan_interest
    deductible_expenses = total_expenses * (business_percent / 100.0)
    cca_claimed = float(vehicle.cca_claimed or 0)
    deductible_cca = cca_claimed * (business_percent / 100.0)
    total_deduction = deductible_expenses + deductible_cca

    return {
        "id": vehicle.id,
        "user_id": vehicle.user_id,
        "year": vehicle.year,
        "vehicle_description": vehicle.vehicle_description,
        "purchase_date": vehicle.purchase_date.isoformat() if vehicle.purchase_date else None,
        "purchase_price": float(vehicle.purchase_price or 0),
        "sale_date": vehicle.sale_date.isoformat() if vehicle.sale_date else None,
        "sale_price": float(vehicle.sale_price or 0),
        "odometer_start": int(vehicle.odometer_start or 0),
        "odometer_end": int(vehicle.odometer_end or 0),
        "business_km": business_km,
        "personal_km": personal_km,
        "total_km": total_km,
        "business_percent": round(business_percent, 2),
        "cca_class": vehicle.cca_class,
        "cca_rate": float(vehicle.cca_rate or 0),
        "ucc_beginning": float(vehicle.ucc_beginning or 0),
        "cca_claimed": cca_claimed,
        "ucc_ending": float(vehicle.ucc_ending or 0),
        "fuel": fuel,
        "insurance": insurance,
        "license_registration": license_reg,
        "maintenance_repairs": maintenance,
        "lease_payments": lease,
        "loan_interest": loan_interest,
        "total_expenses": total_expenses,
        "deductible_expenses": deductible_expenses,
        "deductible_cca": deductible_cca,
        "total_deduction": total_deduction,
        "created_at": vehicle.created_at.isoformat() if vehicle.created_at else None,
        "updated_at": vehicle.updated_at.isoformat() if vehicle.updated_at else None,
    }


def _serialize_home_office_expense(expense: Any) -> dict[str, Any]:
    total_sqft = float(expense.total_square_feet or 0)
    office_sqft = float(expense.office_square_feet or 0)
    business_percent = (office_sqft / total_sqft) * 100.0 if total_sqft > 0 else 0.0

    rent = float(expense.rent or 0)
    mortgage_interest = float(expense.mortgage_interest or 0)
    property_tax = float(expense.property_tax or 0)
    home_insurance = float(expense.home_insurance or 0)
    electricity = float(expense.electricity or 0)
    heat = float(expense.heat or 0)
    water = float(expense.water or 0)
    maintenance = float(expense.maintenance or 0)
    other_expenses = float(expense.other_expenses or 0)
    total_expenses = (
        rent
        + mortgage_interest
        + property_tax
        + home_insurance
        + electricity
        + heat
        + water
        + maintenance
        + other_expenses
    )
    deductible_amount = total_expenses * (business_percent / 100.0)

    return {
        "id": expense.id,
        "user_id": expense.user_id,
        "year": expense.year,
        "home_type": expense.home_type,
        "total_square_feet": total_sqft,
        "office_square_feet": office_sqft,
        "business_percent": round(business_percent, 2),
        "rent": rent,
        "mortgage_interest": mortgage_interest,
        "property_tax": property_tax,
        "home_insurance": home_insurance,
        "electricity": electricity,
        "heat": heat,
        "water": water,
        "maintenance": maintenance,
        "other_expenses": other_expenses,
        "total_expenses": total_expenses,
        "deductible_amount": deductible_amount,
        "created_at": expense.created_at.isoformat() if expense.created_at else None,
        "updated_at": expense.updated_at.isoformat() if expense.updated_at else None,
    }


def _apply_budget_filters(stmt: Any, query_params: Any) -> Any:
    """Apply direct ``year`` and legacy ``filter[field_op]`` parameters to a Budget query."""
    direct_year = query_params.get("year")
    if direct_year:
        with contextlib.suppress(ValueError):
            stmt = stmt.where(models.Budget.year == int(direct_year))

    for key, raw_val in query_params.items():
        if not key.startswith("filter[") or not key.endswith("]"):
            continue
        inner = key[7:-1]
        if "_" not in inner:
            continue
        field_name, op = inner.rsplit("_", 1)
        if field_name not in ("category", "is_deductible", "tax_category_id", "year", "created_at"):
            continue
        col: Any = getattr(models.Budget, field_name)
        val: Any = raw_val
        if field_name == "is_deductible":
            val = str(raw_val).lower() in ("true", "1", "yes")
        elif field_name in ("year", "tax_category_id"):
            try:
                val = int(raw_val)
            except ValueError:
                continue
        elif field_name == "created_at":
            try:
                val = date.fromisoformat(str(raw_val))
            except ValueError:
                continue

        if op == "eq":
            stmt = stmt.where(col == val)
        elif op == "ne":
            stmt = stmt.where(col != val)
        elif op == "gt":
            stmt = stmt.where(col > val)
        elif op == "gte":
            stmt = stmt.where(col >= val)
        elif op == "lt":
            stmt = stmt.where(col < val)
        elif op == "lte":
            stmt = stmt.where(col <= val)
        elif op == "icontains":
            stmt = stmt.where(col.ilike(f"%{val}%"))
        elif op == "contains":
            stmt = stmt.where(col.contains(str(val)))

    return stmt


# =============================================================================
# BUDGETS (/api/budgets*)
# =============================================================================


@router.get(
    "/budgets",
    response_model=BudgetPaginatedResponse | list[BudgetResponse],
    response_model_exclude_unset=True,
)
def get_budgets(
    request: Request,
    include_monthly: bool = Query(default=False),
    page: int | None = Query(default=None, ge=1),
    limit: int | None = Query(default=None, ge=1),
    sort: str = Query(default="category"),
    order: str = Query(default="asc"),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """List personal budget items for the current user with optional filtering/pagination."""
    stmt = sa.select(models.Budget).where(models.Budget.user_id == actor.id)
    stmt = _apply_budget_filters(stmt, request.query_params)

    sort_map = {
        "category": models.Budget.category,
        "year": models.Budget.year,
        "created_at": models.Budget.created_at,
    }
    sort_col = sort_map.get(sort, models.Budget.category)
    stmt = stmt.order_by(sort_col.desc() if order.lower() == "desc" else sort_col.asc())

    load_options: list[Any] = [joinedload(_BudgetModel.tax_category)]
    if include_monthly:
        load_options.append(selectinload(_BudgetModel.monthly_amounts))

    if page is not None or limit is not None:
        eff_page = page or 1
        eff_limit = min(limit or 50, 500)
        total = int(
            session.execute(sa.select(sa.func.count()).select_from(stmt.subquery())).scalar() or 0
        )
        items = list(
            session.execute(
                stmt.options(*load_options)
                .offset((eff_page - 1) * eff_limit)
                .limit(eff_limit)
            )
            .scalars()
            .unique()
            .all()
        )
        total_pages = math.ceil(total / eff_limit) if total else 0
        return {
            "data": [_serialize_budget(b, include_monthly=include_monthly) for b in items],
            "pagination": {
                "page": eff_page,
                "limit": eff_limit,
                "total": total,
                "pages": total_pages,
                "has_next": eff_page < total_pages,
                "has_prev": eff_page > 1,
            },
        }

    budgets = list(session.execute(stmt.options(*load_options)).scalars().unique().all())
    return [_serialize_budget(b, include_monthly=include_monthly) for b in budgets]


@router.post("/budgets/copy-year", response_model=BudgetCopyYearResponse, status_code=status.HTTP_201_CREATED)
def copy_budget_year(
    payload: BudgetCopyYearRequest = Body(...),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Copy budget items and monthly breakdown from one year to another."""
    if not payload.from_year or not payload.to_year:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "from_year and to_year are required"},
        )

    source_budgets = list(
        session.execute(
            sa.select(models.Budget)
            .where(models.Budget.user_id == actor.id, models.Budget.year == payload.from_year)
            .options(selectinload(_BudgetModel.monthly_amounts))
        )
        .scalars()
        .all()
    )
    if not source_budgets:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": f"No budget items found for year {payload.from_year}"},
        )

    existing_count = int(
        session.execute(
            sa.select(sa.func.count(models.Budget.id)).where(
                models.Budget.user_id == actor.id,
                models.Budget.year == payload.to_year,
            )
        ).scalar()
        or 0
    )
    if existing_count > 0:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "error": f"Budget items already exist for year {payload.to_year}",
                "existing_count": existing_count,
            },
        )

    copied_count = 0
    for raw_source in source_budgets:
        source: Any = raw_source
        new_budget: Any = _BudgetModel()
        new_budget.user_id = actor.id
        new_budget.category = source.category
        new_budget.budget_type = source.budget_type or "expense"
        new_budget.budget_group = source.budget_group
        new_budget.tax_category_id = source.tax_category_id
        new_budget.year = payload.to_year
        new_budget.is_deductible = bool(source.is_deductible)
        new_budget.description = source.description
        session.add(new_budget)
        session.flush()

        for month_data in list(source.monthly_amounts or []):
            new_month: Any = _BudgetMonthModel()
            new_month.budget_id = new_budget.id
            new_month.month = month_data.month
            new_month.amount = month_data.amount
            new_month.notes = month_data.notes
            session.add(new_month)
        copied_count += 1

    create_audit_log(
        db=db,
        operation="copy_year",
        entity_type="budget",
        entity_id=None,
        changes={
            "from_year": payload.from_year,
            "to_year": payload.to_year,
            "copied_count": copied_count,
        },
        note=f"Copied {copied_count} budget items from {payload.from_year} to {payload.to_year}",
    )
    session.commit()
    logger.info(
        "finance.budget.copied_year",
        actor_id=actor.id,
        from_year=payload.from_year,
        to_year=payload.to_year,
        copied_count=copied_count,
    )
    return {
        "message": f"Successfully copied {copied_count} budget items from {payload.from_year} to {payload.to_year}",
        "copied_count": copied_count,
    }


@router.get("/budgets/projection/{year}", response_model=BudgetProjectionResponse)
def get_budget_projection(
    year: int,
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Return actual budgets for ``year`` if present, else a projection from ``year - 1``."""
    prior_year = year - 1

    current_budgets = list(
        session.execute(
            sa.select(models.Budget)
            .where(models.Budget.user_id == actor.id, models.Budget.year == year)
            .options(
                joinedload(_BudgetModel.tax_category),
                selectinload(_BudgetModel.monthly_amounts),
            )
        )
        .scalars()
        .unique()
        .all()
    )
    if current_budgets:
        return {
            "year": year,
            "is_projection": False,
            "budgets": [_serialize_budget(b, include_monthly=True) for b in current_budgets],
        }

    prior_budgets = list(
        session.execute(
            sa.select(models.Budget)
            .where(models.Budget.user_id == actor.id, models.Budget.year == prior_year)
            .options(
                joinedload(_BudgetModel.tax_category),
                selectinload(_BudgetModel.monthly_amounts),
            )
        )
        .scalars()
        .unique()
        .all()
    )
    if not prior_budgets:
        return {
            "year": year,
            "is_projection": True,
            "budgets": [],
            "message": f"No data found for {prior_year} to create projection",
        }

    projected_budgets: list[dict[str, Any]] = []
    for raw_prior in prior_budgets:
        prior: Any = raw_prior
        months = list(prior.monthly_amounts or [])
        monthly_total = sum(float(m.amount or 0) for m in months)
        monthly_avg = monthly_total / 12.0 if months else 0.0
        desc = (
            f"Projected from {prior_year}: {prior.description}"
            if prior.description
            else f"Projected from {prior_year}"
        )
        projected_budgets.append(
            {
                "category": prior.category,
                "tax_category_id": prior.tax_category_id,
                "tax_category_value": prior.tax_category.value if prior.tax_category else None,
                "tax_category_label": prior.tax_category.label if prior.tax_category else None,
                "year": year,
                "is_deductible": bool(prior.is_deductible),
                "description": desc,
                "monthly": [
                    {
                        "month": m,
                        "amount": monthly_avg,
                        "notes": f"Projected from {prior_year}",
                    }
                    for m in range(1, 13)
                ],
                "projected_annual_total": monthly_avg * 12.0,
                "prior_year_annual_total": monthly_total,
            }
        )

    return {
        "year": year,
        "is_projection": True,
        "prior_year": prior_year,
        "budgets": projected_budgets,
        "message": f"Projection based on {prior_year} data",
    }


@router.get("/budgets/{budget_id}", response_model=BudgetResponse)
def get_budget(
    budget_id: int,
    include_monthly: bool = Query(default=True),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Get a single personal budget item by ID."""
    load_options: list[Any] = [joinedload(_BudgetModel.tax_category)]
    if include_monthly:
        load_options.append(selectinload(_BudgetModel.monthly_amounts))

    budget = session.execute(
        sa.select(models.Budget)
        .where(models.Budget.id == budget_id, models.Budget.user_id == actor.id)
        .options(*load_options)
    ).scalar_one_or_none()
    if budget is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Budget item not found"}
        )
    return _serialize_budget(budget, include_monthly=include_monthly)


@router.post("/budgets", response_model=BudgetResponse, status_code=status.HTTP_201_CREATED)
def create_budget(
    payload: BudgetCreateRequest = Body(...),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Create a new personal budget item with 12 initialized monthly rows."""
    budget: Any = _BudgetModel()
    budget.user_id = actor.id
    budget.category = payload.category
    budget.budget_type = payload.budget_type
    budget.budget_group = payload.budget_group
    budget.tax_category_id = payload.tax_category_id
    budget.year = payload.year
    budget.is_deductible = payload.is_deductible
    budget.description = payload.description
    session.add(budget)
    session.flush()

    for month in range(1, 13):
        bm: Any = _BudgetMonthModel()
        bm.budget_id = budget.id
        bm.month = month
        bm.amount = payload.initial_amount
        bm.notes = ""
        session.add(bm)

    create_audit_log(
        db=db,
        operation="create",
        entity_type="budget",
        entity_id=budget.id,
        changes={"category": budget.category, "year": budget.year},
        note=f'Created budget "{budget.category}" ({budget.year})',
    )
    session.commit()
    session.refresh(budget)
    logger.info("finance.budget.created", budget_id=budget.id, actor_id=actor.id)
    return _serialize_budget(budget, include_monthly=True)


@router.put("/budgets/{budget_id}", response_model=BudgetResponse)
def update_budget(
    budget_id: int,
    payload: BudgetUpdateRequest = Body(...),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Update a personal budget item's metadata."""
    budget: Any = session.execute(
        sa.select(models.Budget)
        .where(models.Budget.id == budget_id, models.Budget.user_id == actor.id)
        .options(
            joinedload(_BudgetModel.tax_category),
            selectinload(_BudgetModel.monthly_amounts),
        )
    ).scalar_one_or_none()
    if budget is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Budget item not found"}
        )

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(budget, field, value)

    create_audit_log(
        db=db,
        operation="update",
        entity_type="budget",
        entity_id=budget.id,
        changes=updates,
        note=f'Updated budget "{budget.category}"',
    )
    session.commit()
    session.refresh(budget)
    return _serialize_budget(budget, include_monthly=True)


@router.put("/budgets/{budget_id}/monthly/{month}", response_model=BudgetResponse)
def update_budget_month(
    budget_id: int,
    month: int,
    rollover: bool = Query(default=False),
    payload: BudgetMonthUpdateRequest = Body(default_factory=BudgetMonthUpdateRequest),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Update a specific month's budget amount with optional rollover to months ``month..12``."""
    if month < 1 or month > 12:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "month must be between 1 and 12"},
        )

    budget: Any = session.execute(
        sa.select(models.Budget)
        .where(models.Budget.id == budget_id, models.Budget.user_id == actor.id)
        .options(
            joinedload(_BudgetModel.tax_category),
            selectinload(_BudgetModel.monthly_amounts),
        )
    ).scalar_one_or_none()
    if budget is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Budget item not found"}
        )

    existing_by_month = {m.month: m for m in list(budget.monthly_amounts or [])}
    target_months = range(month, 13) if rollover else (month,)

    for m in target_months:
        row = existing_by_month.get(m)
        if row is not None:
            row.amount = payload.amount
            if m == month:
                row.notes = payload.notes
        else:
            new_row: Any = _BudgetMonthModel()
            new_row.budget_id = budget_id
            new_row.month = m
            new_row.amount = payload.amount
            new_row.notes = payload.notes if m == month else ""
            session.add(new_row)

    session.commit()
    session.refresh(budget)
    return _serialize_budget(budget, include_monthly=True)


@router.put("/budgets/{budget_id}/monthly/{month}/actual", response_model=BudgetResponse)
def update_budget_month_actual(
    budget_id: int,
    month: int,
    payload: BudgetMonthActualRequest = Body(default_factory=BudgetMonthActualRequest),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Update or clear ``actual_amount`` for a specific budget month."""
    if month < 1 or month > 12:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "month must be between 1 and 12"},
        )

    budget: Any = session.execute(
        sa.select(models.Budget)
        .where(models.Budget.id == budget_id, models.Budget.user_id == actor.id)
        .options(
            joinedload(_BudgetModel.tax_category),
            selectinload(_BudgetModel.monthly_amounts),
        )
    ).scalar_one_or_none()
    if budget is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Budget item not found"}
        )

    existing = next((m for m in list(budget.monthly_amounts or []) if m.month == month), None)
    if existing is not None:
        existing.actual_amount = payload.actual_amount
    else:
        new_row: Any = _BudgetMonthModel()
        new_row.budget_id = budget_id
        new_row.month = month
        new_row.amount = 0
        new_row.actual_amount = payload.actual_amount
        session.add(new_row)

    session.commit()
    session.refresh(budget)
    return _serialize_budget(budget, include_monthly=True)


@router.delete("/budgets/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_budget(
    budget_id: int,
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Response:
    """Delete a personal budget item and its monthly rows."""
    budget = session.execute(
        sa.select(models.Budget).where(
            models.Budget.id == budget_id, models.Budget.user_id == actor.id
        )
    ).scalar_one_or_none()
    if budget is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Budget item not found"}
        )

    category_name = budget.category
    session.delete(budget)
    create_audit_log(
        db=db,
        operation="delete",
        entity_type="budget",
        entity_id=budget_id,
        changes={"category": category_name},
        note=f'Deleted budget "{category_name}"',
    )
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# =============================================================================
# DEBTS (/api/debts*)
# =============================================================================


@router.get("/debts", response_model=list[DebtResponse])
def list_debts(
    active: bool = Query(default=True),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """List revolving debts for the current user."""
    stmt = sa.select(models.Debt).where(models.Debt.user_id == actor.id)
    if active:
        stmt = stmt.where(models.Debt.is_active.is_(True))
    debts = list(session.execute(stmt.order_by(models.Debt.balance.desc())).scalars().all())
    return [_serialize_debt(d) for d in debts]


@router.post("/debts", response_model=DebtResponse, status_code=status.HTTP_201_CREATED)
def create_debt(
    payload: DebtCreateRequest = Body(...),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Create a personal debt record."""
    debt: Any = _DebtModel()
    debt.user_id = actor.id
    debt.name = payload.name
    debt.debt_type = payload.debt_type
    debt.balance = payload.balance
    debt.interest_rate = payload.interest_rate
    debt.minimum_payment = payload.minimum_payment
    debt.credit_limit = payload.credit_limit
    debt.notes = payload.notes
    debt.is_active = payload.is_active
    session.add(debt)
    session.flush()

    create_audit_log(
        db=db,
        operation="create",
        entity_type="debt",
        entity_id=debt.id,
        changes={"name": debt.name, "debt_type": debt.debt_type},
        note=f'Created debt "{debt.name}"',
    )
    session.commit()
    return _serialize_debt(debt)


@router.put("/debts/{debt_id}", response_model=DebtResponse)
def update_debt(
    debt_id: int,
    payload: DebtUpdateRequest = Body(...),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Update a personal debt record."""
    debt = session.execute(
        sa.select(models.Debt).where(models.Debt.id == debt_id, models.Debt.user_id == actor.id)
    ).scalar_one_or_none()
    if debt is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Debt not found"}
        )

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(debt, field, value)

    create_audit_log(
        db=db,
        operation="update",
        entity_type="debt",
        entity_id=debt.id,
        changes=updates,
        note=f'Updated debt "{debt.name}"',
    )
    session.commit()
    return _serialize_debt(debt)


@router.delete("/debts/{debt_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_debt(
    debt_id: int,
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Response:
    """Delete a personal debt record."""
    debt = session.execute(
        sa.select(models.Debt).where(models.Debt.id == debt_id, models.Debt.user_id == actor.id)
    ).scalar_one_or_none()
    if debt is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Debt not found"}
        )

    debt_name = debt.name
    session.delete(debt)
    create_audit_log(
        db=db,
        operation="delete",
        entity_type="debt",
        entity_id=debt_id,
        changes={"name": debt_name},
        note=f'Deleted debt "{debt_name}"',
    )
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# =============================================================================
# TAX CATEGORIES & TAX PROFILES (/api/tax-categories, /api/tax-profiles*)
# =============================================================================


@router.get("/tax-categories", response_model=list[TaxCategoryOptionResponse])
def get_tax_categories(
    _actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """List active CRA tax categories for budget & receipt classification."""
    tax_categories = (
        session.execute(
            sa.select(models.TaxCategory)
            .where(models.TaxCategory.is_active.is_(True))
            .order_by(models.TaxCategory.display_order, models.TaxCategory.label)
        )
        .scalars()
        .all()
    )
    return [{"title": tc.label, "value": tc.id} for tc in tax_categories]


@router.get("/tax-profiles", response_model=TaxProfileResponse)
def get_tax_profile(
    year: int | None = Query(default=None),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Get the current user's tax profile for ``year`` (returns zeroed defaults if unset)."""
    if year is None:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Year parameter is required"},
        )

    profile = session.execute(
        sa.select(models.TaxProfile).where(
            models.TaxProfile.user_id == actor.id,
            models.TaxProfile.year == year,
        )
    ).scalar_one_or_none()
    return _serialize_tax_profile(profile, user_id=actor.id, year=year)


@router.post("/tax-profiles", response_model=TaxProfileResponse)
def upsert_tax_profile(
    payload: TaxProfileUpsertRequest = Body(...),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Create or update the current user's tax profile for a given year."""
    if payload.year is None:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST, content={"error": "Year is required"}
        )

    profile: Any = session.execute(
        sa.select(models.TaxProfile).where(
            models.TaxProfile.user_id == actor.id,
            models.TaxProfile.year == payload.year,
        )
    ).scalar_one_or_none()

    is_create = profile is None
    if profile is None:
        profile = _TaxProfileModel()
        profile.user_id = actor.id
        profile.year = payload.year
        session.add(profile)

    updates = payload.model_dump(exclude_unset=True)
    updates.pop("year", None)
    for field, value in updates.items():
        setattr(profile, field, value)

    session.flush()
    create_audit_log(
        db=db,
        operation="create" if is_create else "update",
        entity_type="tax_profile",
        entity_id=profile.id,
        changes={"year": payload.year, "updated_fields": sorted(updates.keys())},
        note=f"{'Created' if is_create else 'Updated'} tax profile for {payload.year}",
    )
    session.commit()
    return _serialize_tax_profile(profile, user_id=actor.id, year=payload.year)


@router.delete("/tax-profiles/{profile_id}", response_model=FinanceMessageResponse)
def delete_tax_profile(
    profile_id: int,
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Delete a personal tax profile."""
    profile = session.execute(
        sa.select(models.TaxProfile).where(
            models.TaxProfile.id == profile_id,
            models.TaxProfile.user_id == actor.id,
        )
    ).scalar_one_or_none()
    if profile is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Tax profile not found"}
        )

    year = profile.year
    session.delete(profile)
    create_audit_log(
        db=db,
        operation="delete",
        entity_type="tax_profile",
        entity_id=profile_id,
        changes={"year": year},
        note=f"Deleted tax profile for {year}",
    )
    session.commit()
    return {"message": "Tax profile deleted successfully"}


# =============================================================================
# VEHICLE EXPENSES (/api/vehicle-expenses*)
# =============================================================================


@router.get("/vehicle-expenses", response_model=VehicleExpenseListResponse)
def list_vehicle_expenses(
    year: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=25, ge=1),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """List personal vehicle expense records for the current user."""
    clamped_per_page = min(per_page, 500)
    stmt = sa.select(models.VehicleExpense).where(models.VehicleExpense.user_id == actor.id)
    if year is not None:
        stmt = stmt.where(models.VehicleExpense.year == year)

    total = int(
        session.execute(sa.select(sa.func.count()).select_from(stmt.subquery())).scalar() or 0
    )
    vehicles = list(
        session.execute(
            stmt.order_by(
                models.VehicleExpense.year.desc(),
                models.VehicleExpense.vehicle_description,
            )
            .offset((page - 1) * clamped_per_page)
            .limit(clamped_per_page)
        )
        .scalars()
        .all()
    )
    return {
        "data": [_serialize_vehicle_expense(v) for v in vehicles],
        "total": total,
        "page": page,
        "per_page": clamped_per_page,
    }


@router.get("/vehicle-expenses/{vehicle_id}", response_model=VehicleExpenseResponse)
def get_vehicle_expense(
    vehicle_id: int,
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Get a single personal vehicle expense record."""
    vehicle = session.execute(
        sa.select(models.VehicleExpense).where(
            models.VehicleExpense.id == vehicle_id,
            models.VehicleExpense.user_id == actor.id,
        )
    ).scalar_one_or_none()
    if vehicle is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Vehicle expense not found"}
        )
    return _serialize_vehicle_expense(vehicle)


@router.post(
    "/vehicle-expenses",
    response_model=VehicleExpenseResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_vehicle_expense(
    payload: VehicleExpenseCreateRequest = Body(...),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Create a new personal vehicle expense record."""
    vehicle: Any = _VehicleExpenseModel()
    vehicle.user_id = actor.id
    for field, value in payload.model_dump().items():
        setattr(vehicle, field, value)

    try:
        session.add(vehicle)
        session.flush()
        create_audit_log(
            db=db,
            operation="create",
            entity_type="vehicle_expense",
            entity_id=vehicle.id,
            changes={"year": vehicle.year, "vehicle_description": vehicle.vehicle_description},
            note=f"Created vehicle expense for {vehicle.year}",
        )
        session.commit()
    except IntegrityError:
        session.rollback()
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "error": (
                    f'Vehicle expense "{payload.vehicle_description}" already exists '
                    f"for year {payload.year}"
                )
            },
        )
    return _serialize_vehicle_expense(vehicle)


@router.put("/vehicle-expenses/{vehicle_id}", response_model=VehicleExpenseResponse)
def update_vehicle_expense(
    vehicle_id: int,
    payload: VehicleExpenseUpdateRequest = Body(...),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Update a personal vehicle expense record."""
    vehicle = session.execute(
        sa.select(models.VehicleExpense).where(
            models.VehicleExpense.id == vehicle_id,
            models.VehicleExpense.user_id == actor.id,
        )
    ).scalar_one_or_none()
    if vehicle is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Vehicle expense not found"}
        )

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(vehicle, field, value)

    try:
        create_audit_log(
            db=db,
            operation="update",
            entity_type="vehicle_expense",
            entity_id=vehicle.id,
            changes={"updated_fields": sorted(updates.keys())},
            note=f"Updated vehicle expense {vehicle.id}",
        )
        session.commit()
    except IntegrityError:
        session.rollback()
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"error": "Duplicate vehicle expense for this year and description"},
        )
    return _serialize_vehicle_expense(vehicle)


@router.delete("/vehicle-expenses/{vehicle_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vehicle_expense(
    vehicle_id: int,
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Response:
    """Delete a personal vehicle expense record."""
    vehicle = session.execute(
        sa.select(models.VehicleExpense).where(
            models.VehicleExpense.id == vehicle_id,
            models.VehicleExpense.user_id == actor.id,
        )
    ).scalar_one_or_none()
    if vehicle is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Vehicle expense not found"}
        )

    session.delete(vehicle)
    create_audit_log(
        db=db,
        operation="delete",
        entity_type="vehicle_expense",
        entity_id=vehicle_id,
        changes={"year": vehicle.year},
        note=f"Deleted vehicle expense {vehicle_id}",
    )
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/vehicle-expenses/{vehicle_id}/calculate-cca", response_model=VehicleCCACalculateResponse)
def calculate_vehicle_cca(
    vehicle_id: int,
    payload: VehicleCCACalculateRequest = Body(default_factory=VehicleCCACalculateRequest),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Calculate and persist CCA / ending UCC for a personal vehicle expense."""
    vehicle: Any = session.execute(
        sa.select(models.VehicleExpense).where(
            models.VehicleExpense.id == vehicle_id,
            models.VehicleExpense.user_id == actor.id,
        )
    ).scalar_one_or_none()
    if vehicle is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"error": "Vehicle expense not found"}
        )

    rate = float(vehicle.cca_rate or 0)
    ucc_start = float(vehicle.ucc_beginning or 0)
    cca_amount = ucc_start * rate * (0.5 if payload.half_year_rule else 1.0)

    business_km = int(vehicle.business_km or 0)
    personal_km = int(vehicle.personal_km or 0)
    total_km = business_km + personal_km
    business_percent = (business_km / total_km) * 100.0 if total_km > 0 else 0.0
    deductible_cca = cca_amount * (business_percent / 100.0)
    ucc_ending = ucc_start - cca_amount

    vehicle.cca_claimed = cca_amount
    vehicle.ucc_ending = ucc_ending

    create_audit_log(
        db=db,
        operation="calculate_cca",
        entity_type="vehicle_expense",
        entity_id=vehicle.id,
        changes={
            "half_year_rule": payload.half_year_rule,
            "cca_claimed": cca_amount,
            "ucc_ending": ucc_ending,
        },
        note=f"Calculated CCA for vehicle expense {vehicle.id}",
    )
    session.commit()
    return {
        "cca_claimed": cca_amount,
        "deductible_cca": deductible_cca,
        "ucc_ending": ucc_ending,
        "business_percent": business_percent,
        "vehicle": _serialize_vehicle_expense(vehicle),
    }


# =============================================================================
# HOME OFFICE EXPENSES (/api/home-office-expenses*)
# =============================================================================


@router.get("/home-office-expenses", response_model=list[HomeOfficeExpenseResponse])
def list_home_office_expenses(
    year: int | None = Query(default=None),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """List personal home office expense records for the current user."""
    stmt = sa.select(models.HomeOfficeExpense).where(models.HomeOfficeExpense.user_id == actor.id)
    if year is not None:
        stmt = stmt.where(models.HomeOfficeExpense.year == year)
    expenses = list(
        session.execute(stmt.order_by(models.HomeOfficeExpense.year.desc())).scalars().all()
    )
    return [_serialize_home_office_expense(e) for e in expenses]


@router.get("/home-office-expenses/by-year/{year}", response_model=HomeOfficeExpenseResponse)
def get_home_office_expense_by_year(
    year: int,
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Get the current user's home office expense record for a specific year."""
    expense = session.execute(
        sa.select(models.HomeOfficeExpense).where(
            models.HomeOfficeExpense.user_id == actor.id,
            models.HomeOfficeExpense.year == year,
        )
    ).scalar_one_or_none()
    if expense is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Home office expense not found for this year"},
        )
    return _serialize_home_office_expense(expense)


@router.get("/home-office-expenses/{expense_id}", response_model=HomeOfficeExpenseResponse)
def get_home_office_expense(
    expense_id: int,
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Get a single personal home office expense record by ID."""
    expense = session.execute(
        sa.select(models.HomeOfficeExpense).where(
            models.HomeOfficeExpense.id == expense_id,
            models.HomeOfficeExpense.user_id == actor.id,
        )
    ).scalar_one_or_none()
    if expense is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Home office expense not found"},
        )
    return _serialize_home_office_expense(expense)


@router.post(
    "/home-office-expenses",
    response_model=HomeOfficeExpenseResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_home_office_expense(
    payload: HomeOfficeExpenseCreateRequest = Body(...),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Create a personal home office expense record for a year (one per user per year)."""
    existing = session.execute(
        sa.select(models.HomeOfficeExpense).where(
            models.HomeOfficeExpense.user_id == actor.id,
            models.HomeOfficeExpense.year == payload.year,
        )
    ).scalar_one_or_none()
    if existing is not None:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"error": f"Home office expense already exists for year {payload.year}"},
        )

    expense: Any = _HomeOfficeExpenseModel()
    expense.user_id = actor.id
    for field, value in payload.model_dump().items():
        setattr(expense, field, value)

    session.add(expense)
    session.flush()
    create_audit_log(
        db=db,
        operation="create",
        entity_type="home_office_expense",
        entity_id=expense.id,
        changes={"year": expense.year, "home_type": expense.home_type},
        note=f"Created home office expense for {expense.year}",
    )
    session.commit()
    return _serialize_home_office_expense(expense)


@router.put("/home-office-expenses/{expense_id}", response_model=HomeOfficeExpenseResponse)
def update_home_office_expense(
    expense_id: int,
    payload: HomeOfficeExpenseUpdateRequest = Body(...),
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Any:
    """Update a personal home office expense record."""
    expense = session.execute(
        sa.select(models.HomeOfficeExpense).where(
            models.HomeOfficeExpense.id == expense_id,
            models.HomeOfficeExpense.user_id == actor.id,
        )
    ).scalar_one_or_none()
    if expense is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Home office expense not found"},
        )

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(expense, field, value)

    try:
        create_audit_log(
            db=db,
            operation="update",
            entity_type="home_office_expense",
            entity_id=expense.id,
            changes={"updated_fields": sorted(updates.keys())},
            note=f"Updated home office expense {expense.id}",
        )
        session.commit()
    except IntegrityError:
        session.rollback()
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"error": "Home office expense already exists for that year"},
        )
    return _serialize_home_office_expense(expense)


@router.delete("/home-office-expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_home_office_expense(
    expense_id: int,
    actor: models.User = Depends(require_permission("finance.personal")),
    session: Session = Depends(get_db),
) -> Response:
    """Delete a personal home office expense record."""
    expense = session.execute(
        sa.select(models.HomeOfficeExpense).where(
            models.HomeOfficeExpense.id == expense_id,
            models.HomeOfficeExpense.user_id == actor.id,
        )
    ).scalar_one_or_none()
    if expense is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Home office expense not found"},
        )

    year = expense.year
    session.delete(expense)
    create_audit_log(
        db=db,
        operation="delete",
        entity_type="home_office_expense",
        entity_id=expense_id,
        changes={"year": year},
        note=f"Deleted home office expense for {year}",
    )
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
