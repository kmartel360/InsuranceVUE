from flask import jsonify, request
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
    per_page = request.args.get('per_page', 500, type=int)
    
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
    errors = company_schema.validate(data, partial=True)
    if errors:
        return jsonify(errors), 400
    
    # Load validated data into the existing instance using Marshmallow
    # This properly handles all field types including JSON fields
    company_schema.load(data, instance=company, partial=True)
    
    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        # Check if it's a unique constraint violation (duplicate name)
        if 'unique' in str(e).lower() or 'duplicate' in str(e).lower():
            return jsonify({'error': 'A company with this name already exists'}), 409
        return jsonify({'error': str(e)}), 500
    
    return jsonify(company_schema.dump(company))


@api_bp.route('/insurance-companies/<int:id>', methods=['DELETE'])
@other_responses({404: 'Insurance company not found', 409: 'Cannot delete: company has related records', 500: 'Internal server error'})
def delete_insurance_company(id):
    """Delete an insurance company"""
    company = models.InsuranceCompany.query.get_or_404(id)
    
    # Check for related policies
    policy_count = models.Policy.query.filter_by(insurance_company_id=id).count()
    if policy_count > 0:
        return jsonify({'error': f'Cannot delete company with {policy_count} related policies'}), 409
    
    try:
        db.session.delete(company)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
    
    return '', 204
