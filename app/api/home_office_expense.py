from flask import jsonify, request, g
from apifairy import authenticate, body, response, other_responses
from app.extensions import db
from . import api_bp
from .schemas import HomeOfficeExpenseSchema
import models

home_office_expense_schema = HomeOfficeExpenseSchema()
home_office_expenses_schema = HomeOfficeExpenseSchema(many=True)


def get_current_user_id():
    """Get current user ID from g object (set by JWT auth middleware)"""
    return getattr(g, 'current_user_id', None)


def require_auth():
    """Check if user is authenticated"""
    user_id = get_current_user_id()
    if not user_id:
        return jsonify({'error': 'Authentication required'}), 401
    return None


@api_bp.route('/home-office-expenses', methods=['GET'])
def get_home_office_expenses():
    """
    Get all home office expenses for the authenticated user
    
    Query Parameters:
    - year: Filter by year
    """
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    year = request.args.get('year')
    
    query = models.HomeOfficeExpense.query.filter_by(user_id=user_id)
    
    if year:
        query = query.filter_by(year=int(year))
    
    expenses = query.order_by(models.HomeOfficeExpense.year.desc()).all()
    return jsonify([e.to_dict() for e in expenses])


@api_bp.route('/home-office-expenses/<int:id>', methods=['GET'])
@other_responses({404: 'Home office expense not found'})
def get_home_office_expense(id):
    """Get a specific home office expense by ID"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    expense = models.HomeOfficeExpense.query.filter_by(id=id, user_id=user_id).first_or_404()
    return jsonify(expense.to_dict())


@api_bp.route('/home-office-expenses/by-year/<int:year>', methods=['GET'])
@other_responses({404: 'Home office expense not found for this year'})
def get_home_office_expense_by_year(year):
    """Get home office expense for a specific year (one per user per year)"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    expense = models.HomeOfficeExpense.query.filter_by(user_id=user_id, year=year).first_or_404()
    return jsonify(expense.to_dict())


@api_bp.route('/home-office-expenses', methods=['POST'])
def create_home_office_expense():
    """
    Create a new home office expense record for a year
    
    The business_percent is auto-calculated from office_square_feet / total_square_feet
    """
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    data = request.get_json()
    
    # Validate required fields
    if not data.get('year'):
        return jsonify({'error': 'year is required'}), 400
    
    # Check if expense already exists for this year
    existing = models.HomeOfficeExpense.query.filter_by(
        user_id=user_id,
        year=data['year']
    ).first()
    
    if existing:
        return jsonify({'error': f'Home office expense already exists for year {data["year"]}'}), 409
    
    # Create home office expense
    expense = models.HomeOfficeExpense(
        user_id=user_id,
        year=data['year'],
        home_type=data.get('home_type', 'rent'),
        total_square_feet=data.get('total_square_feet', 0),
        office_square_feet=data.get('office_square_feet', 0),
        rent=data.get('rent', 0),
        mortgage_interest=data.get('mortgage_interest', 0),
        property_tax=data.get('property_tax', 0),
        home_insurance=data.get('home_insurance', 0),
        electricity=data.get('electricity', 0),
        heat=data.get('heat', 0),
        water=data.get('water', 0),
        maintenance=data.get('maintenance', 0),
        other_expenses=data.get('other_expenses', 0)
    )
    
    try:
        db.session.add(expense)
        db.session.commit()
        return jsonify(expense.to_dict()), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400


@api_bp.route('/home-office-expenses/<int:id>', methods=['PUT'])
def update_home_office_expense(id):
    """Update an existing home office expense record"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    expense = models.HomeOfficeExpense.query.filter_by(id=id, user_id=user_id).first_or_404()
    
    data = request.get_json()
    
    # Update allowed fields
    updatable_fields = [
        'home_type', 'total_square_feet', 'office_square_feet',
        'rent', 'mortgage_interest', 'property_tax', 'home_insurance',
        'electricity', 'heat', 'water', 'maintenance', 'other_expenses'
    ]
    
    for field in updatable_fields:
        if field in data:
            setattr(expense, field, data[field])
    
    try:
        db.session.commit()
        return jsonify(expense.to_dict())
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400


@api_bp.route('/home-office-expenses/<int:id>', methods=['DELETE'])
@other_responses({404: 'Home office expense not found'})
def delete_home_office_expense(id):
    """Delete a home office expense record"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    expense = models.HomeOfficeExpense.query.filter_by(id=id, user_id=user_id).first_or_404()
    
    try:
        db.session.delete(expense)
        db.session.commit()
        return '', 204
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
