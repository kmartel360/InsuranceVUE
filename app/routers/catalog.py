"""FastAPI Reference Catalogues Router: Insurance Companies, Lines of Business & Short-Rate Tables.

Replaces legacy Flask + Marshmallow + APIFairy routes:
- ``app/api/insurance_company.py``
- ``app/api/line_of_business.py``
- ``app/api/short_rate.py``

All write operations are protected by ``require_permission("insurers.manage")``
and record structured ``structlog`` events + ``AuditLog`` rows.
"""

from __future__ import annotations

from typing import Any

from fastapi import Depends, Path, Query, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

import models
from app.fastapi_deps import get_current_user, get_db, require_permission
from app.routers.base import create_router
from app.schemas.auth import MessageResponse
from app.schemas.catalog import (
    AutoCarrierOfferingEnvelope,
    AutoCarrierOfferingUpsertRequest,
    AutoOfferingCatalogueEnvelope,
    InsuranceCompaniesListResponse,
    InsuranceCompanyCreateRequest,
    InsuranceCompanyResponse,
    InsuranceCompanyUpdateRequest,
    LineOfBusinessCreateRequest,
    LineOfBusinessResponse,
    LineOfBusinessUpdateRequest,
    ShortRateCalculateEnvelope,
    ShortRateCalculateRequest,
    ShortRateTableCreateRequest,
    ShortRateTableEnvelope,
    ShortRateTablesListResponse,
    ShortRateTableUpdateRequest,
)
from app.services.catalog import (
    CatalogError,
    apply_carrier_auto_offerings_preset,
    calculate_short_rate,
    create_insurance_company,
    create_line_of_business,
    create_short_rate_table,
    deactivate_short_rate_table,
    delete_insurance_company,
    delete_line_of_business,
    get_auto_offerings_catalogue,
    get_carrier_auto_offerings,
    get_insurance_company,
    get_line_of_business,
    get_short_rate_table,
    list_insurance_companies,
    list_lines_of_business,
    list_short_rate_tables,
    update_insurance_company,
    update_line_of_business,
    update_short_rate_table,
    upsert_carrier_auto_offerings,
)

router = create_router(prefix="/api", tags=["Reference Catalogues"])
_require_insurers_manage = require_permission("insurers.manage")


def _handle_catalog_error(exc: CatalogError) -> JSONResponse:
    body: dict[str, Any] = {"error": exc.error}
    if exc.message != exc.error:
        body["message"] = exc.message
    return JSONResponse(status_code=exc.status_code, content=body)


# ===========================================================================
# Insurance Companies (/api/insurance-companies)
# ===========================================================================


@router.get("/insurance-companies", response_model=InsuranceCompaniesListResponse)
def list_insurance_companies_endpoint(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=500, ge=1, le=500),
    search: str = Query(default="", max_length=200),
    _user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    return list_insurance_companies(session, page=page, per_page=per_page, search=search.strip())


@router.get("/insurance-companies/{company_id}", response_model=InsuranceCompanyResponse)
def get_insurance_company_endpoint(
    company_id: int = Path(..., ge=1),
    _user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return get_insurance_company(session, company_id)
    except CatalogError as exc:
        return _handle_catalog_error(exc)


@router.post(
    "/insurance-companies",
    response_model=InsuranceCompanyResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_insurance_company_endpoint(
    payload: InsuranceCompanyCreateRequest,
    actor: models.User = Depends(_require_insurers_manage),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return create_insurance_company(session, payload.model_dump(), actor=actor)
    except CatalogError as exc:
        return _handle_catalog_error(exc)


@router.put("/insurance-companies/{company_id}", response_model=InsuranceCompanyResponse)
def update_insurance_company_endpoint(
    payload: InsuranceCompanyUpdateRequest,
    company_id: int = Path(..., ge=1),
    actor: models.User = Depends(_require_insurers_manage),
    session: Session = Depends(get_db),
) -> Any:
    data = payload.model_dump(exclude_unset=True)
    if not data:
        return JSONResponse(status_code=400, content={"error": "No data provided"})
    try:
        return update_insurance_company(session, company_id, data, actor=actor)
    except CatalogError as exc:
        return _handle_catalog_error(exc)


@router.delete("/insurance-companies/{company_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_insurance_company_endpoint(
    company_id: int = Path(..., ge=1),
    actor: models.User = Depends(_require_insurers_manage),
    session: Session = Depends(get_db),
) -> Response:
    try:
        delete_insurance_company(session, company_id, actor=actor)
    except CatalogError as exc:
        return _handle_catalog_error(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ===========================================================================
# Lines of Business (/api/line-of-business)
# ===========================================================================


@router.get("/line-of-business", response_model=list[LineOfBusinessResponse])
def list_lobs_endpoint(
    include_inactive: bool = Query(default=False),
    _user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    return list_lines_of_business(session, include_inactive=include_inactive)


@router.get("/line-of-business/{lob_id}", response_model=LineOfBusinessResponse)
def get_lob_endpoint(
    lob_id: int = Path(..., ge=1),
    _user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return get_line_of_business(session, lob_id)
    except CatalogError as exc:
        return _handle_catalog_error(exc)


@router.post(
    "/line-of-business",
    response_model=LineOfBusinessResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_lob_endpoint(
    payload: LineOfBusinessCreateRequest,
    actor: models.User = Depends(_require_insurers_manage),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return create_line_of_business(session, payload.model_dump(), actor=actor)
    except CatalogError as exc:
        return _handle_catalog_error(exc)


@router.put("/line-of-business/{lob_id}", response_model=LineOfBusinessResponse)
def update_lob_endpoint(
    payload: LineOfBusinessUpdateRequest,
    lob_id: int = Path(..., ge=1),
    actor: models.User = Depends(_require_insurers_manage),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return update_line_of_business(session, lob_id, payload.model_dump(exclude_unset=True), actor=actor)
    except CatalogError as exc:
        return _handle_catalog_error(exc)


@router.delete("/line-of-business/{lob_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lob_endpoint(
    lob_id: int = Path(..., ge=1),
    actor: models.User = Depends(_require_insurers_manage),
    session: Session = Depends(get_db),
) -> Response:
    try:
        delete_line_of_business(session, lob_id, actor=actor)
    except CatalogError as exc:
        return _handle_catalog_error(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ===========================================================================
# Short-Rate Cancellation Tables & Calculator (/api/short-rate/*)
# ===========================================================================


@router.get("/short-rate/tables", response_model=ShortRateTablesListResponse)
def list_short_rate_tables_endpoint(
    insurance_company_id: int | None = Query(default=None, ge=1),
    line_of_business_id: int | None = Query(default=None, ge=1),
    include_inactive: bool = Query(default=False),
    _user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    return {
        "data": list_short_rate_tables(
            session,
            insurance_company_id=insurance_company_id,
            line_of_business_id=line_of_business_id,
            include_inactive=include_inactive,
        )
    }


@router.post(
    "/short-rate/tables",
    response_model=ShortRateTableEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def create_short_rate_table_endpoint(
    payload: ShortRateTableCreateRequest,
    actor: models.User = Depends(_require_insurers_manage),
    session: Session = Depends(get_db),
) -> Any:
    try:
        table = create_short_rate_table(session, payload.model_dump(), actor=actor)
    except CatalogError as exc:
        return _handle_catalog_error(exc)
    return {"data": table}


@router.get("/short-rate/tables/{table_id}", response_model=ShortRateTableEnvelope)
def get_short_rate_table_endpoint(
    table_id: int = Path(..., ge=1),
    _user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return {"data": get_short_rate_table(session, table_id)}
    except CatalogError as exc:
        return _handle_catalog_error(exc)


@router.put("/short-rate/tables/{table_id}", response_model=ShortRateTableEnvelope)
def update_short_rate_table_endpoint(
    payload: ShortRateTableUpdateRequest,
    table_id: int = Path(..., ge=1),
    actor: models.User = Depends(_require_insurers_manage),
    session: Session = Depends(get_db),
) -> Any:
    try:
        table = update_short_rate_table(
            session,
            table_id,
            payload.model_dump(exclude_unset=True),
            actor=actor,
        )
    except CatalogError as exc:
        return _handle_catalog_error(exc)
    return {"data": table}


@router.delete("/short-rate/tables/{table_id}", response_model=MessageResponse)
def deactivate_short_rate_table_endpoint(
    table_id: int = Path(..., ge=1),
    actor: models.User = Depends(_require_insurers_manage),
    session: Session = Depends(get_db),
) -> Any:
    try:
        deactivate_short_rate_table(session, table_id, actor=actor)
    except CatalogError as exc:
        return _handle_catalog_error(exc)
    return {"message": "Table deactivated"}


@router.post("/short-rate/calculate", response_model=ShortRateCalculateEnvelope)
def calculate_short_rate_endpoint(
    payload: ShortRateCalculateRequest,
    _user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    try:
        result = calculate_short_rate(
            session,
            table_id=payload.table_id,
            annual_premium=payload.annual_premium,
            start_date=payload.start_date,
            expiry_date=payload.expiry_date,
            cancellation_date=payload.cancellation_date,
            amount_paid=payload.amount_paid,
        )
    except CatalogError as exc:
        return _handle_catalog_error(exc)
    return {"data": result}


# ===========================================================================
# Per-Insurer Auto Offerings Matrix (/api/auto-offerings/*, /api/insurance-companies/{id}/auto-offerings)
# ===========================================================================


@router.get("/auto-offerings/catalogue", response_model=AutoOfferingCatalogueEnvelope)
def get_auto_offerings_catalogue_endpoint(
    _user: models.User = Depends(get_current_user),
) -> Any:
    return {"data": get_auto_offerings_catalogue()}


@router.get(
    "/insurance-companies/{company_id}/auto-offerings",
    response_model=AutoCarrierOfferingEnvelope,
)
def get_carrier_auto_offerings_endpoint(
    company_id: int = Path(..., ge=1),
    _user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return {"data": get_carrier_auto_offerings(session, company_id)}
    except CatalogError as exc:
        return _handle_catalog_error(exc)


@router.put(
    "/insurance-companies/{company_id}/auto-offerings",
    response_model=AutoCarrierOfferingEnvelope,
)
def upsert_carrier_auto_offerings_endpoint(
    payload: AutoCarrierOfferingUpsertRequest,
    company_id: int = Path(..., ge=1),
    actor: models.User = Depends(_require_insurers_manage),
    session: Session = Depends(get_db),
) -> Any:
    try:
        saved = upsert_carrier_auto_offerings(
            session,
            company_id,
            payload.model_dump(),
            actor=actor,
        )
    except CatalogError as exc:
        return _handle_catalog_error(exc)
    return {"data": saved}


@router.post(
    "/insurance-companies/{company_id}/auto-offerings/apply-preset",
    response_model=AutoCarrierOfferingEnvelope,
)
def apply_carrier_auto_offerings_preset_endpoint(
    company_id: int = Path(..., ge=1),
    actor: models.User = Depends(_require_insurers_manage),
    session: Session = Depends(get_db),
) -> Any:
    try:
        saved = apply_carrier_auto_offerings_preset(session, company_id, actor=actor)
    except CatalogError as exc:
        return _handle_catalog_error(exc)
    return {"data": saved}
