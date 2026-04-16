"""
Dashboard statistics API endpoints
"""
from flask import Blueprint, request, jsonify
from sqlalchemy import func, extract
from datetime import datetime, date
from decimal import Decimal
import models
from app.extensions import db
from . import api_bp


@api_bp.route('/dashboard/stats', methods=['GET'])
def get_dashboard_stats():
    """
    Get dashboard statistics by month, year, or multiple months at once.
    
    Query params:
    - month: YYYY-MM format (optional, defaults to current month)
    - months: Comma-separated list of months in YYYY-MM format (for batch queries)
    - year: YYYY format (optional, sums all months in the year)
    
    Note: If both month and year are provided, month takes precedence.
    If months is provided, returns an object with month keys.
    
    Returns:
    - newbusinesscommission: Total commission from NBS events
    - newbusinesspremium: Total premium from NBS events
    - renewalcommission: Total commission from RWL events
    - renewalpremium: Total premium from RWL events
    - totalpremium: Total of all premiums
    - totalcommission: Total of all commissions
    """
    month_str = request.args.get('month')
    months_str = request.args.get('months')  # New: batch query
    year_str = request.args.get('year')
    
    # Handle batch query for multiple months
    if months_str:
        try:
            month_list = [m.strip() for m in months_str.split(',')]
            result = {}
            
            for month in month_list:
                try:
                    year, mon = map(int, month.split('-'))
                    events = (
                        db.session.query(models.PolicyEvent)
                        .join(models.Policy, models.PolicyEvent.policy_id == models.Policy.id)
                        .filter(
                            models.PolicyEvent.statement_month == month,
                            models.PolicyEvent.deleted_at.is_(None),
                            models.Policy.issued_at.isnot(None),
                        )
                        .all()
                    )
                    
                    # Calculate stats for this month
                    stats = calculate_stats_from_events(events)
                    stats['period'] = month
                    result[month] = stats
                except (ValueError, Exception) as e:
                    # Skip invalid months
                    result[month] = None
            
            return jsonify(result)
        except Exception as e:
            return jsonify({'error': 'Invalid months format. Use comma-separated YYYY-MM'}), 400
    
    if month_str:
        # Month query
        try:
            year, month = map(int, month_str.split('-'))
        except ValueError:
            return jsonify({'error': 'Invalid month format. Use YYYY-MM'}), 400
    elif year_str:
        # Year query - we'll sum all 12 months
        try:
            year = int(year_str)
        except ValueError:
            return jsonify({'error': 'Invalid year format. Use YYYY'}), 400
        month_str = None  # Signal to query all months in the year
    else:
        # Default to current month
        today = date.today()
        year = today.year
        month = today.month
        month_str = f"{year:04d}-{month:02d}"
    
    try:
        # Query PolicyEvent table — exclude deleted events and unissued policies
        base_q = (
            db.session.query(models.PolicyEvent)
            .join(models.Policy, models.PolicyEvent.policy_id == models.Policy.id)
            .filter(
                models.PolicyEvent.deleted_at.is_(None),
                models.Policy.issued_at.isnot(None),
            )
        )
        if month_str:
            # Single month query
            events = base_q.filter(
                models.PolicyEvent.statement_month == month_str
            ).all()
        else:
            # Year query - get all months in the year
            events = base_q.filter(
                models.PolicyEvent.statement_month.like(f"{year}-%")
            ).all()
        
        # Calculate stats
        stats = calculate_stats_from_events(events)
        stats['period'] = month_str if month_str else f"year-{year}"
        
        return jsonify(stats)
        
    except Exception as e:
        return jsonify({'error': 'An unexpected error occurred'}), 500


def calculate_stats_from_events(events):
    """Helper function to calculate stats from a list of policy events."""
    # Initialize counters
    nbs_premium = Decimal('0')
    nbs_commission = Decimal('0')
    rwl_premium = Decimal('0')
    rwl_commission = Decimal('0')
    
    # Sum up premiums and commissions by transaction type
    for event in events:
        premium = Decimal(str(event.premium or 0))
        commission = Decimal(str(event.actual_commission or 0))
        
        if event.transaction_type == 'NBS':
            nbs_premium += premium
            nbs_commission += commission
        elif event.transaction_type == 'RWL':
            rwl_premium += premium
            rwl_commission += commission
    
    # Calculate totals
    total_premium = nbs_premium + rwl_premium
    total_commission = nbs_commission + rwl_commission
    
    return {
        'newbusinesspremium': float(nbs_premium),
        'newbusinesscommission': float(nbs_commission),
        'renewalpremium': float(rwl_premium),
        'renewalcommission': float(rwl_commission),
        'totalpremium': float(total_premium),
        'totalcommission': float(total_commission)
    }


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
        total_clients = db.session.query(models.Client).count()
        active_clients = db.session.query(models.Client).filter_by(active=True).count()

        # Policy counts
        total_policies = db.session.query(models.Policy).count()
        active_policies = db.session.query(models.Policy).filter_by(is_active=True).count()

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
                models.Policy.client_customer_code,
                func.count(models.Policy.id).label('policy_count')
            )
            .filter(models.Policy.is_active == True)
            .group_by(models.Policy.client_customer_code)
            .having(func.count(models.Policy.id) == 1)
            .subquery()
        )
        
        # Join with clients to get full client details
        clients = (
            db.session.query(models.Client)
            .join(policy_counts, models.Client.customer_code == policy_counts.c.client_customer_code)
            .limit(10)
            .all()
        )
        
        result = []
        for client in clients:
            result.append({
                'customer_code': client.customer_code,
                'name': client.name,
                'email': client.email,
                'phone': client.phone,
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
                models.Policy.client_customer_code,
                func.sum(func.coalesce(models.Policy.latest_premium, models.Policy.premium)).label('total_premium')
            )
            .filter(
                models.Policy.is_active == True
            )
            .group_by(models.Policy.client_customer_code)
            .having(func.sum(func.coalesce(models.Policy.latest_premium, models.Policy.premium)) > 15000)
            .order_by(func.sum(func.coalesce(models.Policy.latest_premium, models.Policy.premium)).desc())
            .all()
        )
        
        result = []
        for client_customer_code, premium in vip_clients:
            # Get client details
            client = models.Client.query.filter_by(customer_code=client_customer_code).first()
            if client:
                result.append({
                    'customer_code': client.customer_code,
                    'name': client.name,
                    'email': client.email,
                    'phone': client.phone,
                    'province': client.province,
                    'totalPremium': float(premium) if premium else 0
                })
        
        return jsonify(result)
        
    except Exception as e:
        import traceback
        logger.exception('An error occurred')
        return jsonify({'error': 'An unexpected error occurred'}), 500
