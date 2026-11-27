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
)
from app.services.auth.rate_limit import rate_limit
from app.services.crm import (
    CrmServiceError,
    create_additional_interest,
    delete_additional_interest,
    get_additional_interest,
    get_dashboard_card_stats,
    list_additional_interests,
    run_global_search,
    update_additional_interest,
)

router = create_router(prefix="/api", tags=["CRM Core"])


def _handle_error(exc: CrmServiceError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"error": exc.message})


# ===========================================================================
# Global Search (/api/search)
# ===========================================================================


@router.get(
    "/search",
    response_model=GlobalSearchResponse,
    dependencies=[Depends(rate_limit("crm.search", limits=((120, 60),)))],
)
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
