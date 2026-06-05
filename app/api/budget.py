from flask import jsonify, request, g
import logging
logger = logging.getLogger(__name__)
from apifairy import authenticate, body, response, other_responses
from marshmallow import ValidationError
from app.extensions import db
from app.utils.pagination import paginate, get_sort_params, apply_sorting
from app.utils.filters import apply_filters
from . import api_bp
from .schemas import BudgetSchema, BudgetMonthSchema
import models

budget_schema = BudgetSchema()
budgets_schema = BudgetSchema(many=True)
budget_month_schema = BudgetMonthSchema()
budget_months_schema = BudgetMonthSchema(many=True)


def get_current_user_id():
    """Get current user ID from g object (set by JWT auth middleware)"""
    return getattr(g, 'current_user_id', None)


def require_auth():
    """Check if user is authenticated"""
    user_id = get_current_user_id()
    if not user_id:
        return jsonify({'error': 'Authentication required'}), 401
    return None


@api_bp.route('/budgets', methods=['GET'])
@other_responses({500: 'Internal server error'})
def get_budgets():
    """
    Get all budget items with optional monthly breakdown, filtering, and sorting.
    
    Query Parameters:
    - include_monthly: Include monthly breakdown (true/false)
    - year: Filter by year
    - page: Page number for pagination
    - limit: Items per page (max 500, default 50)
    - sort: Sort field (category, year, created_at)
    - order: Sort order (asc, desc)
    - filter[field_operator]=value: Advanced filtering
    
    Examples:
    - /budgets?year=2024&include_monthly=true
    - /budgets?filter[year_eq]=2024&filter[is_deductible_eq]=true
    """
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    include_monthly = request.args.get('include_monthly', 'false').lower() == 'true'
    use_pagination = request.args.get('page') is not None or request.args.get('limit') is not None
    
    # Get sort parameters
    sort_field, sort_order = get_sort_params(
        allowed_fields=['category', 'year', 'created_at'],
        default_sort='category',
        default_order='asc'
    )
    
    # Build query filtered by user
    budgets_q = models.Budget.query.filter_by(user_id=user_id)
    
    # Apply filters
    budgets_q = apply_filters(
        budgets_q,
        models.Budget,
        allowed_fields=['category', 'is_deductible', 'tax_category_id', 'year', 'created_at']
    )
    
    # Apply sorting
    budgets_q = apply_sorting(budgets_q, models.Budget, sort_field, sort_order)
    
    # Determine which fields to include
    if include_monthly:
        schema = BudgetSchema(many=True)
    else:
        # Exclude monthly_amounts field
        schema = BudgetSchema(many=True, exclude=['monthly_amounts'])
    
    if use_pagination:
        pagination_result = paginate(budgets_q)
        response_data = pagination_result.to_dict()
        response_data['data'] = schema.dump(pagination_result.items)
        return jsonify(response_data)
    else:
        budgets = budgets_q.all()
        return jsonify(schema.dump(budgets))


@api_bp.route('/budgets/<int:id>', methods=['GET'])
@other_responses({404: 'Budget item not found', 500: 'Internal server error'})
def get_budget(id):
    """Get a budget item by ID with optional monthly breakdown"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    include_monthly = request.args.get('include_monthly', 'true').lower() == 'true'
    
    budget = models.Budget.query.filter_by(id=id, user_id=user_id).first_or_404()
    
    # Determine which fields to include
    if include_monthly:
        schema = BudgetSchema()
    else:
        # Exclude monthly_amounts field
        schema = BudgetSchema(exclude=['monthly_amounts'])
    
    return jsonify(schema.dump(budget))


@api_bp.route('/budgets', methods=['POST'])
@other_responses({400: 'Invalid request data', 500: 'Internal server error'})
def create_budget():
    """
    Create a new budget item with monthly breakdown
    
    Request body:
    {
        "category": "Advertising",
        "tax_category_id": 1,
        "year": 2024,
        "is_deductible": true,
        "description": "Optional description",
        "initial_amount": 500.00  // This amount will be applied to all 12 months
    }
    """
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'Request body is required'}), 400
    
    # Extract initial_amount (not part of schema) before validation
    initial_amount = float(data.pop('initial_amount', 0))
    
    # Create budget using schema
    try:
        budget = budget_schema.load(data, session=db.session)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
    budget.user_id = user_id
    
    try:
        db.session.add(budget)
        db.session.flush()  # Get budget.id before creating monthly records
        
        # Create 12 monthly records with initial amount (rollover by default)
        for month in range(1, 13):
            budget_month = models.BudgetMonth(
                budget_id=budget.id,
                month=month,
                amount=initial_amount,
                notes=''
            )
            db.session.add(budget_month)
        
        db.session.commit()
        
        # Return with schema serialization
        return jsonify(BudgetSchema().dump(budget)), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/budgets/<int:id>', methods=['PUT'])
@other_responses({400: 'Invalid request data', 404: 'Budget item not found', 500: 'Internal server error'})
def update_budget(id):
    """
    Update a budget item's basic info (not monthly amounts)
    
    To update monthly amounts, use PUT /budgets/<id>/monthly/<month>
    """
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    budget = models.Budget.query.filter_by(id=id, user_id=user_id).first_or_404()
    
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'Request body is required'}), 400
    
    # Load and validate data into the existing instance using Marshmallow
    try:
        budget_schema.load(data, instance=budget, partial=True, session=db.session)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    try:
        db.session.commit()
        return jsonify(BudgetSchema().dump(budget))
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/budgets/<int:id>/monthly/<int:month>', methods=['PUT'])
@other_responses({400: 'Invalid month or request data', 404: 'Budget item not found', 500: 'Internal server error'})
def update_budget_month(id, month):
    """
    Update a specific month's budget amount with optional rollover
    
    Query Parameters:
    - rollover: If true, apply this amount to all future months (default: false)
    
    Request body:
    {
        "amount": 750.00,
        "notes": "Optional notes"
    }
    
    Examples:
    - PUT /budgets/1/monthly/5?rollover=true  // Updates months 5-12
    - PUT /budgets/1/monthly/8                // Updates only month 8
    """
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    
    # Validate month
    if month < 1 or month > 12:
        return jsonify({'error': 'month must be between 1 and 12'}), 400
    
    # Verify budget ownership
    budget = models.Budget.query.filter_by(id=id, user_id=user_id).first_or_404()
    
    data = request.get_json()
    amount = float(data.get('amount', 0))
    notes = data.get('notes', '')
    rollover = request.args.get('rollover', 'false').lower() == 'true'
    
    try:
        if rollover:
            # Update this month and all future months
            for m in range(month, 13):
                budget_month = models.BudgetMonth.query.filter_by(
                    budget_id=id,
                    month=m
                ).first()
                
                if budget_month:
                    budget_month.amount = amount
                    if m == month:  # Only update notes for the target month
                        budget_month.notes = notes
                else:
                    # Create if doesn't exist
                    budget_month = models.BudgetMonth(
                        budget_id=id,
                        month=m,
                        amount=amount,
                        notes=notes if m == month else ''
                    )
                    db.session.add(budget_month)
        else:
            # Update only this specific month
            budget_month = models.BudgetMonth.query.filter_by(
                budget_id=id,
                month=month
            ).first()
            
            if budget_month:
                budget_month.amount = amount
                budget_month.notes = notes
            else:
                # Create if doesn't exist
                budget_month = models.BudgetMonth(
                    budget_id=id,
                    month=month,
                    amount=amount,
                    notes=notes
                )
                db.session.add(budget_month)
        
        db.session.commit()
        return jsonify(BudgetSchema().dump(budget))
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/budgets/<int:id>/monthly/<int:month>/actual', methods=['PUT'])
@other_responses({400: 'Invalid month or request data', 404: 'Budget item not found', 500: 'Internal server error'})
def update_budget_month_actual(id, month):
    """Update the actual_amount for a specific month (what was actually spent/earned)."""
    auth_error = require_auth()
    if auth_error:
        return auth_error

    user_id = get_current_user_id()
    if month < 1 or month > 12:
        return jsonify({'error': 'month must be between 1 and 12'}), 400

    budget = models.Budget.query.filter_by(id=id, user_id=user_id).first_or_404()
    data = request.get_json() or {}
    actual = data.get('actual_amount')  # None = clear actual

    budget_month = models.BudgetMonth.query.filter_by(budget_id=id, month=month).first()
    if budget_month:
        budget_month.actual_amount = actual
    else:
        budget_month = models.BudgetMonth(budget_id=id, month=month, amount=0, actual_amount=actual)
        db.session.add(budget_month)

    try:
        db.session.commit()
        return jsonify(BudgetSchema().dump(budget))
    except Exception:
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/budgets/<int:id>', methods=['DELETE'])
@other_responses({404: 'Budget item not found', 500: 'Internal server error'})
def delete_budget(id):
    """Delete a budget item (cascade deletes all monthly records)"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    budget = models.Budget.query.filter_by(id=id, user_id=user_id).first_or_404()
    
    try:
        db.session.delete(budget)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500
    
    return '', 204


@api_bp.route('/budgets/copy-year', methods=['POST'])
@other_responses({400: 'Invalid request data', 404: 'Source year not found', 409: 'Target year already has budgets', 500: 'Internal server error'})
def copy_budget_year():
    """
    Copy budget items and monthly breakdown from one year to another
    
    Request body:
    {
        "from_year": 2024,
        "to_year": 2025
    }
    """
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    
    data = request.get_json()
    from_year = data.get('from_year')
    to_year = data.get('to_year')
    
    if not from_year or not to_year:
        return jsonify({'error': 'from_year and to_year are required'}), 400
    
    # Get all budget items from source year
    source_budgets = models.Budget.query.filter_by(
        user_id=user_id,
        year=from_year
    ).all()
    
    if not source_budgets:
        return jsonify({'error': f'No budget items found for year {from_year}'}), 404
    
    # Check if target year already has budgets
    existing_count = models.Budget.query.filter_by(
        user_id=user_id,
        year=to_year
    ).count()
    
    if existing_count > 0:
        return jsonify({
            'error': f'Budget items already exist for year {to_year}',
            'existing_count': existing_count
        }), 409
    
    # Copy budget items with monthly breakdown
    copied_count = 0
    try:
        for source in source_budgets:
            # Create new budget using schema
            budget_data = {
                'category': source.category,
                'budget_type': source.budget_type or 'expense',
                'budget_group': source.budget_group,
                'tax_category_id': source.tax_category_id,
                'year': to_year,
                'is_deductible': source.is_deductible,
                'description': source.description,
            }
            new_budget = budget_schema.load(budget_data, session=db.session)
            new_budget.user_id = user_id
            db.session.add(new_budget)
            db.session.flush()  # Get new_budget.id
            
            # Copy monthly breakdown
            for month_data in source.monthly_amounts:
                new_month = models.BudgetMonth(
                    budget_id=new_budget.id,
                    month=month_data.month,
                    amount=month_data.amount,
                    notes=month_data.notes
                )
                db.session.add(new_month)
            
            copied_count += 1
        
        db.session.commit()
        
        return jsonify({
            'message': f'Successfully copied {copied_count} budget items from {from_year} to {to_year}',
            'copied_count': copied_count
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400


@api_bp.route('/budgets/projection/<int:year>', methods=['GET'])
@other_responses({500: 'Internal server error'})
def get_budget_projection(year):
    """
    Get budget projection for a year based on previous year's data
    
    This endpoint is useful for projecting current year expenses when:
    - The year hasn't had full budget data entered yet
    - You want to use previous year as a baseline
    
    Returns projected budget based on prior year's monthly averages.
    If data exists for the requested year, returns actual data.
    If no prior year data exists, returns empty array.
    """
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    prior_year = year - 1
    
    # Check if budget data exists for requested year (eager load tax_category for schema serialization)
    current_budgets = models.Budget.query.filter_by(user_id=user_id, year=year)\
        .options(db.joinedload(models.Budget.tax_category))\
        .all()
    
    if current_budgets:
        # Return actual data if it exists using schema
        return jsonify({
            'year': year,
            'is_projection': False,
            'budgets': BudgetSchema(many=True).dump(current_budgets)
        })
    
    # Get previous year's budget data (eager load tax_category for accessing prior_budget.tax_category.value)
    prior_budgets = models.Budget.query.filter_by(user_id=user_id, year=prior_year)\
        .options(db.joinedload(models.Budget.tax_category))\
        .all()
    
    if not prior_budgets:
        return jsonify({
            'year': year,
            'is_projection': True,
            'budgets': [],
            'message': f'No data found for {prior_year} to create projection'
        })
    
    # Create projection based on prior year
    projected_budgets = []
    for prior_budget in prior_budgets:
        # Calculate average monthly amount from prior year
        monthly_total = sum(m.amount for m in prior_budget.monthly_amounts)
        monthly_avg = monthly_total / 12 if prior_budget.monthly_amounts else 0
        
        # Create projected budget structure
        projected = {
            'category': prior_budget.category,
            'tax_category_id': prior_budget.tax_category_id,
            'tax_category_value': prior_budget.tax_category.value if prior_budget.tax_category else None,
            'tax_category_label': prior_budget.tax_category.label if prior_budget.tax_category else None,
            'year': year,
            'is_deductible': prior_budget.is_deductible,
            'description': f'Projected from {prior_year}: {prior_budget.description}',
            'monthly': [
                {
                    'month': m,
                    'amount': float(monthly_avg),
                    'notes': f'Projected from {prior_year}'
                }
                for m in range(1, 13)
            ],
            'projected_annual_total': float(monthly_avg * 12),
            'prior_year_annual_total': float(monthly_total)
        }
        projected_budgets.append(projected)
    
    return jsonify({
        'year': year,
        'is_projection': True,
        'prior_year': prior_year,
        'budgets': projected_budgets,
        'message': f'Projection based on {prior_year} data'
    })

