"""
User Performance Service
========================
Commission summaries and monthly target-vs-actual calculations for agents.

Both methods are read-only (no DB writes). Routes stay thin — they resolve
the user, call one method here, and return the result.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from app.extensions import db
from models import User, CommissionAllocation, PolicyTransaction


class UserPerformanceService:

    @staticmethod
    def commission_summary(user_id: int, period: Optional[str] = None, year: Optional[int] = None) -> dict:
        """Aggregate commission data for a user over a period or full year.

        Args:
            user_id: PK of the :class:`~models.User`.
            period:  Optional ``YYYY-MM`` string. Defaults to the current month.
            year:    Optional integer year. When provided, overrides ``period``
                     and returns a full-year aggregate.

        Returns:
            Dict with keys ``period``, ``summary``, ``monthly_target`` (or None).

        Raises:
            LookupError: If the user is not found.
        """
        user = User.query.get(user_id)
        if not user:
            raise LookupError(f'User {user_id} not found')

        if year:
            period_filter = f'{year}-%'
            period_display = str(year)
        elif period:
            period_filter = period
            period_display = period
        else:
            period_filter = datetime.now().strftime('%Y-%m')
            period_display = period_filter

        def _agent_allocs_for_period(uid: int, pf: str):
            """Return agent CommissionAllocation rows for a user filtered by statement_month."""
            q = (
                db.session.query(CommissionAllocation, PolicyTransaction)
                .join(PolicyTransaction, PolicyTransaction.id == CommissionAllocation.transaction_id)
                .filter(
                    CommissionAllocation.recipient_type == 'agent',
                    CommissionAllocation.recipient_id == uid,
                    PolicyTransaction.statement_month.like(pf),
                )
            )
            return q.all()

        rows = _agent_allocs_for_period(user_id, period_filter)

        total_policies = len(rows)
        total_premium = sum(tx.premium or Decimal('0') for _, tx in rows)
        agent_share = sum(alloc.amount for alloc, _ in rows)

        by_transaction_type: dict = {}
        for _, tx in rows:
            if tx.transaction_type:
                t = tx.transaction_type
                by_transaction_type[t] = by_transaction_type.get(t, 0) + 1

        ytd_total = 0.0
        ytd_policies = 0
        if not year:
            current_year = datetime.now().year if not period else int(period.split('-')[0])
            ytd_rows = _agent_allocs_for_period(user_id, f'{current_year}-%')
            ytd_total = float(sum(a.amount for a, _ in ytd_rows))
            ytd_policies = len(ytd_rows)

        summary = {
            'total_policies': total_policies,
            'by_transaction_type': by_transaction_type,
            'total_premium': float(total_premium),
            'total_commission_earned': float(sum(tx.gross_commission or Decimal('0') for _, tx in rows)),
            'agent_share': float(agent_share),
            'average_commission_per_policy': (
                float(agent_share / total_policies) if total_policies > 0 else 0
            ),
            'ytd_total': ytd_total,
            'ytd_policies': ytd_policies,
        }

        monthly_target = None
        if user.monthly_target_policies or user.monthly_target_revenue:
            ach_policies = (
                (total_policies / user.monthly_target_policies * 100)
                if user.monthly_target_policies else None
            )
            ach_revenue = (
                (float(total_premium) / float(user.monthly_target_revenue) * 100)
                if user.monthly_target_revenue else None
            )
            monthly_target = {
                'target_policies': user.monthly_target_policies,
                'target_revenue': float(user.monthly_target_revenue) if user.monthly_target_revenue else None,
                'achievement_policies': round(ach_policies, 1) if ach_policies is not None else None,
                'achievement_revenue': round(ach_revenue, 1) if ach_revenue is not None else None,
            }

        return {
            'period': period_display,
            'summary': summary,
            'monthly_target': monthly_target,
        }

    @staticmethod
    def monthly_targets(user_id: int, year: Optional[int] = None) -> dict:
        """12-month performance vs targets for a user.

        Args:
            user_id: PK of the :class:`~models.User`.
            year:    Year to report on. Defaults to the current year.

        Returns:
            Dict with keys ``year``, ``targets``, ``performance`` (by month
            abbreviation), ``ytd_summary``.

        Raises:
            LookupError: If the user is not found.
        """
        user = User.query.get(user_id)
        if not user:
            raise LookupError(f'User {user_id} not found')

        year = year or datetime.now().year

        performance: dict = {}
        ytd_policies = 0
        ytd_revenue = Decimal('0')

        for month in range(1, 13):
            period = f'{year}-{month:02d}'
            month_rows = (
                db.session.query(CommissionAllocation, PolicyTransaction)
                .join(PolicyTransaction, PolicyTransaction.id == CommissionAllocation.transaction_id)
                .filter(
                    CommissionAllocation.recipient_type == 'agent',
                    CommissionAllocation.recipient_id == user_id,
                    PolicyTransaction.statement_month == period,
                )
                .all()
            )

            month_policies = len(month_rows)
            month_revenue = sum(tx.premium or Decimal('0') for _, tx in month_rows)
            ytd_policies += month_policies
            ytd_revenue += month_revenue

            month_name = datetime(year, month, 1).strftime('%b')
            performance[month_name] = {
                'policies': month_policies,
                'revenue': float(month_revenue),
                'target_policies': user.monthly_target_policies,
                'target_revenue': float(user.monthly_target_revenue) if user.monthly_target_revenue else None,
                'achievement_policies': (
                    (month_policies / user.monthly_target_policies * 100)
                    if user.monthly_target_policies else None
                ),
                'achievement_revenue': (
                    (float(month_revenue) / float(user.monthly_target_revenue) * 100)
                    if user.monthly_target_revenue else None
                ),
            }

        months_passed = datetime.now().month if year == datetime.now().year else 12
        target_policies_ytd = (user.monthly_target_policies or 0) * months_passed
        target_revenue_ytd = (user.monthly_target_revenue or Decimal('0')) * months_passed

        ytd_summary = {
            'total_policies': ytd_policies,
            'total_revenue': float(ytd_revenue),
            'target_policies': target_policies_ytd,
            'target_revenue': float(target_revenue_ytd),
            'achievement_policies': (
                (ytd_policies / target_policies_ytd * 100) if target_policies_ytd > 0 else None
            ),
            'achievement_revenue': (
                (float(ytd_revenue) / float(target_revenue_ytd) * 100)
                if target_revenue_ytd > 0 else None
            ),
        }

        return {
            'year': year,
            'targets': {
                'monthly_target_policies': user.monthly_target_policies,
                'monthly_target_revenue': (
                    float(user.monthly_target_revenue) if user.monthly_target_revenue else None
                ),
            },
            'performance': performance,
            'ytd_summary': ytd_summary,
        }
