"""FastAPI router for rewrite earnings, dashboard, and Book of Business reporting."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

import models
from app.extensions import db
from app.fastapi_deps import get_db, require_permission
from app.routers.base import create_router
from app.schemas.policy_rewrite_analytics import (
    RewriteBookOfBusinessEnvelope,
    RewriteBookOfBusinessPdfQuerySchema,
    RewriteBookOfBusinessQuerySchema,
    RewriteCommissionTrendEnvelope,
    RewriteCommissionTrendQuerySchema,
    RewriteDashboardStatsEnvelope,
    RewriteDashboardStatsQuerySchema,
    RewriteDashboardSummaryEnvelope,
    RewriteEarningsEnvelope,
    RewriteEarningsMonthDetailEnvelope,
    RewriteEarningsMonthQuerySchema,
    RewriteEarningsQuerySchema,
    RewritePolicyCountsEnvelope,
    RewriteReconcileSchema,
    RewriteReconciliationEnvelope,
)
from app.services.policy import rewrite_analytics as reporting
from app.services.policy import rewrite_dashboard_service as dashboard_service
from app.utils.core.audit import create_audit_log

router = create_router(
    prefix="/api/policy-rewrite/analytics",
    tags=["Policy Rewrite Analytics"],
)


def _error_detail(message: str, *, label: str = "Rewrite analytics request failed") -> dict[str, Any]:
    return {"success": False, "error": label, "message": message}


@router.get("/earnings", response_model=RewriteEarningsEnvelope)
def get_rewrite_earnings(
    query: Annotated[RewriteEarningsQuerySchema, Query()],
    user: models.User = Depends(require_permission("commissions.read")),
    _session: Session = Depends(get_db),
) -> dict[str, Any]:
    report = reporting.earnings(user.id, query.fiscal_year)
    return {"success": True, "data": report}


@router.get("/earnings/month-details", response_model=RewriteEarningsMonthDetailEnvelope)
def get_rewrite_earnings_month_detail(
    query: Annotated[RewriteEarningsMonthQuerySchema, Query()],
    user: models.User = Depends(require_permission("commissions.read")),
    _session: Session = Depends(get_db),
) -> dict[str, Any]:
    report = reporting.earnings_month_detail(user.id, query.month)
    return {"success": True, "data": report}


@router.get(
    "/earnings/statement-pdf",
    responses={200: {"content": {"application/pdf": {}}}},
)
def get_rewrite_earnings_statement_pdf(
    query: Annotated[RewriteEarningsMonthQuerySchema, Query()],
    user: models.User = Depends(require_permission("commissions.read")),
    _session: Session = Depends(get_db),
) -> Response:
    from app.services.policy.commission_statement_report import (
        build_commission_statement_data,
        render_commission_statement_pdf,
    )

    statement_data = build_commission_statement_data(user.id, query.month)
    pdf_stream, filename = render_commission_statement_pdf(statement_data)
    return Response(
        content=pdf_stream.getvalue(),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Access-Control-Expose-Headers": "Content-Disposition",
        },
    )


@router.get("/book-of-business", response_model=RewriteBookOfBusinessEnvelope)
def get_rewrite_book_of_business(
    query: Annotated[RewriteBookOfBusinessQuerySchema, Query()],
    user: models.User = Depends(require_permission("analytics.read")),
    _session: Session = Depends(get_db),
) -> dict[str, Any]:
    report = reporting.book_of_business(user.id, active_only=query.active_only)
    return {"success": True, "data": report}


@router.get(
    "/book-of-business/pdf",
    responses={200: {"content": {"application/pdf": {}}}},
)
def get_rewrite_book_of_business_pdf(
    query: Annotated[RewriteBookOfBusinessPdfQuerySchema, Query()],
    user: models.User = Depends(require_permission("analytics.read")),
    _session: Session = Depends(get_db),
) -> Response:
    from app.services.policy.book_of_business_report import (
        build_book_of_business_report_data,
        render_book_of_business_pdf,
    )

    report_data = build_book_of_business_report_data(
        user.id,
        active_only=query.active_only,
        segment=query.segment,
    )
    pdf_stream, filename = render_book_of_business_pdf(report_data)
    return Response(
        content=pdf_stream.getvalue(),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Access-Control-Expose-Headers": "Content-Disposition",
        },
    )


@router.patch(
    "/earnings/transactions/{ledger}/{transaction_id}/reconcile",
    response_model=RewriteReconciliationEnvelope,
)
def set_rewrite_transaction_reconciled(
    ledger: str,
    transaction_id: int,
    payload: RewriteReconcileSchema,
    user: models.User = Depends(require_permission("commissions.read")),
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    if ledger not in reporting.LEDGERS:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=_error_detail("Transaction not found.", label="Not found"),
        )
    try:
        transaction, before = reporting.set_reconciled(
            user.id, ledger, transaction_id, payload.reconciled, user.id,
        )
    except reporting.RewriteReconciliationError as err:
        session.rollback()
        raise HTTPException(
            status_code=err.status_code,
            detail=_error_detail(str(err)),
        ) from err
    after = reporting.reconciliation_state(transaction)
    create_audit_log(
        db,
        operation="update",
        entity_type=f"policy_rewrite_{ledger}_transaction",
        entity_id=transaction.id,
        changes={"action": "reconcile", "before": before, "after": after},
        note="Rewrite earnings reconciliation checkmark.",
    )
    session.commit()
    return {"success": True, "data": {"id": transaction.id, "ledger": ledger, **after}}


@router.get("/dashboard/stats", response_model=RewriteDashboardStatsEnvelope)
def get_rewrite_dashboard_stats(
    query: Annotated[RewriteDashboardStatsQuerySchema, Query()],
    user: models.User = Depends(require_permission("analytics.read")),
    _session: Session = Depends(get_db),
) -> dict[str, Any]:
    stats = reporting.dashboard_month_stats(user.id, query.months)
    return {"success": True, "data": stats}


@router.get("/dashboard/policy-counts", response_model=RewritePolicyCountsEnvelope)
def get_rewrite_policy_counts(
    user: models.User = Depends(require_permission("analytics.read")),
    _session: Session = Depends(get_db),
) -> dict[str, Any]:
    return {"success": True, "data": reporting.policy_counts(user.id)}


@router.get("/dashboard/summary", response_model=RewriteDashboardSummaryEnvelope)
def get_rewrite_dashboard_summary(
    user: models.User = Depends(require_permission("analytics.read")),
    _session: Session = Depends(get_db),
) -> dict[str, Any]:
    return {"success": True, "data": dashboard_service.dashboard_summary(user)}


@router.get("/commission-trend", response_model=RewriteCommissionTrendEnvelope)
def get_rewrite_commission_trend(
    query: Annotated[RewriteCommissionTrendQuerySchema, Query()],
    user: models.User = Depends(require_permission("commissions.read")),
    _session: Session = Depends(get_db),
) -> dict[str, Any]:
    return {"success": True, "data": reporting.commission_trend(user.id, query.months)}
