"""
Enhanced User Management APIs

Endpoints for managing users with organizational structure:
- Update user organizational fields
- User commission summaries
- User performance vs targets
- User branch access management
"""
from flask import Blueprint, request, jsonify
from sqlalchemy import func
from datetime import datetime, date
from decimal import Decimal

from app.extensions import db
from models import User, CommissionCalculation, PolicyEvent, Policy, Branch, Brokerage
from app.services.validation_helpers import validate_user_level, ValidationError
from .utils import register_error_handlers
from .schemas import UserSchema

users_extended_bp = Blueprint('users_extended', __name__, url_prefix='/users')

# Register error handlers
register_error_handlers(users_extended_bp)

_user_schema = UserSchema()
_users_schema = UserSchema(many=True)


@users_extended_bp.route('/<int:user_id>/organizational', methods=['PUT'])
def update_user_organizational(user_id):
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
    Get user commission summary
    
    GET /api/users/5/commission-summary?period=2026-02
    
    Query Parameters:
    - period: YYYY-MM format (default: current month)
    - year: Get full year summary (overrides period)
    
    Returns:
    {
        "success": true,
        "user_id": 5,
        "period": "2026-02",
        "summary": {
            "total_policies": 25,
            "by_transaction_type": {
                "NBS": 15,
                "RWL": 8,
                "CNC": 2
            },
            "total_premium": 50000.00,
            "total_commission_earned": 6500.00,
            "agent_share": 4225.00,
            "average_commission_per_policy": 260.00,
            "ytd_total": 52000.00,
            "ytd_policies": 250
        },
        "monthly_target": {
            "target_policies": 20,
            "target_revenue": 40000.00,
            "achievement_policies": 125.0,
            "achievement_revenue": 125.0
        }
    }
    """
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        
        # Parse period
        period = request.args.get('period')
        year = request.args.get('year', type=int)
        
        if year:
            # Full year summary
            period_filter = f"{year}-%"
            period_display = str(year)
        elif period:
            period_filter = period
            period_display = period
        else:
            # Current month
            period_filter = datetime.now().strftime('%Y-%m')
            period_display = period_filter
        
        # Get calculations for this user in the period
        calculations = CommissionCalculation.query.filter(
            CommissionCalculation.calculated_by == user_id
        ).join(PolicyEvent).filter(
            PolicyEvent.statement_month.like(period_filter)
        ).all()
        
        # Calculate summary
        total_policies = len(calculations)
        total_premium = sum(c.premium for c in calculations)
        agent_share = sum(c.user_amount for c in calculations)
        
        # Group by transaction type
        by_transaction_type = {}
        for calc in calculations:
            event = calc.policy_event
            if event and event.transaction_type:
                tx_type = event.transaction_type
                by_transaction_type[tx_type] = by_transaction_type.get(tx_type, 0) + 1
        
        # YTD calculations (if showing monthly)
        ytd_total = 0
        ytd_policies = 0
        if not year:
            current_year = datetime.now().year if not period else int(period.split('-')[0])
            ytd_calculations = CommissionCalculation.query.filter(
                CommissionCalculation.calculated_by == user_id
            ).join(PolicyEvent).filter(
                PolicyEvent.statement_month.like(f"{current_year}-%")
            ).all()
            
            ytd_total = float(sum(c.user_amount for c in ytd_calculations))
            ytd_policies = len(ytd_calculations)
        
        summary = {
            'total_policies': total_policies,
            'by_transaction_type': by_transaction_type,
            'total_premium': float(total_premium),
            'total_commission_earned': float(sum(c.total_commission for c in calculations)),
            'agent_share': float(agent_share),
            'average_commission_per_policy': float(agent_share / total_policies) if total_policies > 0 else 0,
            'ytd_total': ytd_total,
            'ytd_policies': ytd_policies
        }
        
        # Check against targets
        monthly_target = None
        if user.monthly_target_policies or user.monthly_target_revenue:
            achievement_policies = (total_policies / user.monthly_target_policies * 100) if user.monthly_target_policies else None
            achievement_revenue = (float(total_premium) / float(user.monthly_target_revenue) * 100) if user.monthly_target_revenue else None
            
            monthly_target = {
                'target_policies': user.monthly_target_policies,
                'target_revenue': float(user.monthly_target_revenue) if user.monthly_target_revenue else None,
                'achievement_policies': round(achievement_policies, 1) if achievement_policies else None,
                'achievement_revenue': round(achievement_revenue, 1) if achievement_revenue else None
            }
        
        return jsonify({
            'success': True,
            'user_id': user_id,
            'period': period_display,
            'summary': summary,
            'monthly_target': monthly_target
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@users_extended_bp.route('/<int:user_id>/targets', methods=['GET'])
def get_user_targets(user_id):
    """
    Get user performance vs targets
    
    GET /api/users/5/targets?year=2026
    
    Returns:
    {
        "success": true,
        "user_id": 5,
        "year": 2026,
        "targets": {
            "monthly_target_policies": 20,
            "monthly_target_revenue": 40000.00
        },
        "performance": {
            "Jan": {...},
            "Feb": {...},
            ...
        },
        "ytd_summary": {
            "total_policies": 150,
            "total_revenue": 300000.00,
            "target_policies": 220,
            "target_revenue": 440000.00,
            "achievement_policies": 68.2,
            "achievement_revenue": 68.2
        }
    }
    """
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        
        year = request.args.get('year', type=int, default=datetime.now().year)
        
        # Get monthly performance
        performance = {}
        ytd_policies = 0
        ytd_revenue = Decimal('0')
        
        for month in range(1, 13):
            period = f"{year}-{month:02d}"
            
            calculations = CommissionCalculation.query.filter(
                CommissionCalculation.calculated_by == user_id
            ).join(PolicyEvent).filter(
                PolicyEvent.statement_month == period
            ).all()
            
            month_policies = len(calculations)
            month_revenue = sum(c.premium for c in calculations)
            
            ytd_policies += month_policies
            ytd_revenue += month_revenue
            
            month_name = datetime(year, month, 1).strftime('%b')
            performance[month_name] = {
                'policies': month_policies,
                'revenue': float(month_revenue),
                'target_policies': user.monthly_target_policies,
                'target_revenue': float(user.monthly_target_revenue) if user.monthly_target_revenue else None,
                'achievement_policies': (month_policies / user.monthly_target_policies * 100) if user.monthly_target_policies else None,
                'achievement_revenue': (float(month_revenue) / float(user.monthly_target_revenue) * 100) if user.monthly_target_revenue else None
            }
        
        # Calculate YTD vs annual target
        months_passed = datetime.now().month if year == datetime.now().year else 12
        target_policies_ytd = (user.monthly_target_policies or 0) * months_passed
        target_revenue_ytd = (user.monthly_target_revenue or Decimal('0')) * months_passed
        
        ytd_summary = {
            'total_policies': ytd_policies,
            'total_revenue': float(ytd_revenue),
            'target_policies': target_policies_ytd,
            'target_revenue': float(target_revenue_ytd),
            'achievement_policies': (ytd_policies / target_policies_ytd * 100) if target_policies_ytd > 0 else None,
            'achievement_revenue': (float(ytd_revenue) / float(target_revenue_ytd) * 100) if target_revenue_ytd > 0 else None
        }
        
        return jsonify({
            'success': True,
            'user_id': user_id,
            'year': year,
            'targets': {
                'monthly_target_policies': user.monthly_target_policies,
                'monthly_target_revenue': float(user.monthly_target_revenue) if user.monthly_target_revenue else None
            },
            'performance': performance,
            'ytd_summary': ytd_summary
        })
        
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
