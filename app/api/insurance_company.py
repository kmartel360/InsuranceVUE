from flask import jsonify, request
from app.extensions import db
from . import api_bp
from .schemas import InsuranceCompanySchema
import models

company_schema = InsuranceCompanySchema()
companies_schema = InsuranceCompanySchema(many=True)


@api_bp.route('/insurance-companies', methods=['GET'])
def get_insurance_companies():
    """Get all insurance companies with pagination"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 25, type=int)
        
        query = models.InsuranceCompany.query.order_by(models.InsuranceCompany.name)
        
        total = query.count()
        companies = query.limit(per_page).offset((page - 1) * per_page).all()
        
        return jsonify({
            'data': companies_schema.dump(companies),
            'total': total,
            'page': page,
            'per_page': per_page
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_bp.route('/insurance-companies/<int:id>', methods=['GET'])
def get_insurance_company(id):
    """Get an insurance company by ID"""
    try:
        company = models.InsuranceCompany.query.get(id)
        if not company:
            return jsonify({'error': 'Insurance company not found'}), 404
        return jsonify(company_schema.dump(company)), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_bp.route('/insurance-companies', methods=['POST'])
def create_insurance_company():
    """Create a new insurance company"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        # Validate required fields
        if not data.get('name'):
            return jsonify({'error': 'Name is required'}), 400
        
        company = models.InsuranceCompany(
            name=data.get('name'),
            address1=data.get('address1'),
            address2=data.get('address2'),
            city=data.get('city'),
            province=data.get('province'),
            postal_code=data.get('postal_code'),
            phone=data.get('phone'),
            emails=data.get('emails', [])
        )
        
        db.session.add(company)
        db.session.commit()
        
        return jsonify(company_schema.dump(company)), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@api_bp.route('/insurance-companies/<int:id>', methods=['PUT'])
def update_insurance_company(id):
    """Update an insurance company"""
    try:
        company = models.InsuranceCompany.query.get(id)
        if not company:
            return jsonify({'error': 'Insurance company not found'}), 404
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        # Update fields
        if 'name' in data:
            company.name = data['name']
        if 'address1' in data:
            company.address1 = data['address1']
        if 'address2' in data:
            company.address2 = data['address2']
        if 'city' in data:
            company.city = data['city']
        if 'province' in data:
            company.province = data['province']
        if 'postal_code' in data:
            company.postal_code = data['postal_code']
        if 'phone' in data:
            company.phone = data['phone']
        if 'emails' in data:
            company.emails = data['emails']
        
        db.session.commit()
        
        return jsonify(company_schema.dump(company)), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@api_bp.route('/insurance-companies/<int:id>', methods=['DELETE'])
def delete_insurance_company(id):
    """Delete an insurance company"""
    try:
        company = models.InsuranceCompany.query.get(id)
        if not company:
            return jsonify({'error': 'Insurance company not found'}), 404
        
        db.session.delete(company)
        db.session.commit()
        
        return jsonify({'message': 'Insurance company deleted successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
