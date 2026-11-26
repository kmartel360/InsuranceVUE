"""DEPRECATED(modernization): Legacy Flask insurance company routes superseded by ``app/routers/catalog.py``.

Unregistered from ``app/api/__init__.py``. Safe to delete once catalog migration soak completes.
"""

from flask import jsonify, request
import logging
logger = logging.getLogger(__name__)
from marshmallow import ValidationError
from apifairy import body, response, other_responses
from app.extensions import db
from . import api_bp
from .schemas import InsuranceCompanySchema
import models

company_schema = InsuranceCompanySchema()
companies_schema = InsuranceCompanySchema(many=True)


@api_bp.route('/insurance-companies', methods=['GET'])
@other_responses({500: 'Internal server error'})
def get_insurance_companies():
    """Get all insurance companies with pagination"""
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 500, type=int), 500)
    
    query = models.InsuranceCompany.query.order_by(models.InsuranceCompany.name)
    
    total = query.count()
    companies = query.limit(per_page).offset((page - 1) * per_page).all()
    
    return jsonify({
        'data': companies_schema.dump(companies),
        'total': total,
        'page': page,
        'per_page': per_page
    })


@api_bp.route('/insurance-companies/<int:id>', methods=['GET'])
@response(company_schema)
@other_responses({404: 'Insurance company not found', 500: 'Internal server error'})
def get_insurance_company(id):
    """Get an insurance company by ID"""
    company = models.InsuranceCompany.query.get_or_404(id)
    return company


@api_bp.route('/insurance-companies', methods=['POST'])
@body(company_schema)
@response(company_schema, 201)
@other_responses({400: 'Invalid request data', 500: 'Internal server error'})
def create_insurance_company(company):
    """Create a new insurance company"""
    db.session.add(company)
    db.session.commit()
    return company


@api_bp.route('/insurance-companies/<int:id>', methods=['PUT'])
@other_responses({400: 'Invalid request data', 404: 'Insurance company not found', 409: 'Company name already exists', 500: 'Internal server error'})
def update_insurance_company(id):
    """Update an insurance company"""
    company = models.InsuranceCompany.query.get_or_404(id)
    
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    # Validate and load data with Marshmallow (partial=True allows updating only some fields)
    try:
        company_schema.load(data, instance=company, partial=True)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        # Check if it's a unique constraint violation (duplicate name)
        if 'unique' in str(e).lower() or 'duplicate' in str(e).lower():
            return jsonify({'error': 'A company with this name already exists'}), 409
        return jsonify({'error': 'An unexpected error occurred'}), 500
    
    return jsonify(company_schema.dump(company))


@api_bp.route('/insurance-companies/<int:id>', methods=['DELETE'])
@other_responses({404: 'Insurance company not found', 409: 'Cannot delete: company has related records', 500: 'Internal server error'})
def delete_insurance_company(id):
    """Delete an insurance company"""
    company = models.InsuranceCompany.query.get_or_404(id)
    
    # Check for related policies
    policy_count = models.PolicyTerm.query.filter_by(insurance_company_id=id).count()
    if policy_count > 0:
        return jsonify({'error': f'Cannot delete company with {policy_count} related policies'}), 409
    
    try:
        db.session.delete(company)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500
    
    return '', 204
