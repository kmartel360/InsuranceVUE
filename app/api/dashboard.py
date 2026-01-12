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
    Get dashboard statistics by month.
    
    Query params:
    - month: YYYY-MM format (optional, defaults to current month)
    
    Returns:
    - newbusinesscommission: Total commission from NBS events
    - newbusinesspremium: Total premium from NBS events
    - renewalcommission: Total commission from RWL events
    - renewalpremium: Total premium from RWL events
    - totalpremium: Total of all premiums
    - totalcommission: Total of all commissions
    """
    month_str = request.args.get('month')
    
    if month_str:
        try:
            year, month = map(int, month_str.split('-'))
        except ValueError:
            return jsonify({'error': 'Invalid month format. Use YYYY-MM'}), 400
    else:
        # Default to current month
        today = date.today()
        year = today.year
        month = today.month
        month_str = f"{year:04d}-{month:02d}"
    
    try:
        # Query PolicyEvent table for the specified month
        # Filter by statement_month year and month
        events = models.PolicyEvent.query.filter(
            extract('year', models.PolicyEvent.statement_month) == year,
            extract('month', models.PolicyEvent.statement_month) == month
        ).all()
        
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
        
        return jsonify({
            'month': month_str,
            'newbusinesspremium': float(nbs_premium),
            'newbusinesscommission': float(nbs_commission),
            'renewalpremium': float(rwl_premium),
            'renewalcommission': float(rwl_commission),
            'totalpremium': float(total_premium),
            'totalcommission': float(total_commission)
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
