from flask import jsonify
from apifairy import authenticate, body, response, other_responses
from app.extensions import db
from . import api_bp
from .schemas import InsuranceCompanySchema
import models

company_schema = InsuranceCompanySchema()
companies_schema = InsuranceCompanySchema(many=True)


@api_bp.route('/insurance-companies', methods=['GET'])
@response(companies_schema)
def get_insurance_companies():
    """Get all insurance companies"""
    companies = models.InsuranceCompany.query.all()
    return companies


@api_bp.route('/insurance-companies/<int:id>', methods=['GET'])
@response(company_schema)
@other_responses({404: 'Insurance company not found'})
def get_insurance_company(id):
    """Get an insurance company by ID"""
    company = models.InsuranceCompany.query.get_or_404(id)
    return company


@api_bp.route('/insurance-companies', methods=['POST'])
@body(company_schema)
@response(company_schema, 201)
def create_insurance_company(company):
    """Create a new insurance company"""
    db.session.add(company)
    db.session.commit()
    return company


@api_bp.route('/insurance-companies/<int:id>', methods=['PUT'])
@body(company_schema)
@response(company_schema)
@other_responses({404: 'Insurance company not found'})
def update_insurance_company(id, company):
    """Update an insurance company"""
    existing = models.InsuranceCompany.query.get_or_404(id)
    
    for field in ['name', 'address1', 'address2', 'city', 'province', 
                  'postal_code', 'phone', 'emails']:
        if hasattr(company, field):
            setattr(existing, field, getattr(company, field))
    
    db.session.commit()
    return existing


@api_bp.route('/insurance-companies/<int:id>', methods=['DELETE'])
@other_responses({404: 'Insurance company not found'})
def delete_insurance_company(id):
    """Delete an insurance company"""
    company = models.InsuranceCompany.query.get_or_404(id)
    db.session.delete(company)
    db.session.commit()
    return '', 204
