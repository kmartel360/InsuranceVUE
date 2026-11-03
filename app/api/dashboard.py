"""
Dashboard statistics API endpoints
"""
from flask import Blueprint, request, jsonify
from sqlalchemy import func, extract
from datetime import datetime, date
from decimal import Decimal
import models
from app.extensions import db
from app.auth import get_current_user
from .utils import apply_account_visibility
from . import api_bp
from dateutil.relativedelta import relativedelta
from app.services.earnings_reporting import adjustment_totals


@api_bp.route('/dashboard/stats', methods=['GET'])
def get_dashboard_stats():
    """
    Get dashboard statistics by month, year, or multiple months at once.

    Transaction totals use the same filtering as /analytics/earnings:
    - Joins PolicyTransaction → Policy to get is_renewal
    - Excludes NRW and LAP transaction types
    - Excludes events with actual_commission == 0
    - NBS events → new business; RWL events → renewal;
      all other types (PCH, REI, XLC …) classified by policy.is_renewal

    Query params:
    - month: YYYY-MM format (statement month, not payment month)
    - months: Comma-separated list of YYYY-MM statement months (batch query)
    - year: YYYY format (sums all statement months in the year)

    adjustment and adjustedcommission include manual adjustments in the
    corresponding expected payment months; totalcommission remains transactions.
    """
    month_str = request.args.get('month')
    months_str = request.args.get('months')
    year_str = request.args.get('year')

    # ── shared base query ─────────────────────────────────────────────────────
    def _base_query():
        return (
            db.session.query(
                models.PolicyTransaction.transaction_type,
                models.PolicyTransaction.statement_month,
                models.PolicyTransaction.premium,
                models.PolicyTransaction.actual_commission,
                models.PolicyTerm.term_type,
            )
            .join(models.PolicyTerm, models.PolicyTransaction.policy_id == models.PolicyTerm.id)
            .filter(
                models.PolicyTransaction.deleted_at.is_(None),
                models.PolicyTerm.issued_at.isnot(None),
                models.PolicyTransaction.transaction_type.notin_(['NRW', 'LAP']),
            )
        )

    try:
        if months_str:
            statement_months = [date.fromisoformat(f"{m.strip()}-01") for m in months_str.split(',')]
        elif month_str:
            statement_months = [date.fromisoformat(f"{month_str}-01")]
        elif year_str:
            statement_months = [date(int(year_str), m, 1) for m in range(1, 13)]
        else:
            statement_months = [date.today().replace(day=1)]
        payment_months = [
            (month + relativedelta(months=1)).strftime('%Y-%m')
            for month in statement_months
        ]
    except (ValueError, OverflowError):
        return jsonify({'error': 'Invalid period. Use YYYY-MM for months or YYYY for year'}), 400

    def _with_adjustments(rows, period, amount):
        stats = calculate_stats_from_rows(rows)
        stats['period'] = period
        stats['adjustment'] = float(amount)
        stats['adjustedcommission'] = float(
            Decimal(str(stats['totalcommission'])) + amount
        )
        return stats

    try:
        adjustments = adjustment_totals(payment_months)
        if months_str:
            result = {}
            for month, payment in zip(statement_months, payment_months):
                period = month.strftime('%Y-%m')
                rows = _base_query().filter(
                    models.PolicyTransaction.statement_month.like(f"{period}%")
                ).all()
                result[period] = _with_adjustments(
                    rows, period, adjustments.get(payment, Decimal('0')),
                )
            return jsonify(result)
        q = _base_query()
        period = f"year-{year_str}" if year_str and not month_str else statement_months[0].strftime('%Y-%m')
        prefix = f"{year_str}-" if year_str and not month_str else period
        rows = q.filter(models.PolicyTransaction.statement_month.like(f"{prefix}%")).all()
        return jsonify(_with_adjustments(
            rows, period, sum(adjustments.values(), Decimal('0')),
        ))
    except Exception:
        import logging
        logging.getLogger(__name__).exception('dashboard stats failed')
        return jsonify({'error': 'An unexpected error occurred'}), 500


def calculate_stats_from_rows(rows):
    """
    Calculate NBS/RWL premium+commission stats from query rows.

    Matches /analytics/earnings logic exactly:
    - Skip zero-commission events
    - NBS tx → new business; RWL tx → renewal;
      everything else classified by policy.term_type ('RWL' → renewal, else new business)
    - Premium only tracked for NBS/RWL (inception events), not PCH/REI adjustments
    """
    nbs_premium    = Decimal('0')
    nbs_commission = Decimal('0')
    rwl_premium    = Decimal('0')
    rwl_commission = Decimal('0')

    for row in rows:
        commission = Decimal(str(row.actual_commission or 0))
        if commission == 0:
            continue  # skip uncalculated events (matches earnings)

        premium  = Decimal(str(row.premium or 0))
        tx_type  = (row.transaction_type or '').upper()
        is_renew = (row.term_type or 'NBS').upper() == 'RWL'

        if tx_type == 'NBS':
            nbs_premium    += premium
            nbs_commission += commission
        elif tx_type in ('RWL', 'RENEWAL'):
            rwl_premium    += premium
            rwl_commission += commission
        else:
            # PCH, REI, XLC, END, etc. — classify by policy.term_type
            if is_renew:
                rwl_commission += commission
            else:
                nbs_commission += commission
            # Do NOT add to premium — adjustment amounts aren't inception premiums

    total_premium    = nbs_premium + rwl_premium
    total_commission = nbs_commission + rwl_commission

    return {
        'newbusinesspremium':    float(nbs_premium),
        'newbusinesscommission': float(nbs_commission),
        'renewalpremium':        float(rwl_premium),
        'renewalcommission':     float(rwl_commission),
        'totalpremium':          float(total_premium),
        'totalcommission':       float(total_commission),
    }


# Keep old name as alias so any other callers don't break
calculate_stats_from_events = calculate_stats_from_rows


@api_bp.route('/dashboard/card-stats', methods=['GET'])
def get_card_stats():
    """
    Get statistics for dashboard stat cards.

    Returns:
    - totalClients: Total number of clients
    - activeClients: Number of active clients
    - totalPolicies: Total number of policies
    - activePolicies: Number of active policies
    - openActivities: Number of open activities
    - overdueFollowups: Open activities with a past follow_up_date
    """
    from datetime import date
    try:
        # Client counts
        total_clients = apply_account_visibility(db.session.query(models.Account), get_current_user()).count()
        active_clients = apply_account_visibility(db.session.query(models.Account), get_current_user()).filter_by(active=True).count()

        # Policy counts
        total_policies = db.session.query(models.PolicyTerm).count()
        active_policies = db.session.query(models.PolicyTerm).filter_by(is_active=True).count()

        # Activity counts
        open_activities = db.session.query(models.ClientActivity).filter_by(status='open').count()
        overdue_followups = db.session.query(models.ClientActivity).filter(
            models.ClientActivity.status == 'open',
            models.ClientActivity.follow_up_date < date.today()
        ).count()

        return jsonify({
            'totalClients': total_clients,
            'activeClients': active_clients,
            'totalPolicies': total_policies,
            'activePolicies': active_policies,
            'openActivities': open_activities,
            'overdueFollowups': overdue_followups,
        })

    except Exception as e:
        import logging as _log
        _log.getLogger(__name__).exception('card-stats failed')
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/dashboard/cross-sell-opportunities', methods=['GET'])
def get_cross_sell_opportunities():
    """
    Get clients with only 1 policy (cross-sell opportunities).
    Efficiently queries by joining clients and policies.
    
    Returns list of clients with exactly 1 active policy.
    """
    try:
        # Use a subquery to count policies per client
        policy_counts = (
            db.session.query(
                models.PolicyTerm.client_customer_code,
                func.count(models.PolicyTerm.id).label('policy_count')
            )
            .filter(models.PolicyTerm.is_active == True)
            .group_by(models.PolicyTerm.client_customer_code)
            .having(func.count(models.PolicyTerm.id) == 1)
            .subquery()
        )
        
        # Join with clients to get full client details
        clients = (
            apply_account_visibility(db.session.query(models.Account), get_current_user())
            .join(policy_counts, models.Account.customer_code == policy_counts.c.client_customer_code)
            .limit(10)
            .all()
        )
        
        result = []
        for client in clients:
            result.append({
                'customer_code': client.customer_code,
                'name': client.name,
                'email': client.primary_email,
                'phone': client.primary_phone,
                'province': client.province,
                'policyCount': 1
            })
        
        return jsonify(result)
        
    except Exception as e:
        import traceback
        logger.exception('An error occurred')
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/dashboard/vip-clients', methods=['GET'])
def get_vip_clients():
    """
    Get clients with over $15,000 in total premium.
    Efficiently aggregates premiums using SQL.
    
    Returns list of VIP clients with their total premium.
    """
    try:
        # Aggregate premiums by client_customer_code, filter for over $15,000
        # Use latest_premium if available, fallback to premium
        vip_clients = (
            db.session.query(
                models.PolicyTerm.client_customer_code,
                func.sum(func.coalesce(models.PolicyTerm.latest_premium, models.PolicyTerm.premium)).label('total_premium')
            )
            .filter(
                models.PolicyTerm.is_active == True
            )
            .group_by(models.PolicyTerm.client_customer_code)
            .having(func.sum(func.coalesce(models.PolicyTerm.latest_premium, models.PolicyTerm.premium)) > 15000)
            .order_by(func.sum(func.coalesce(models.PolicyTerm.latest_premium, models.PolicyTerm.premium)).desc())
            .all()
        )
        
        result = []
        for client_customer_code, premium in vip_clients:
            # Get client details
            client = apply_account_visibility(
                models.Account.query.filter_by(customer_code=client_customer_code), get_current_user()
            ).first()
            if client:
                result.append({
                    'customer_code': client.customer_code,
                    'name': client.name,
                    'email': client.primary_email,
                    'phone': client.primary_phone,
                    'province': client.province,
                    'totalPremium': float(premium) if premium else 0
                })
        
        return jsonify(result)
        
    except Exception as e:
        import traceback
        logger.exception('An error occurred')
        return jsonify({'error': 'An unexpected error occurred'}), 500
