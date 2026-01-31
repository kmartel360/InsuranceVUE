from flask import jsonify, request, g
from apifairy import authenticate, body, response, other_responses
from app.extensions import db
from . import api_bp
from .schemas import VehicleExpenseSchema
import models

vehicle_expense_schema = VehicleExpenseSchema()
vehicle_expenses_schema = VehicleExpenseSchema(many=True)


def get_current_user_id():
    """Get current user ID from g object (set by JWT auth middleware)"""
    return getattr(g, 'current_user_id', None)


def require_auth():
    """Check if user is authenticated"""
    user_id = get_current_user_id()
    if not user_id:
        return jsonify({'error': 'Authentication required'}), 401
    return None


@api_bp.route('/vehicle-expenses', methods=['GET'])
def get_vehicle_expenses():
    """
    Get all vehicle expenses for the authenticated user with pagination
    
    Query Parameters:
    - year: Filter by year
    - page: Page number (default: 1)
    - per_page: Items per page (default: 25)
    """
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    year = request.args.get('year')
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 25, type=int)
    
    query = models.VehicleExpense.query.filter_by(user_id=user_id)
    
    if year:
        query = query.filter_by(year=int(year))
    
    query = query.order_by(models.VehicleExpense.year.desc(), models.VehicleExpense.vehicle_description)
    
    total = query.count()
    vehicles = query.limit(per_page).offset((page - 1) * per_page).all()
    
    return jsonify({
        'data': [v.to_dict() for v in vehicles],
        'total': total,
        'page': page,
        'per_page': per_page
    })


@api_bp.route('/vehicle-expenses/<int:id>', methods=['GET'])
@other_responses({404: 'Vehicle expense not found'})
def get_vehicle_expense(id):
    """Get a specific vehicle expense by ID"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    vehicle = models.VehicleExpense.query.filter_by(id=id, user_id=user_id).first_or_404()
    return jsonify(vehicle.to_dict())


@api_bp.route('/vehicle-expenses', methods=['POST'])
def create_vehicle_expense():
    """
    Create a new vehicle expense record
    
    Request body includes all vehicle fields. The business_percent is auto-calculated
    from business_km and personal_km. CCA calculations should be done client-side
    or in a separate endpoint.
    """
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    data = request.get_json()
    
    # Validate required fields
    if not data.get('year'):
        return jsonify({'error': 'year is required'}), 400
    if not data.get('vehicle_description'):
        return jsonify({'error': 'vehicle_description is required'}), 400
    
    # Create vehicle expense
    vehicle = models.VehicleExpense(
        user_id=user_id,
        year=data['year'],
        vehicle_description=data['vehicle_description'],
        purchase_date=data.get('purchase_date'),
        purchase_price=data.get('purchase_price', 0),
        sale_date=data.get('sale_date'),
        sale_price=data.get('sale_price', 0),
        odometer_start=data.get('odometer_start', 0),
        odometer_end=data.get('odometer_end', 0),
        business_km=data.get('business_km', 0),
        personal_km=data.get('personal_km', 0),
        cca_class=data.get('cca_class', '10'),
        cca_rate=data.get('cca_rate', 0.30),
        ucc_beginning=data.get('ucc_beginning', 0),
        cca_claimed=data.get('cca_claimed', 0),
        ucc_ending=data.get('ucc_ending', 0),
        fuel=data.get('fuel', 0),
        insurance=data.get('insurance', 0),
        license_registration=data.get('license_registration', 0),
        maintenance_repairs=data.get('maintenance_repairs', 0),
        lease_payments=data.get('lease_payments', 0),
        loan_interest=data.get('loan_interest', 0)
    )
    
    try:
        db.session.add(vehicle)
        db.session.commit()
        return jsonify(vehicle.to_dict()), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400


@api_bp.route('/vehicle-expenses/<int:id>', methods=['PUT'])
def update_vehicle_expense(id):
    """Update an existing vehicle expense record"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    vehicle = models.VehicleExpense.query.filter_by(id=id, user_id=user_id).first_or_404()
    
    data = request.get_json()
    
    # Update allowed fields
    updatable_fields = [
        'vehicle_description', 'purchase_date', 'purchase_price', 'sale_date', 'sale_price',
        'odometer_start', 'odometer_end', 'business_km', 'personal_km',
        'cca_class', 'cca_rate', 'ucc_beginning', 'cca_claimed', 'ucc_ending',
        'fuel', 'insurance', 'license_registration', 'maintenance_repairs',
        'lease_payments', 'loan_interest'
    ]
    
    for field in updatable_fields:
        if field in data:
            setattr(vehicle, field, data[field])
    
    try:
        db.session.commit()
        return jsonify(vehicle.to_dict())
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400


@api_bp.route('/vehicle-expenses/<int:id>', methods=['DELETE'])
@other_responses({404: 'Vehicle expense not found'})
def delete_vehicle_expense(id):
    """Delete a vehicle expense record"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    vehicle = models.VehicleExpense.query.filter_by(id=id, user_id=user_id).first_or_404()
    
    try:
        db.session.delete(vehicle)
        db.session.commit()
        return '', 204
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400


@api_bp.route('/vehicle-expenses/<int:id>/calculate-cca', methods=['POST'])
def calculate_vehicle_cca(id):
    """
    Calculate CCA (Capital Cost Allowance) for a vehicle
    
    Request body:
    {
        "half_year_rule": true  // Apply half-year rule for first year
    }
    
    Returns updated UCC and CCA amounts
    """
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    vehicle = models.VehicleExpense.query.filter_by(id=id, user_id=user_id).first_or_404()
    
    data = request.get_json() or {}
    half_year_rule = data.get('half_year_rule', False)
    
    # Calculate CCA
    rate = float(vehicle.cca_rate)
    ucc_start = float(vehicle.ucc_beginning)
    
    if half_year_rule:
        # Half-year rule: only 50% of CCA rate in first year
        cca_amount = ucc_start * rate * 0.5
    else:
        cca_amount = ucc_start * rate
    
    # Apply business use percentage
    business_percent = vehicle.business_percent / 100
    deductible_cca = cca_amount * business_percent
    
    # Update UCC ending
    ucc_ending = ucc_start - cca_amount
    
    # Update vehicle
    vehicle.cca_claimed = cca_amount
    vehicle.ucc_ending = ucc_ending
    
    try:
        db.session.commit()
        return jsonify({
            'cca_claimed': float(cca_amount),
            'deductible_cca': float(deductible_cca),
            'ucc_ending': float(ucc_ending),
            'business_percent': vehicle.business_percent,
            'vehicle': vehicle.to_dict()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
