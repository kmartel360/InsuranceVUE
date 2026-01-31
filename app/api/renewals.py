"""
API endpoints for policy renewals management.
"""
from flask import Blueprint, request, jsonify
from datetime import datetime, date
from sqlalchemy import and_, or_
from models import Policy, Client, Policy_Type
from app.extensions import db

renewals_bp = Blueprint('renewals', __name__, url_prefix='/api/renewals')


@renewals_bp.route('', methods=['GET'])
def get_renewals():
    """
    Get policies expiring in a specific month that haven't been renewed yet with pagination.
    
    Query params:
    - month: YYYY-MM format (required)
    - page: Page number (default: 1)
    - per_page: Items per page (default: 25)
    
    Returns policies that:
    1. Expire in the specified month
    2. Are active (is_active = True)
    3. Don't have a subsequent renewal (no policy with same policy_number and later start_date)
    """
    try:
        month_str = request.args.get('month')
        if not month_str:
            return jsonify({'error': 'month parameter required (format: YYYY-MM)'}), 400
        
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 25, type=int)
        
        # Parse month (YYYY-MM format)
        year, month = map(int, month_str.split('-'))
        
        # Get first and last day of the month
        month_start = date(year, month, 1)
        if month == 12:
            month_end = date(year + 1, 1, 1)
        else:
            month_end = date(year, month + 1, 1)
        
        # Find policies expiring in this month that are active
        expiring_policies = Policy.query.filter(
            and_(
                Policy.expiry_date >= month_start,
                Policy.expiry_date < month_end,
                Policy.is_active == True
            )
        ).all()
        
        # Filter out policies that already have renewals
        # A policy has a renewal if there's another policy with:
        # - Same policy_number
        # - Start date on or after this policy's expiry date
        result_policies = []
        for policy in expiring_policies:
            # Check if there's a renewal for this policy
            has_renewal = Policy.query.filter(
                and_(
                    Policy.policy_number == policy.policy_number,
                    Policy.start_date >= policy.expiry_date,
                    Policy.id != policy.id
                )
            ).first()
            
            if not has_renewal:
                result_policies.append(policy)
        
        # Apply pagination to result set
        total = len(result_policies)
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        paginated_policies = result_policies[start_idx:end_idx]
        
        # Build response with client and LOB information
        terms = []
        for policy in paginated_policies:
            # Get client
            client = Client.query.filter_by(customer_code=policy.client_customer_code).first()
            
            # Get LOB name
            lob_name = None
            if policy.line_of_business_rel:
                lob_name = policy.line_of_business_rel.name
            
            term_data = {
                'id': policy.id,
                'policy_number': policy.policy_number,
                'client_customer_code': policy.client_customer_code,
                'customer_code': policy.client_customer_code,
                'client_name': client.name if client else None,
                'client_id': client.customer_code if client else None,
                'start_date': policy.start_date.isoformat() if policy.start_date else None,
                'expiry_date': policy.expiry_date.isoformat() if policy.expiry_date else None,
                'premium': float(policy.latest_premium or policy.premium or 0),
                'line_of_business': lob_name,
                'line_of_business_id': policy.line_of_business_id,
                'is_active': policy.is_active,
                'is_renewal': policy.is_renewal,
            }
            terms.append(term_data)
        
        # Sort by client name
        terms.sort(key=lambda x: (x['client_name'] or x['customer_code'] or '').lower())
        
        return jsonify({
            'terms': terms,
            'month': month_str,
            'count': len(terms),
            'total': total,
            'page': page,
            'per_page': per_page
        })
        
    except ValueError as e:
        return jsonify({'error': f'Invalid month format. Use YYYY-MM. Details: {str(e)}'}), 400
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e), 'type': type(e).__name__}), 500
