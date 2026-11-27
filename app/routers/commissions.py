"""FastAPI router for Insurer Commission Agreements and Earnings Adjustments.

Replaces the legacy Flask ``app/api/commission_agreements.py`` and
``app/api/earnings_adjustments.py`` blueprints.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

import models
from app.fastapi_deps import get_current_user, get_db, require_permission
from app.routers.base import create_router
from app.schemas.commissions import (
    AgreementConflictCheckRequest,
    AgreementConflictCheckResponse,
    CompanyAgreementCreateRequest,
    CompanyAgreementDeleteResponse,
    CompanyAgreementDetailResponse,
    CompanyAgreementMutationResponse,
    CompanyAgreementsListResponse,
    CompanyAgreementUpdateRequest,
    EarningsAdjustmentCreateRequest,
    EarningsAdjustmentDeleteResponse,
    EarningsAdjustmentEnvelope,
    EarningsAdjustmentsListResponse,
    EarningsAdjustmentUpdateRequest,
    EndCompanyAgreementRequest,
)
from app.services.auth.permissions import user_has_permission
from app.services.auth.rbac import get_account_branch_scope, user_is_admin
from app.services.commissions.agreement_service import (
    CommissionAgreementServiceError,
    check_agreement_conflicts,
    create_agreement,
    delete_agreement,
    end_agreement,
    get_agreement,
    list_agreements,
    update_agreement,
)
from app.services.commissions.earnings_adjustment_service import (
    EarningsAdjustmentServiceError,
    create_adjustment,
    delete_adjustment,
    get_adjustment,
    list_adjustments,
    update_adjustment,
)

router = create_router(prefix="/api", tags=["Commissions & Adjustments"])


def _handle_agreement_error(exc: CommissionAgreementServiceError) -> JSONResponse:
    payload: dict[str, Any] = {"success": False, "error": exc.message}
    if exc.conflicts is not None:
        payload["conflicts"] = exc.conflicts
    return JSONResponse(status_code=exc.status_code, content=payload)


def _handle_adjustment_error(exc: EarningsAdjustmentServiceError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"success": False, "error": exc.message})


def _parse_optional_bool(raw: str | None) -> bool | None:
    if raw is None:
        return None
    lowered = raw.strip().lower()
    if lowered in ("", "all"):
        return None
    if lowered in ("true", "1", "yes"):
        return True
    if lowered in ("false", "0", "no"):
        return False
    return None


def _can_manage_adjustments(user: models.User) -> bool:
    return (
        user_is_admin(user)
        or user_has_permission(user, "statements.manage")
        or user_has_permission(user, "commissions.manage")
    )


async def _require_adjustment_manager(
    user: models.User = Depends(get_current_user),
) -> models.User:
    if _can_manage_adjustments(user):
        return user
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={
            "success": False,
            "error": "Forbidden",
            "message": "Requires 'statements.manage' or 'commissions.manage' permission.",
        },
    )


# ===========================================================================
# Insurer Commission Agreements (/api/commissions/agreements/*)
# ===========================================================================


@router.get("/commissions/agreements", response_model=CompanyAgreementsListResponse)
def list_company_agreements(
    insurance_company_id: int | None = Query(default=None, ge=1),
    line_of_business_id: int | None = Query(default=None, ge=1),
    is_active: str | None = Query(default=None),
    as_of_date: date | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=500),
    _user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    active_filter = _parse_optional_bool(is_active)
    result = list_agreements(
        session,
        insurance_company_id=insurance_company_id,
        line_of_business_id=line_of_business_id,
        is_active=active_filter,
        as_of_date=as_of_date,
        page=page,
        per_page=per_page,
    )
    return {"success": True, **result}


@router.post(
    "/commissions/agreements/conflicts",
    response_model=AgreementConflictCheckResponse,
)
def check_company_agreement_conflicts(
    payload: AgreementConflictCheckRequest,
    _actor: models.User = Depends(require_permission("commissions.manage")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        conflicts = check_agreement_conflicts(
            session,
            insurance_company_id=payload.insurance_company_id,
            line_of_business_id=payload.line_of_business_id,
            effective_date=payload.effective_date,
            end_date=payload.end_date,
            transaction_types=payload.transaction_types,
            exclude_agreement_id=payload.exclude_agreement_id,
        )
    except CommissionAgreementServiceError as exc:
        return _handle_agreement_error(exc)
    return {
        "success": True,
        "has_conflicts": len(conflicts) > 0,
        "conflicts": conflicts,
        "count": len(conflicts),
    }


@router.post(
    "/commissions/agreements",
    response_model=CompanyAgreementMutationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_company_agreement(
    payload: CompanyAgreementCreateRequest,
    actor: models.User = Depends(require_permission("commissions.manage")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        agreement = create_agreement(
            session,
            actor=actor,
            insurance_company_id=payload.insurance_company_id,
            line_of_business_id=payload.line_of_business_id,
            commission_rate=payload.commission_rate,
            effective_date=payload.effective_date,
            end_date=payload.end_date,
            label=payload.label,
            transaction_types=payload.transaction_types,
            priority=payload.priority,
            notes=payload.notes,
            check_conflicts=payload.check_conflicts,
            auto_close_previous=payload.auto_close_previous,
        )
    except CommissionAgreementServiceError as exc:
        return _handle_agreement_error(exc)
    return {
        "success": True,
        "agreement": agreement,
        "message": "Commission agreement created successfully",
    }


@router.get("/commissions/agreements/{agreement_id}", response_model=CompanyAgreementDetailResponse)
def get_company_agreement(
    agreement_id: int,
    _user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    try:
        agreement = get_agreement(session, agreement_id)
    except CommissionAgreementServiceError as exc:
        return _handle_agreement_error(exc)
    return {"success": True, "agreement": agreement}


@router.put("/commissions/agreements/{agreement_id}", response_model=CompanyAgreementMutationResponse)
def update_company_agreement(
    agreement_id: int,
    payload: CompanyAgreementUpdateRequest,
    actor: models.User = Depends(require_permission("commissions.manage")),
    session: Session = Depends(get_db),
) -> Any:
    updates = payload.model_dump(exclude_unset=True)
    check_conflicts_flag = bool(updates.pop("check_conflicts", payload.check_conflicts))
    try:
        agreement = update_agreement(
            session,
            actor=actor,
            agreement_id=agreement_id,
            updates=updates,
            check_conflicts=check_conflicts_flag,
        )
    except CommissionAgreementServiceError as exc:
        return _handle_agreement_error(exc)
    return {
        "success": True,
        "agreement": agreement,
        "message": "Commission agreement updated successfully",
    }


@router.put(
    "/commissions/agreements/{agreement_id}/end",
    response_model=CompanyAgreementMutationResponse,
)
def end_company_agreement(
    agreement_id: int,
    payload: EndCompanyAgreementRequest,
    actor: models.User = Depends(require_permission("commissions.manage")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        agreement = end_agreement(
            session,
            actor=actor,
            agreement_id=agreement_id,
            end_date=payload.end_date,
            notes=payload.notes,
        )
    except CommissionAgreementServiceError as exc:
        return _handle_agreement_error(exc)
    return {
        "success": True,
        "agreement": agreement,
        "message": f"Agreement ended effective {payload.end_date.isoformat()}",
    }


@router.delete(
    "/commissions/agreements/{agreement_id}",
    response_model=CompanyAgreementDeleteResponse,
)
def delete_company_agreement(
    agreement_id: int,
    actor: models.User = Depends(require_permission("commissions.manage")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        delete_agreement(session, actor=actor, agreement_id=agreement_id)
    except CommissionAgreementServiceError as exc:
        return _handle_agreement_error(exc)
    return {"success": True, "message": "Commission agreement deleted successfully"}


# ===========================================================================
# Earnings Adjustments (/api/earnings-adjustments/*)
# ===========================================================================


@router.get("/earnings-adjustments", response_model=EarningsAdjustmentsListResponse)
def list_earnings_adjustments(
    payment_month: str | None = Query(default=None),
    fiscal_year: int | None = Query(default=None, ge=1990, le=2100),
    user_id: int | None = Query(default=None, ge=1),
    branch_id: int | None = Query(default=None, ge=1),
    current_user: models.User = Depends(require_permission("commissions.read")),
    session: Session = Depends(get_db),
) -> Any:
    effective_user_id = user_id
    if not _can_manage_adjustments(current_user):
        if user_id is not None and user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"success": False, "error": "You may only view your own earnings adjustments."},
            )
        if branch_id is not None and branch_id not in get_account_branch_scope(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"success": False, "error": "Branch access denied."},
            )
        effective_user_id = current_user.id

    try:
        rows = list_adjustments(
            session,
            payment_month=payment_month,
            fiscal_year=fiscal_year,
            user_id=effective_user_id,
            branch_id=branch_id,
        )
    except EarningsAdjustmentServiceError as exc:
        return _handle_adjustment_error(exc)
    return {"success": True, "data": rows}


@router.post(
    "/earnings-adjustments",
    response_model=EarningsAdjustmentEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def create_earnings_adjustment(
    payload: EarningsAdjustmentCreateRequest,
    actor: models.User = Depends(_require_adjustment_manager),
    session: Session = Depends(get_db),
) -> Any:
    try:
        row = create_adjustment(
            session,
            actor=actor,
            payment_month=payload.payment_month,
            amount=payload.amount,
            description=payload.description,
            user_id=payload.user_id,
            branch_id=payload.branch_id,
        )
    except EarningsAdjustmentServiceError as exc:
        return _handle_adjustment_error(exc)
    return {"success": True, "data": row}


@router.get("/earnings-adjustments/{adjustment_id}", response_model=EarningsAdjustmentEnvelope)
def get_earnings_adjustment(
    adjustment_id: int,
    current_user: models.User = Depends(require_permission("commissions.read")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        row = get_adjustment(session, adjustment_id)
    except EarningsAdjustmentServiceError as exc:
        return _handle_adjustment_error(exc)
    if not _can_manage_adjustments(current_user) and row.get("user_id") != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"success": False, "error": "Access denied."},
        )
    return {"success": True, "data": row}


@router.put("/earnings-adjustments/{adjustment_id}", response_model=EarningsAdjustmentEnvelope)
def update_earnings_adjustment(
    adjustment_id: int,
    payload: EarningsAdjustmentUpdateRequest,
    actor: models.User = Depends(_require_adjustment_manager),
    session: Session = Depends(get_db),
) -> Any:
    updates = payload.model_dump(exclude_unset=True)
    try:
        row = update_adjustment(
            session,
            actor=actor,
            adjustment_id=adjustment_id,
            updates=updates,
        )
    except EarningsAdjustmentServiceError as exc:
        return _handle_adjustment_error(exc)
    return {"success": True, "data": row}


@router.delete(
    "/earnings-adjustments/{adjustment_id}",
    response_model=EarningsAdjustmentDeleteResponse,
)
def delete_earnings_adjustment(
    adjustment_id: int,
    actor: models.User = Depends(_require_adjustment_manager),
    session: Session = Depends(get_db),
) -> Any:
    try:
        delete_adjustment(session, actor=actor, adjustment_id=adjustment_id)
    except EarningsAdjustmentServiceError as exc:
        return _handle_adjustment_error(exc)
    return {"success": True, "deleted_id": adjustment_id}
