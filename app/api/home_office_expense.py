from flask import jsonify, request, g
from marshmallow import ValidationError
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
    return jsonify(home_office_expenses_schema.dump(expenses))


@api_bp.route('/home-office-expenses/<int:id>', methods=['GET'])
@other_responses({404: 'Home office expense not found'})
def get_home_office_expense(id):
    """Get a specific home office expense by ID"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    expense = models.HomeOfficeExpense.query.filter_by(id=id, user_id=user_id).first_or_404()
    return jsonify(home_office_expense_schema.dump(expense))


@api_bp.route('/home-office-expenses/by-year/<int:year>', methods=['GET'])
@other_responses({404: 'Home office expense not found for this year'})
def get_home_office_expense_by_year(year):
    """Get home office expense for a specific year (one per user per year)"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    expense = models.HomeOfficeExpense.query.filter_by(user_id=user_id, year=year).first_or_404()
    return jsonify(home_office_expense_schema.dump(expense))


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
    data = request.get_json() or {}

    # Check if expense already exists for this year (schema validates 'year' as required)
    try:
        expense = home_office_expense_schema.load(data, session=db.session)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    existing = models.HomeOfficeExpense.query.filter_by(
        user_id=user_id,
        year=expense.year
    ).first()
    if existing:
        return jsonify({'error': f'Home office expense already exists for year {expense.year}'}), 409

    expense.user_id = user_id

    try:
        db.session.add(expense)
        db.session.commit()
        return jsonify(home_office_expense_schema.dump(expense)), 201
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
    
    data = request.get_json() or {}

    try:
        home_office_expense_schema.load(data, instance=expense, partial=True, session=db.session)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    try:
        db.session.commit()
        return jsonify(home_office_expense_schema.dump(expense))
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
