"""Typed service layer for manual Earnings Adjustments.

Replaces the legacy Flask ``app/api/earnings_adjustments.py`` blueprint with:
- Verified JWT actor attribution (never trusts spoofable ``X-Operator``/``X-User`` headers)
- Strict ``YYYY-MM`` validation (months ``01``–``12``) and finite ``Decimal`` amounts
- Optional ``user_id`` and ``branch_id`` attribution with FK validation
- Structured ``structlog`` events and ``AuditLog`` entries on all mutations
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Session

import models
from app.extensions import db
from app.observability import get_logger
from app.utils.core.audit import create_audit_log

logger = get_logger(__name__)

_PAYMENT_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_AdjustmentModel: Any = models.EarningsAdjustment


class EarningsAdjustmentServiceError(Exception):
    """Domain error with HTTP status code."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def validate_payment_month(payment_month: str) -> str:
    cleaned = payment_month.strip()
    if not _PAYMENT_MONTH_RE.match(cleaned):
        raise EarningsAdjustmentServiceError(
            "payment_month must be a valid YYYY-MM string (e.g. '2026-03').",
            status_code=422,
        )
    return cleaned


def _validate_amount(amount: Decimal) -> Decimal:
    if not amount.is_finite():
        raise EarningsAdjustmentServiceError("amount must be a finite numeric value.", status_code=422)
    return amount.quantize(Decimal("0.01"))


def _validate_attribution(
    session: Session,
    *,
    user_id: int | None,
    branch_id: int | None,
) -> None:
    if user_id is not None and session.get(models.User, user_id) is None:
        raise EarningsAdjustmentServiceError(f"User {user_id} not found.", status_code=404)
    if branch_id is not None and session.get(models.Branch, branch_id) is None:
        raise EarningsAdjustmentServiceError(f"Branch {branch_id} not found.", status_code=404)


def serialize_adjustment(row: Any) -> dict[str, Any]:
    return {
        "id": row.id,
        "payment_month": row.payment_month,
        "amount": float(row.amount),
        "description": row.description,
        "user_id": row.user_id,
        "branch_id": row.branch_id,
        "created_by": row.created_by,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def list_adjustments(
    session: Session,
    *,
    payment_month: str | None = None,
    fiscal_year: int | None = None,
    user_id: int | None = None,
    branch_id: int | None = None,
) -> list[dict[str, Any]]:
    stmt = sa.select(models.EarningsAdjustment)
    if payment_month is not None:
        valid_month = validate_payment_month(payment_month)
        stmt = stmt.where(models.EarningsAdjustment.payment_month == valid_month)
    elif fiscal_year is not None:
        stmt = stmt.where(models.EarningsAdjustment.payment_month.like(f"{fiscal_year}-%"))

    if user_id is not None:
        stmt = stmt.where(models.EarningsAdjustment.user_id == user_id)
    if branch_id is not None:
        stmt = stmt.where(models.EarningsAdjustment.branch_id == branch_id)

    rows = (
        session.execute(
            stmt.order_by(
                models.EarningsAdjustment.payment_month.asc(),
                models.EarningsAdjustment.id.asc(),
            )
        )
        .scalars()
        .all()
    )
    return [serialize_adjustment(row) for row in rows]


def get_adjustment(session: Session, adjustment_id: int) -> dict[str, Any]:
    row = session.get(models.EarningsAdjustment, adjustment_id)
    if row is None:
        raise EarningsAdjustmentServiceError("Earnings adjustment not found.", status_code=404)
    return serialize_adjustment(row)


def create_adjustment(
    session: Session,
    *,
    actor: models.User,
    payment_month: str,
    amount: Decimal,
    description: str | None = None,
    user_id: int | None = None,
    branch_id: int | None = None,
) -> dict[str, Any]:
    valid_month = validate_payment_month(payment_month)
    valid_amount = _validate_amount(amount)
    _validate_attribution(session, user_id=user_id, branch_id=branch_id)

    clean_description = (
        description.strip()[:500] if isinstance(description, str) and description.strip() else None
    )
    actor_label = (actor.email or f"user:{actor.id}")[:200]

    row = _AdjustmentModel(
        payment_month=valid_month,
        amount=valid_amount,
        description=clean_description,
        user_id=user_id,
        branch_id=branch_id,
        created_by=actor_label,
    )
    session.add(row)
    session.flush()

    data = serialize_adjustment(row)
    create_audit_log(
        db,
        operation="create",
        entity_type="earnings_adjustment",
        entity_id=row.id,
        changes=data,
        note=f"Created earnings adjustment for {valid_month} ({valid_amount}).",
    )
    session.commit()

    logger.info(
        "commissions.earnings_adjustment.created",
        adjustment_id=row.id,
        payment_month=valid_month,
        amount=str(valid_amount),
        user_id=user_id,
        branch_id=branch_id,
        actor_id=actor.id,
    )
    return data


def update_adjustment(
    session: Session,
    *,
    actor: models.User,
    adjustment_id: int,
    updates: dict[str, Any],
) -> dict[str, Any]:
    row = session.get(models.EarningsAdjustment, adjustment_id)
    if row is None:
        raise EarningsAdjustmentServiceError("Earnings adjustment not found.", status_code=404)

    before = serialize_adjustment(row)

    new_user_id = updates.get("user_id", row.user_id)
    new_branch_id = updates.get("branch_id", row.branch_id)
    _validate_attribution(session, user_id=new_user_id, branch_id=new_branch_id)

    if "payment_month" in updates and updates["payment_month"] is not None:
        row.payment_month = validate_payment_month(str(updates["payment_month"]))
    if "amount" in updates and updates["amount"] is not None:
        row.amount = _validate_amount(Decimal(str(updates["amount"])))
    if "description" in updates:
        raw_desc = updates["description"]
        row.description = (
            raw_desc.strip()[:500] if isinstance(raw_desc, str) and raw_desc.strip() else None
        )
    if "user_id" in updates:
        row.user_id = new_user_id
    if "branch_id" in updates:
        row.branch_id = new_branch_id

    row.updated_at = datetime.now(UTC).replace(tzinfo=None)
    session.flush()

    after = serialize_adjustment(row)
    create_audit_log(
        db,
        operation="update",
        entity_type="earnings_adjustment",
        entity_id=row.id,
        changes={"before": before, "after": after},
        note=f"Updated earnings adjustment #{row.id} ({row.payment_month}).",
    )
    session.commit()

    logger.info(
        "commissions.earnings_adjustment.updated",
        adjustment_id=row.id,
        payment_month=row.payment_month,
        actor_id=actor.id,
    )
    return after


def delete_adjustment(
    session: Session,
    *,
    actor: models.User,
    adjustment_id: int,
) -> None:
    row = session.get(models.EarningsAdjustment, adjustment_id)
    if row is None:
        raise EarningsAdjustmentServiceError("Earnings adjustment not found.", status_code=404)

    snapshot = serialize_adjustment(row)
    session.delete(row)
    create_audit_log(
        db,
        operation="delete",
        entity_type="earnings_adjustment",
        entity_id=adjustment_id,
        changes={"deleted": snapshot},
        note=f"Deleted earnings adjustment #{adjustment_id} ({snapshot['payment_month']}).",
    )
    session.commit()

    logger.info(
        "commissions.earnings_adjustment.deleted",
        adjustment_id=adjustment_id,
        payment_month=snapshot["payment_month"],
        actor_id=actor.id,
    )
