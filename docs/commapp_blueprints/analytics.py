"""Analytics and statistics endpoints for business intelligence."""
from flask import Blueprint, request, jsonify
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
from models import db, Client, Term, PolicyEvent, LineOfBusiness
from sqlalchemy import func, extract
from decimal import Decimal


def create_analytics_blueprint():
    """Create and configure the analytics blueprint."""
    bp = Blueprint('analytics', __name__, url_prefix='/api/analytics')
    
    @bp.route('/timeline', methods=['GET'])
    def timeline():
        """Get time-series data for premiums and commissions.
        
        Query Parameters:
            start (str): Start date in YYYY-MM format (required)
            end (str): End date in YYYY-MM format (required)
            period (str): Aggregation period: monthly, quarterly, yearly (default: monthly)
            metric (str): Metric to return: premium, commission, both (default: both)
        
        Returns:
            JSON with time-series data points
        
        Example:
            GET /api/analytics/timeline?start=2025-01&end=2025-12&period=monthly
        """
        # Parse parameters
        start_str = request.args.get('start')
        end_str = request.args.get('end')
        period = request.args.get('period', 'monthly').lower()
        metric = request.args.get('metric', 'both').lower()
        
        if not start_str or not end_str:
            return jsonify({"error": "Missing required parameters: start and end"}), 400
        
        # Parse dates
        try:
            start_date = datetime.strptime(start_str, '%Y-%m').date()
            end_date = datetime.strptime(end_str, '%Y-%m').date()
        except ValueError:
            return jsonify({"error": "Invalid date format. Use YYYY-MM"}), 400
        
        if period not in ('monthly', 'quarterly', 'yearly'):
            return jsonify({"error": "Invalid period. Use: monthly, quarterly, or yearly"}), 400
        
        # Generate time series
        if period == 'monthly':
            data_points = _generate_monthly_timeline(start_date, end_date, metric)
        elif period == 'quarterly':
            data_points = _generate_quarterly_timeline(start_date, end_date, metric)
        else:  # yearly
            data_points = _generate_yearly_timeline(start_date, end_date, metric)
        
        return jsonify({
            "start": start_str,
            "end": end_str,
            "period": period,
            "metric": metric,
            "data": data_points,
            "summary": _calculate_summary(data_points, metric)
        })
    
    @bp.route('/commissions', methods=['GET'])
    def commission_breakdown():
        """Get commission breakdown by various dimensions.
        
        Query Parameters:
            year (int): Year to analyze (default: current year)
            group_by (str): Grouping dimension: lob, client, month, insurer (default: lob)
            sort (str): Sort field (default: commission_desc)
            limit (int): Maximum results (default: 50, max: 500)
        
        Returns:
            JSON with commission breakdown
        
        Example:
            GET /api/analytics/commissions?year=2025&group_by=lob
        """
        # Parse parameters
        year = request.args.get('year', datetime.now().year, type=int)
        group_by = request.args.get('group_by', 'lob').lower()
        sort_field = request.args.get('sort', 'commission_desc')
        limit = min(int(request.args.get('limit', 50)), 500)
        
        if group_by not in ('lob', 'client', 'month', 'insurer'):
            return jsonify({"error": "Invalid group_by. Use: lob, client, month, or insurer"}), 400
        
        # Get breakdown data
        if group_by == 'lob':
            breakdown = _commission_by_lob(year, limit)
        elif group_by == 'client':
            breakdown = _commission_by_client(year, limit)
        elif group_by == 'month':
            breakdown = _commission_by_month(year)
        else:  # insurer
            breakdown = _commission_by_insurer(year, limit)
        
        # Calculate totals
        total_premium = sum(item.get('total_premium', 0) for item in breakdown)
        total_commission = sum(item.get('total_commission', 0) for item in breakdown)
        
        return jsonify({
            "year": year,
            "group_by": group_by,
            "data": breakdown,
            "summary": {
                "total_premium": round(total_premium, 2),
                "total_commission": round(total_commission, 2),
                "average_rate": round(total_commission / total_premium * 100, 2) if total_premium > 0 else 0,
                "count": len(breakdown)
            }
        })
    
    @bp.route('/revenue-forecast', methods=['GET'])
    def revenue_forecast():
        """Get revenue forecast based on active policies and renewals.
        
        Query Parameters:
            months (int): Number of months to forecast (default: 12, max: 36)
        
        Returns:
            JSON with monthly revenue projections
        """
        months = min(int(request.args.get('months', 12)), 36)
        
        # Get active terms
        active_terms = Term.query.filter_by(is_active=True).all()
        
        # Project renewals
        projections = []
        today = date.today()
        
        for i in range(months):
            projection_date = today + relativedelta(months=i)
            month_start = projection_date.replace(day=1)
            month_end = (month_start + relativedelta(months=1)) - relativedelta(days=1)
            
            # Find terms expiring this month (potential renewals)
            expiring = [
                t for t in active_terms
                if t.expiry_date and month_start <= t.expiry_date <= month_end
            ]
            
            projected_premium = sum(float(t.premium or 0) for t in expiring)
            projected_commission = sum(
                float(t.premium or 0) * float(t.commission_rate or 0) * 0.65
                for t in expiring
            )
            
            projections.append({
                "month": projection_date.strftime('%Y-%m'),
                "expiring_policies": len(expiring),
                "projected_premium": round(projected_premium, 2),
                "projected_commission": round(projected_commission, 2)
            })
        
        return jsonify({
            "forecast_months": months,
            "base_date": today.isoformat(),
            "projections": projections,
            "summary": {
                "total_projected_premium": round(sum(p['projected_premium'] for p in projections), 2),
                "total_projected_commission": round(sum(p['projected_commission'] for p in projections), 2)
            }
        })
    
    return bp


def _generate_monthly_timeline(start_date: date, end_date: date, metric: str) -> list:
    """Generate monthly time-series data."""
    data_points = []
    current = start_date
    
    while current <= end_date:
        month_start = current.replace(day=1)
        month_end = (month_start + relativedelta(months=1)) - relativedelta(days=1)
        
        # Query terms for this month
        terms = Term.query.filter(
            Term.start_date >= month_start,
            Term.start_date <= month_end
        ).all()
        
        premium = sum(float(t.premium or 0) for t in terms)
        commission = sum(float(t.premium or 0) * float(t.commission_rate or 0) * 0.65 for t in terms)
        
        data_point = {
            "period": current.strftime('%Y-%m'),
            "policy_count": len(terms)
        }
        
        if metric in ('premium', 'both'):
            data_point['premium'] = round(premium, 2)
        if metric in ('commission', 'both'):
            data_point['commission'] = round(commission, 2)
        
        data_points.append(data_point)
        current = (current + relativedelta(months=1)).replace(day=1)
    
    return data_points


def _generate_quarterly_timeline(start_date: date, end_date: date, metric: str) -> list:
    """Generate quarterly time-series data."""
    data_points = []
    
    # Align to quarter start
    quarter_start_month = ((start_date.month - 1) // 3) * 3 + 1
    current = start_date.replace(month=quarter_start_month, day=1)
    
    while current <= end_date:
        quarter_end = (current + relativedelta(months=3)) - relativedelta(days=1)
        
        # Query terms for this quarter
        terms = Term.query.filter(
            Term.start_date >= current,
            Term.start_date <= quarter_end
        ).all()
        
        premium = sum(float(t.premium or 0) for t in terms)
        commission = sum(float(t.premium or 0) * float(t.commission_rate or 0) * 0.65 for t in terms)
        
        quarter_num = (current.month - 1) // 3 + 1
        data_point = {
            "period": f"{current.year}-Q{quarter_num}",
            "policy_count": len(terms)
        }
        
        if metric in ('premium', 'both'):
            data_point['premium'] = round(premium, 2)
        if metric in ('commission', 'both'):
            data_point['commission'] = round(commission, 2)
        
        data_points.append(data_point)
        current = current + relativedelta(months=3)
    
    return data_points


def _generate_yearly_timeline(start_date: date, end_date: date, metric: str) -> list:
    """Generate yearly time-series data."""
    data_points = []
    
    for year in range(start_date.year, end_date.year + 1):
        year_start = date(year, 1, 1)
        year_end = date(year, 12, 31)
        
        # Query terms for this year
        terms = Term.query.filter(
            Term.start_date >= year_start,
            Term.start_date <= year_end
        ).all()
        
        premium = sum(float(t.premium or 0) for t in terms)
        commission = sum(float(t.premium or 0) * float(t.commission_rate or 0) * 0.65 for t in terms)
        
        data_point = {
            "period": str(year),
            "policy_count": len(terms)
        }
        
        if metric in ('premium', 'both'):
            data_point['premium'] = round(premium, 2)
        if metric in ('commission', 'both'):
            data_point['commission'] = round(commission, 2)
        
        data_points.append(data_point)
    
    return data_points


def _calculate_summary(data_points: list, metric: str) -> dict:
    """Calculate summary statistics for timeline data."""
    summary = {"period_count": len(data_points)}
    
    if metric in ('premium', 'both'):
        premiums = [d.get('premium', 0) for d in data_points]
        summary['total_premium'] = round(sum(premiums), 2)
        summary['avg_premium'] = round(sum(premiums) / len(premiums), 2) if premiums else 0
    
    if metric in ('commission', 'both'):
        commissions = [d.get('commission', 0) for d in data_points]
        summary['total_commission'] = round(sum(commissions), 2)
        summary['avg_commission'] = round(sum(commissions) / len(commissions), 2) if commissions else 0
    
    return summary


def _commission_by_lob(year: int, limit: int) -> list:
    """Calculate commission breakdown by line of business."""
    year_start = date(year, 1, 1)
    year_end = date(year, 12, 31)
    
    # Query with grouping
    results = db.session.query(
        LineOfBusiness.name,
        func.count(Term.id).label('policy_count'),
        func.sum(Term.premium).label('total_premium'),
        func.avg(Term.commission_rate).label('avg_rate')
    ).join(
        LineOfBusiness, Term.line_of_business_id == LineOfBusiness.id
    ).filter(
        Term.start_date >= year_start,
        Term.start_date <= year_end
    ).group_by(
        LineOfBusiness.name
    ).order_by(
        func.sum(Term.premium).desc()
    ).limit(limit).all()
    
    breakdown = []
    for row in results:
        premium = float(row.total_premium or 0)
        avg_rate = float(row.avg_rate or 0)
        commission = premium * avg_rate * 0.65
        
        breakdown.append({
            "line_of_business": row.name,
            "policy_count": row.policy_count,
            "total_premium": round(premium, 2),
            "total_commission": round(commission, 2),
            "average_rate": round(avg_rate * 100, 2)
        })
    
    return breakdown


def _commission_by_client(year: int, limit: int) -> list:
    """Calculate commission breakdown by client."""
    year_start = date(year, 1, 1)
    year_end = date(year, 12, 31)
    
    # Query with grouping
    results = db.session.query(
        Client.id,
        Client.customer_code,
        Client.name,
        func.count(Term.id).label('policy_count'),
        func.sum(Term.premium).label('total_premium')
    ).join(
        Client, Term.client_id == Client.id
    ).filter(
        Term.start_date >= year_start,
        Term.start_date <= year_end
    ).group_by(
        Client.id, Client.customer_code, Client.name
    ).order_by(
        func.sum(Term.premium).desc()
    ).limit(limit).all()
    
    breakdown = []
    for row in results:
        # Get terms for commission calculation
        terms = Term.query.filter_by(client_id=row.id).filter(
            Term.start_date >= year_start,
            Term.start_date <= year_end
        ).all()
        
        commission = sum(
            float(t.premium or 0) * float(t.commission_rate or 0) * 0.65
            for t in terms
        )
        
        breakdown.append({
            "client_id": row.id,
            "customer_code": row.customer_code,
            "client_name": row.name,
            "policy_count": row.policy_count,
            "total_premium": round(float(row.total_premium or 0), 2),
            "total_commission": round(commission, 2)
        })
    
    return breakdown


def _commission_by_month(year: int) -> list:
    """Calculate commission breakdown by month."""
    breakdown = []
    
    for month in range(1, 13):
        month_start = date(year, month, 1)
        month_end = (month_start + relativedelta(months=1)) - relativedelta(days=1)
        
        terms = Term.query.filter(
            Term.start_date >= month_start,
            Term.start_date <= month_end
        ).all()
        
        premium = sum(float(t.premium or 0) for t in terms)
        commission = sum(
            float(t.premium or 0) * float(t.commission_rate or 0) * 0.65
            for t in terms
        )
        
        breakdown.append({
            "month": month_start.strftime('%Y-%m'),
            "policy_count": len(terms),
            "total_premium": round(premium, 2),
            "total_commission": round(commission, 2)
        })
    
    return breakdown


def _commission_by_insurer(year: int, limit: int) -> list:
    """Calculate commission breakdown by insurance company."""
    year_start = date(year, 1, 1)
    year_end = date(year, 12, 31)
    
    # Query with grouping
    from models import InsuranceCompany
    
    results = db.session.query(
        InsuranceCompany.name,
        func.count(Term.id).label('policy_count'),
        func.sum(Term.premium).label('total_premium')
    ).join(
        InsuranceCompany, Term.insurance_company_id == InsuranceCompany.id
    ).filter(
        Term.start_date >= year_start,
        Term.start_date <= year_end,
        Term.insurance_company_id.isnot(None)
    ).group_by(
        InsuranceCompany.name
    ).order_by(
        func.sum(Term.premium).desc()
    ).limit(limit).all()
    
    breakdown = []
    for row in results:
        # Get terms for commission calculation
        terms = Term.query.join(InsuranceCompany).filter(
            InsuranceCompany.name == row.name,
            Term.start_date >= year_start,
            Term.start_date <= year_end
        ).all()
        
        commission = sum(
            float(t.premium or 0) * float(t.commission_rate or 0) * 0.65
            for t in terms
        )
        
        breakdown.append({
            "insurer": row.name,
            "policy_count": row.policy_count,
            "total_premium": round(float(row.total_premium or 0), 2),
            "total_commission": round(commission, 2)
        })
    
    return breakdown
