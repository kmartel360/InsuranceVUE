"""FastAPI router for Track A CRM Slice A1: Global Search, Dashboard Card Stats, Additional Interests & Referrals.

Replaces the legacy Flask ``app/api/search.py``, ``app/api/additional_interests.py``,
``app/api/referral.py``, and ``/api/dashboard/card-stats`` from ``app/api/dashboard.py``.
"""

from __future__ import annotations

from typing import Any

from fastapi import Depends, Query, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

import models
from app.fastapi_deps import get_current_user, get_db, require_permission
from app.routers.base import create_router
from app.schemas.crm import (
    AdditionalInterestCreateRequest,
    AdditionalInterestResponse,
    AdditionalInterestsListResponse,
    AdditionalInterestUpdateRequest,
    DashboardCardStatsResponse,
    GlobalSearchResponse,
    ReferralCreateRequest,
    ReferralDeleteResponse,
    ReferralResponse,
    ReferralsListResponse,
    ReferralUpdateRequest,
)
from app.services.crm import (
    CrmServiceError,
    create_additional_interest,
    create_referral,
    delete_additional_interest,
    delete_referral,
    get_additional_interest,
    get_dashboard_card_stats,
    get_referral,
    list_additional_interests,
    list_referrals,
    run_global_search,
    update_additional_interest,
    update_referral,
)

router = create_router(prefix="/api", tags=["CRM Core"])


def _handle_error(exc: CrmServiceError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"error": exc.message})


# ===========================================================================
# Global Search (/api/search)
# ===========================================================================


@router.get("/search", response_model=GlobalSearchResponse)
def global_search(
    q: str = Query(default=""),
    user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    return run_global_search(session, user, q)


# ===========================================================================
# Dashboard Card Stats (/api/dashboard/card-stats)
# ===========================================================================


@router.get("/dashboard/card-stats", response_model=DashboardCardStatsResponse)
def dashboard_card_stats(
    user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    return get_dashboard_card_stats(session, user)


# ===========================================================================
# Additional Interests (/api/additional-interests/*)
# ===========================================================================


@router.get("/additional-interests", response_model=AdditionalInterestsListResponse)
def get_additional_interests(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=100),
    search: str | None = Query(default=None),
    _user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    return list_additional_interests(session, search=search, page=page, per_page=per_page)


@router.get("/additional-interests/{interest_id}", response_model=AdditionalInterestResponse)
def get_additional_interest_detail(
    interest_id: int,
    _user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return get_additional_interest(session, interest_id)
    except CrmServiceError as exc:
        return _handle_error(exc)


@router.post(
    "/additional-interests",
    response_model=AdditionalInterestResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_additional_interest_route(
    payload: AdditionalInterestCreateRequest,
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return create_additional_interest(
            session,
            actor=actor,
            name=payload.name,
            address1=payload.address1,
            address2=payload.address2,
            city=payload.city,
            province=payload.province,
            postal_code=payload.postal_code,
        )
    except CrmServiceError as exc:
        return _handle_error(exc)


@router.put("/additional-interests/{interest_id}", response_model=AdditionalInterestResponse)
def update_additional_interest_route(
    interest_id: int,
    payload: AdditionalInterestUpdateRequest,
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    updates = payload.model_dump(exclude_unset=True)
    try:
        return update_additional_interest(
            session,
            actor=actor,
            interest_id=interest_id,
            updates=updates,
        )
    except CrmServiceError as exc:
        return _handle_error(exc)


@router.delete(
    "/additional-interests/{interest_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_additional_interest_route(
    interest_id: int,
    actor: models.User = Depends(require_permission("clients.delete")),
    session: Session = Depends(get_db),
) -> Response:
    try:
        delete_additional_interest(session, actor=actor, interest_id=interest_id)
    except CrmServiceError as exc:
        return _handle_error(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ===========================================================================
# Referrals (/api/referrals/*)
# ===========================================================================


@router.get("/referrals", response_model=ReferralsListResponse)
def get_referrals_route(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=25, ge=1, le=500),
    status_eq: str | None = Query(default=None, alias="filter[status_eq]"),
    referrer_eq: str | None = Query(default=None, alias="filter[referrer_customer_code_eq]"),
    status_param: str | None = Query(default=None, alias="status"),
    referrer_param: str | None = Query(default=None, alias="referrer_customer_code"),
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    return list_referrals(
        session,
        user=user,
        status_filter=status_eq or status_param,
        referrer_customer_code=referrer_eq or referrer_param,
        page=page,
        per_page=per_page,
    )


@router.get("/referrals/{referral_id}", response_model=ReferralResponse)
def get_referral_route(
    referral_id: int,
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return get_referral(session, user=user, referral_id=referral_id)
    except CrmServiceError as exc:
        return _handle_error(exc)


@router.post(
    "/referrals",
    response_model=ReferralResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_referral_route(
    payload: ReferralCreateRequest,
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return create_referral(
            session,
            actor=actor,
            prospect_name=payload.prospect_name,
            referrer_customer_code=payload.referrer_customer_code,
            prospect_phone=payload.prospect_phone,
            prospect_email=payload.prospect_email,
            status=payload.status,
            notes=payload.notes,
            converted_customer_code=payload.converted_customer_code,
        )
    except CrmServiceError as exc:
        return _handle_error(exc)


@router.put("/referrals/{referral_id}", response_model=ReferralResponse)
def update_referral_route(
    referral_id: int,
    payload: ReferralUpdateRequest,
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    updates = payload.model_dump(exclude_unset=True)
    try:
        return update_referral(session, actor=actor, referral_id=referral_id, updates=updates)
    except CrmServiceError as exc:
        return _handle_error(exc)


@router.delete("/referrals/{referral_id}", response_model=ReferralDeleteResponse)
def delete_referral_route(
    referral_id: int,
    actor: models.User = Depends(require_permission("clients.delete")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        delete_referral(session, actor=actor, referral_id=referral_id)
    except CrmServiceError as exc:
        return _handle_error(exc)
    return {"message": "Referral deleted successfully"}
