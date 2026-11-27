"""Read-only manual adjustment totals, keyed by expected payment month."""

from sqlalchemy import func, select

import models
from app.extensions import db


def adjustment_totals(payment_months):
    rows = db.session.execute(
        select(
            models.EarningsAdjustment.payment_month,
            func.sum(models.EarningsAdjustment.amount),
        )
        .where(models.EarningsAdjustment.payment_month.in_(payment_months))
        .group_by(models.EarningsAdjustment.payment_month)
    ).all()
    return dict(rows)
