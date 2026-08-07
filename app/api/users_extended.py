"""
Enhanced User Management APIs

Endpoints for managing users with organizational structure:
- Update user organizational fields
- User commission summaries
- User performance vs targets
- User branch access management
"""
from flask import Blueprint, request, jsonify
from datetime import date
from decimal import Decimal

from app.extensions import db
from models import User, Branch
from app.services.validation_helpers import validate_user_level, ValidationError
from .utils import register_error_handlers, require_admin
from .schemas import UserSchema

users_extended_bp = Blueprint('users_extended', __name__, url_prefix='/users')

# Register error handlers
register_error_handlers(users_extended_bp)

_user_schema = UserSchema()
_users_schema = UserSchema(many=True)


@users_extended_bp.route('/<int:user_id>/organizational', methods=['PUT'])
def update_user_organizational(user_id):
    err = require_admin()
    if err:
        return err
    """
    Update user organizational fields
    
    PUT /api/users/5/organizational
    
    Request Body:
    {
        "brokerage_id": 1,
        "branch_id": 2,
        "user_level": "agent",
        "department": "Sales",
        "employment_type": "full_time",
        "hire_date": "2025-01-15",
        "employee_number": "EMP-12345",
        "reports_to_user_id": 3,
        "license_number": "L123456",
        "license_expiry": "2027-12-31",
        "license_province": "ON",
        "base_salary": 50000.00,
        "default_commission_structure_id": 1,
        "can_manage_branches": false,
        "can_view_all_clients": false,
        "monthly_target_policies": 10,
        "monthly_target_revenue": 25000.00
    }
    
    Returns:
    {
        "success": true,
        "user": {...},
        "message": "User organizational details updated successfully"
    }
    """
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        
        data = request.get_json()
        
        # Validate user level if provided
        if 'user_level' in data:
            try:
                validate_user_level(data['user_level'])
            except ValidationError as e:
                return jsonify({'success': False, 'error': str(e)}), 400
        
        # Update organizational fields
        org_fields = [
            'brokerage_id', 'branch_id', 'user_level', 'department',
            'employment_type', 'hire_date', 'termination_date', 'employee_number',
            'reports_to_user_id', 'license_number', 'license_expiry', 'license_province',
            'base_salary', 'default_commission_structure_id', 'can_manage_branches',
            'can_view_all_clients', 'accessible_branch_ids', 'monthly_target_policies',
            'monthly_target_revenue'
        ]
        
        for field in org_fields:
            if field in data:
                # Handle date fields
                if field in ['hire_date', 'termination_date', 'license_expiry'] and data[field]:
                    setattr(user, field, date.fromisoformat(data[field]))
                # Handle numeric fields
                elif field == 'base_salary' and data[field]:
                    setattr(user, field, Decimal(str(data[field])))
                else:
                    setattr(user, field, data[field])
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'user': _user_schema.dump(user),
            'message': 'User organizational details updated successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@users_extended_bp.route('/<int:user_id>/commission-summary', methods=['GET'])
def get_user_commission_summary(user_id):
    """
    Get user commission summary.

    GET /api/users/5/commission-summary?period=2026-02

    Query Parameters:
    - period: YYYY-MM format (default: current month)
    - year:   Full-year aggregate (overrides period)
    """
    from app.services.user_performance_service import UserPerformanceService

    try:
        result = UserPerformanceService.commission_summary(
            user_id=user_id,
            period=request.args.get('period'),
            year=request.args.get('year', type=int),
        )
        return jsonify({'success': True, 'user_id': user_id, **result})
    except LookupError as e:
        return jsonify({'success': False, 'error': str(e)}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@users_extended_bp.route('/<int:user_id>/targets', methods=['GET'])
def get_user_targets(user_id):
    """
    Get user performance vs targets.

    GET /api/users/5/targets?year=2026
    """
    from app.services.user_performance_service import UserPerformanceService

    try:
        result = UserPerformanceService.monthly_targets(
            user_id=user_id,
            year=request.args.get('year', type=int),
        )
        return jsonify({'success': True, 'user_id': user_id, **result})
    except LookupError as e:
        return jsonify({'success': False, 'error': str(e)}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@users_extended_bp.route('/<int:user_id>/branch-access', methods=['GET'])
def get_user_branch_access(user_id):
    """
    Get user's branch access permissions
    
    GET /api/users/5/branch-access
    
    Returns:
    {
        "success": true,
        "user_id": 5,
        "primary_branch_id": 2,
        "can_manage_branches": false,
        "can_view_all_clients": true,
        "accessible_branches": [1, 2, 3]
    }
    """
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        
        return jsonify({
            'success': True,
            'user_id': user_id,
            'primary_branch_id': user.branch_id,
            'can_manage_branches': user.can_manage_branches,
            'can_view_all_clients': user.can_view_all_clients,
            'accessible_branches': user.accessible_branch_ids if user.accessible_branch_ids else [user.branch_id] if user.branch_id else []
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@users_extended_bp.route('/<int:user_id>/branch-access', methods=['PUT'])
def update_user_branch_access(user_id):
    err = require_admin()
    if err:
        return err
    """
    Update user's branch access permissions
    
    PUT /api/users/5/branch-access
    
    Request Body:
    {
        "accessible_branch_ids": [1, 2, 3],
        "can_view_all_clients": true
    }
    
    Returns:
    {
        "success": true,
        "message": "Branch access updated successfully"
    }
    """
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        
        data = request.get_json()
        
        if 'accessible_branch_ids' in data:
            user.accessible_branch_ids = data['accessible_branch_ids']
        
        if 'can_view_all_clients' in data:
            user.can_view_all_clients = data['can_view_all_clients']
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Branch access updated successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@users_extended_bp.route('/by-branch/<int:branch_id>', methods=['GET'])
def list_users_by_branch(branch_id):
    """
    List all users in a branch
    
    GET /api/users/by-branch/1?is_active=true&user_level=agent
    
    Query Parameters:
    - is_active: Filter by active status
    - user_level: Filter by user level
    
    Returns:
    {
        "success": true,
        "branch_id": 1,
        "users": [...],
        "count": 15
    }
    """
    try:
        branch = Branch.query.get(branch_id)
        if not branch:
            return jsonify({'success': False, 'error': 'Branch not found'}), 404
        
        query = User.query.filter_by(branch_id=branch_id)
        
        # Filter by active status
        is_active = request.args.get('is_active')
        if is_active is not None:
            query = query.filter_by(is_active=is_active.lower() == 'true')
        
        # Filter by user level
        user_level = request.args.get('user_level')
        if user_level:
            query = query.filter_by(user_level=user_level)
        
        users = query.order_by(User.username).all()
        
        return jsonify({
            'success': True,
            'branch_id': branch_id,
            'users': _users_schema.dump(users),
            'count': len(users)
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
