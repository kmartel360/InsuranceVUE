from flask import jsonify, request
from app.extensions import db
from . import api_bp
import models
from sqlalchemy import or_


@api_bp.route('/data-integrity/policies', methods=['GET'])
def get_policies_with_missing_data():
    """
    Get policies with missing critical data (line_of_business_id, insurance_company_id)
    
    Query Parameters:
    - page: Page number for pagination (default: 1)
    - limit: Items per page (default: 50, max: 500)
    - missing: Comma-separated list of fields to check (default: all)
                Options: line_of_business, insurance_company
    
    Returns:
        Policies with missing data including client info for context
    """
    page = request.args.get('page', 1, type=int)
    limit = min(request.args.get('limit', 50, type=int), 500)
    
    # Determine which fields to check
    missing_param = request.args.get('missing', '').lower()
    check_lob = 'line_of_business' in missing_param or not missing_param
    check_insurance = 'insurance_company' in missing_param or not missing_param
    
    # Build query
    query = models.PolicyTerm.query
    
    # Filter for missing data
    conditions = []
    if check_lob:
        conditions.append(models.PolicyTerm.line_of_business_id.is_(None))
    if check_insurance:
        conditions.append(models.PolicyTerm.insurance_company_id.is_(None))
    
    if conditions:
        query = query.filter(or_(*conditions))
    
    # Join with client for display
    query = query.join(
        models.Account,
        models.PolicyTerm.client_customer_code == models.Account.customer_code
    ).add_columns(
        models.Account.name,
        models.Account.customer_code,
        models.Account.customer_type
    )
    
    # Order by most recent first
    query = query.order_by(models.PolicyTerm.created_at.desc())
    
    # Paginate
    offset = (page - 1) * limit
    total = query.count()
    items = query.limit(limit).offset(offset).all()
    
    # Serialize results
    policies_data = []
    for policy, client_name, customer_code, customer_type in items:
        policies_data.append({
            'id': policy.id,
            'policy_number': policy.policy_number,
            'start_date': policy.start_date.isoformat() if policy.start_date else None,
            'expiry_date': policy.expiry_date.isoformat() if policy.expiry_date else None,
            'premium': float(policy.premium or 0),
            'latest_premium': float(policy.latest_premium or 0),
            'is_active': policy.is_active,
            'line_of_business_id': policy.line_of_business_id,
            'line_of_business_name': policy.line_of_business_rel.name if policy.line_of_business_rel else None,
            'insurance_company_id': policy.insurance_company_id,
            'insurance_company_name': policy.insurance_company_rel.name if policy.insurance_company_rel else None,
            'client_name': client_name,
            'customer_code': customer_code,
            'customer_type': customer_type,
            'created_at': policy.created_at.isoformat() if policy.created_at else None,
            'updated_at': policy.updated_at.isoformat() if policy.updated_at else None,
            # Flags for what's missing
            'missing_line_of_business': policy.line_of_business_id is None,
            'missing_insurance_company': policy.insurance_company_id is None,
        })
    
    return jsonify({
        'data': policies_data,
        'pagination': {
            'page': page,
            'limit': limit,
            'total': total,
            'pages': (total + limit - 1) // limit
        }
    })


@api_bp.route('/data-integrity/policies/<int:policy_id>', methods=['PATCH'])
def update_policy_integrity_fields(policy_id):
    """
    Update critical fields on a policy
    
    Request Body:
        {
            "line_of_business_id": int (optional),
            "insurance_company_id": int (optional)
        }
    """
    policy = models.PolicyTerm.query.get_or_404(policy_id)
    
    data = request.get_json()
    
    # Update only the fields provided
    if 'line_of_business_id' in data:
        lob_id = data['line_of_business_id']
        if lob_id is not None:
            # Validate the LOB exists
            lob = models.LineOfBusiness.query.get(lob_id)
            if not lob:
                return jsonify({'error': 'Line of business not found'}), 404
        policy.line_of_business_id = lob_id
    
    if 'insurance_company_id' in data:
        ic_id = data['insurance_company_id']
        if ic_id is not None:
            # Validate the insurance company exists
            ic = models.InsuranceCompany.query.get(ic_id)
            if not ic:
                return jsonify({'error': 'Insurance company not found'}), 404
        policy.insurance_company_id = ic_id
    
    db.session.commit()
    
    return jsonify({
        'message': 'Policy updated successfully',
        'policy': {
            'id': policy.id,
            'policy_number': policy.policy_number,
            'line_of_business_id': policy.line_of_business_id,
            'line_of_business_name': policy.line_of_business_rel.name if policy.line_of_business_rel else None,
            'insurance_company_id': policy.insurance_company_id,
            'insurance_company_name': policy.insurance_company_rel.name if policy.insurance_company_rel else None,
        }
    })
