"""
API endpoints for policy renewals management.
"""
from flask import Blueprint, request, jsonify
import logging
logger = logging.getLogger(__name__)
from apifairy import other_responses
from datetime import datetime, date
from sqlalchemy import and_, or_
from models import Policy, Client, LineOfBusiness
from app.extensions import db
from app.api.schemas import PolicySchema

renewals_bp = Blueprint('renewals', __name__, url_prefix='/api/renewals')
policy_schema = PolicySchema()


@renewals_bp.route('', methods=['GET'])
@other_responses({400: 'Invalid month format', 500: 'Internal server error'})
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
        
        # Serialize policies using schema
        schema = PolicySchema(many=True, only=[
            'id', 'policy_number', 'client_customer_code', 'start_date', 'expiry_date',
            'premium', 'latest_premium', 'line_of_business_id', 'line_of_business',
            'insurance_company_id', 'insurance_company', 'commission_agreement_id',
            'is_active', 'is_renewal'
        ])
        terms = schema.dump(paginated_policies)
        
        # Add client_name and aliases for backward compatibility
        for i, term in enumerate(terms):
            policy = paginated_policies[i]
            client = Client.query.filter_by(customer_code=policy.client_customer_code).first()
            term['client_name'] = client.name if client else None
            term['customer_code'] = term['client_customer_code']
            term['client_id'] = term['client_customer_code']
        
        # Sort by client name
        terms.sort(key=lambda x: (x.get('client_name') or x.get('customer_code') or '').lower())
        
        return jsonify({
            'terms': terms,
            'month': month_str,
            'count': len(terms),
            'total': total,
            'page': page,
            'per_page': per_page
        })
        
    except ValueError:
        return jsonify({'error': 'Invalid month format. Use YYYY-MM.'}), 400
    except Exception as e:
        logger.exception('Failed to get renewals')
        return jsonify({'error': 'An unexpected error occurred'}), 500
