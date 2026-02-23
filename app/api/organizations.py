"""
Organization Management APIs

Endpoints for managing brokerages and branches:
- Brokerage CRUD operations
- Branch CRUD operations
- Branch performance metrics
- Organizational hierarchy queries
"""
from flask import Blueprint, request, jsonify
from sqlalchemy import func, or_
from datetime import datetime, date
from decimal import Decimal

from app.extensions import db
from models import Brokerage, Branch, User, Policy, CommissionStructure, CommissionCalculation, BrokerageBranchAgreement, UserCommissionAgreement
from app.services.validation_helpers import (
    validate_office_code, validate_percentage_range, ValidationError
)
from .utils import register_error_handlers
from app.auth import get_current_user

organizations_bp = Blueprint('organizations', __name__, url_prefix='/organizations')

# Register error handlers
register_error_handlers(organizations_bp)


# ============================================================================
# BROKERAGE ENDPOINTS
# ============================================================================

@organizations_bp.route('/brokerages', methods=['POST'])
def create_brokerage():
    """
    Create a new brokerage
    
    POST /api/organizations/brokerages
    
    Request Body:
    {
        "name": "ABC Insurance Brokerage",
        "code": "ABC",
        "legal_name": "ABC Insurance Brokerage Inc.",
        "tax_id": "123456789",
        "address_line1": "123 Main St",
        "city": "Toronto",
        "province": "ON",
        "postal_code": "M5V 1A1",
        "phone": "416-555-1234",
        "email": "info@abc.com",
        "website": "https://abc.com",
        "is_active": true
    }
    
    Returns:
    {
        "success": true,
        "brokerage": {...},
        "message": "Brokerage created successfully"
    }
    """
    try:
        data = request.get_json()
        
        # Validate required fields
        if not data.get('name'):
            return jsonify({'success': False, 'error': 'Name is required'}), 400
        
        # Create brokerage
        brokerage = Brokerage(
            name=data['name'],
            legal_name=data.get('legal_name'),
            tax_id=data.get('tax_id'),
            address_line1=data.get('address_line1') or data.get('address'),
            address_line2=data.get('address_line2'),
            city=data.get('city'),
            province=data.get('province'),
            postal_code=data.get('postal_code'),
            country=data.get('country', 'CA'),
            phone=data.get('phone'),
            email=data.get('email'),
            website=data.get('website'),
            logo_url=data.get('logo_url'),
            primary_color=data.get('primary_color'),
            is_active=data.get('is_active', True),
            settings=data.get('settings', {})
        )
        
        db.session.add(brokerage)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'brokerage': brokerage.to_dict(),
            'message': 'Brokerage created successfully'
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/brokerages', methods=['GET'])
def list_brokerages():
    """
    List all brokerages with optional filtering
    
    GET /api/organizations/brokerages?is_active=true&search=abc
    
    Query Parameters:
    - is_active: Filter by active status (true/false)
    - search: Search by name or code
    
    Returns:
    {
        "success": true,
        "brokerages": [...],
        "count": 10
    }
    """
    try:
        query = Brokerage.query
        
        # Filter by active status
        is_active = request.args.get('is_active')
        if is_active is not None:
            query = query.filter_by(is_active=is_active.lower() == 'true')
        
        # Search filter
        search = request.args.get('search')
        if search:
            query = query.filter(
                or_(
                    Brokerage.name.ilike(f'%{search}%'),
                    Brokerage.legal_name.ilike(f'%{search}%')
                )
            )
        
        brokerages = query.order_by(Brokerage.name).all()
        
        return jsonify({
            'success': True,
            'brokerages': [b.to_dict() for b in brokerages],
            'count': len(brokerages)
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/brokerages/<int:brokerage_id>', methods=['GET'])
def get_brokerage(brokerage_id):
    """
    Get brokerage details
    
    GET /api/organizations/brokerages/1
    
    Returns:
    {
        "success": true,
        "brokerage": {...},
        "stats": {
            "total_branches": 5,
            "active_branches": 4,
            "total_users": 25,
            "active_users": 23
        }
    }
    """
    try:
        brokerage = Brokerage.query.get(brokerage_id)
        if not brokerage:
            return jsonify({'success': False, 'error': 'Brokerage not found'}), 404
        
        # Calculate stats
        stats = {
            'total_branches': brokerage.branches.count(),
            'active_branches': brokerage.branches.filter_by(is_active=True).count(),
            'total_users': brokerage.users.count(),
            'active_users': brokerage.users.filter_by(active=True).count()
        }
        
        return jsonify({
            'success': True,
            'brokerage': brokerage.to_dict(),
            'stats': stats
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/brokerages/<int:brokerage_id>', methods=['PUT'])
def update_brokerage(brokerage_id):
    """
    Update brokerage details
    
    PUT /api/organizations/brokerages/1
    
    Request Body: (all fields optional)
    {
        "name": "New Name",
        "legal_name": "New Legal Name",
        "phone": "416-555-9999",
        "is_active": false
    }
    
    Returns:
    {
        "success": true,
        "brokerage": {...},
        "message": "Brokerage updated successfully"
    }
    """
    try:
        brokerage = Brokerage.query.get(brokerage_id)
        if not brokerage:
            return jsonify({'success': False, 'error': 'Brokerage not found'}), 404
        
        data = request.get_json()
        
        # Update fields if provided
        updatable_fields = [
            'name', 'legal_name', 'tax_id', 'address_line1', 'address_line2',
            'city', 'province', 'postal_code', 'country', 'phone', 'email',
            'website', 'logo_url', 'primary_color',
            'is_active', 'settings', 'default_commission_structure_id'
        ]
        
        for field in updatable_fields:
            if field in data:
                setattr(brokerage, field, data[field])
        
        # Handle 'address' field if sent (map to address_line1)
        if 'address' in data and 'address_line1' not in data:
            brokerage.address_line1 = data['address']
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'brokerage': brokerage.to_dict(),
            'message': 'Brokerage updated successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/brokerages/<int:brokerage_id>', methods=['DELETE'])
def delete_brokerage(brokerage_id):
    """
    Delete a brokerage
    
    DELETE /api/organizations/brokerages/1
    
    Returns:
    {
        "success": true,
        "message": "Brokerage deleted successfully"
    }
    """
    try:
        brokerage = Brokerage.query.get(brokerage_id)
        if not brokerage:
            return jsonify({'success': False, 'error': 'Brokerage not found'}), 404
        
        # Check if brokerage has branches
        branch_count = brokerage.branches.count()
        if branch_count > 0:
            return jsonify({
                'success': False,
                'error': f'Cannot delete brokerage with {branch_count} branches. Delete branches first.'
            }), 400
        
        # Check if brokerage has users
        user_count = brokerage.users.count()
        if user_count > 0:
            return jsonify({
                'success': False,
                'error': f'Cannot delete brokerage with {user_count} users. Reassign users first.'
            }), 400
        
        db.session.delete(brokerage)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Brokerage deleted successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================================================
# BRANCH ENDPOINTS
# ============================================================================

@organizations_bp.route('/branches', methods=['POST'])
def create_branch():
    """
    Create a new branch
    
    POST /api/organizations/branches
    
    Request Body:
    {
        "brokerage_id": 1,
        "office_code": "TOR01",
        "name": "Toronto Downtown",
        "address_line1": "100 King St W",
        "city": "Toronto",
        "province": "ON",
        "postal_code": "M5X 1A1",
        "phone": "416-555-5678",
        "manager_user_id": 5,
        "is_active": true
    }
    
    Returns:
    {
        "success": true,
        "branch": {...},
        "message": "Branch created successfully"
    }
    """
    try:
        data = request.get_json()
        
        # Validate required fields
        if not data.get('brokerage_id'):
            return jsonify({'success': False, 'error': 'Brokerage ID is required'}), 400
        
        if not data.get('office_code'):
            return jsonify({'success': False, 'error': 'Office code is required'}), 400
        
        if not data.get('name'):
            return jsonify({'success': False, 'error': 'Name is required'}), 400
        
        # Validate office code format
        try:
            validate_office_code(data['office_code'])
        except ValidationError as e:
            return jsonify({'success': False, 'error': str(e)}), 400
        
        # Check for duplicate office code
        existing = Branch.query.filter_by(office_code=data['office_code']).first()
        if existing:
            return jsonify({'success': False, 'error': f"Branch with office code '{data['office_code']}' already exists"}), 400
        
        # Verify brokerage exists
        brokerage = Brokerage.query.get(data['brokerage_id'])
        if not brokerage:
            return jsonify({'success': False, 'error': 'Brokerage not found'}), 404
        
        # Create branch
        branch = Branch(
            brokerage_id=data['brokerage_id'],
            office_code=data['office_code'],
            name=data['name'],
            address1=data.get('address1'),
            address2=data.get('address2'),
            city=data.get('city'),
            province=data.get('province'),
            postal_code=data.get('postal_code'),
            phone=data.get('phone'),
            email=data.get('email'),
            manager_user_id=data.get('manager_user_id'),
            parent_branch_id=data.get('parent_branch_id'),
            commission_structure_id=data.get('commission_structure_id'),
            separate_accounting=data.get('separate_accounting', False),
            cost_center_code=data.get('cost_center_code'),
            is_active=data.get('is_active', True)
        )
        
        db.session.add(branch)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'branch': branch.to_dict(),
            'message': 'Branch created successfully'
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches', methods=['GET'])
def list_branches():
    """
    List all branches with optional filtering
    
    GET /api/organizations/branches?brokerage_id=1&is_active=true&search=toronto
    
    Query Parameters:
    - brokerage_id: Filter by brokerage
    - is_active: Filter by active status
    - search: Search by name or office code
    
    Returns:
    {
        "success": true,
        "branches": [...],
        "count": 15
    }
    """
    try:
        query = Branch.query
        
        # Filter by brokerage
        brokerage_id = request.args.get('brokerage_id', type=int)
        if brokerage_id:
            query = query.filter_by(brokerage_id=brokerage_id)
        
        # Filter by active status
        is_active = request.args.get('is_active')
        if is_active is not None:
            query = query.filter_by(is_active=is_active.lower() == 'true')
        
        # Search filter
        search = request.args.get('search')
        if search:
            query = query.filter(
                or_(
                    Branch.name.ilike(f'%{search}%'),
                    Branch.office_code.ilike(f'%{search}%')
                )
            )
        
        branches = query.order_by(Branch.name).all()
        
        return jsonify({
            'success': True,
            'branches': [b.to_dict() for b in branches],
            'count': len(branches)
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>', methods=['GET'])
def get_branch(branch_id):
    """
    Get branch details with stats and users
    
    GET /api/organizations/branches/1
    
    Returns:
    {
        "success": true,
        "branch": {...},
        "brokerage": {...},
        "users": [{...}],
        "stats": {
            "total_users": 8,
            "active_users": 7,
            "total_policies": 450,
            "monthly_premium": 125000.50
        }
    }
    """
    try:
        branch = Branch.query.get(branch_id)
        if not branch:
            return jsonify({'success': False, 'error': 'Branch not found'}), 404
        
        # Calculate stats
        stats = {
            'total_users': branch.users.count(),
            'active_users': branch.users.filter_by(active=True).count(),
            'total_policies': branch.policies.count()
        }
        
        # Calculate monthly premium (current month)
        from datetime import datetime
        current_month = datetime.now().strftime('%Y-%m')
        from models import PolicyEvent
        monthly_premium = db.session.query(func.sum(PolicyEvent.premium)).filter(
            PolicyEvent.policy_id.in_([p.id for p in branch.policies.all()]),
            PolicyEvent.statement_month == current_month
        ).scalar() or 0
        
        stats['monthly_premium'] = float(monthly_premium)
        
        # Get users assigned to this branch
        users = []
        for user in branch.users.all():
            # Get primary role (first role if multiple)
            role_name = user.roles[0].name if user.roles else 'Agent'
            
            full_name = (user.personal_info.full_name if user.personal_info else None) or ''
            users.append({
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'full_name': full_name,
                'role': role_name,
                'is_active': user.active,
                'employee_number': user.employee_number,
                'license_number': user.license_number,
                'license_expiry': user.license_expiry.isoformat() if user.license_expiry else None,
            })
        
        return jsonify({
            'success': True,
            'branch': branch.to_dict(),
            'brokerage': branch.brokerage.to_dict(),
            'users': users,
            'stats': stats,
            'brokerage_agreements': [
                a.to_dict() for a in
                BrokerageBranchAgreement.query.filter_by(branch_id=branch_id)
                                              .order_by(BrokerageBranchAgreement.transaction_type,
                                                        BrokerageBranchAgreement.effective_date.desc())
                                              .all()
            ],
            'user_agreements': [
                a.to_dict(include_user=True) for a in
                UserCommissionAgreement.query.filter_by(branch_id=branch_id)
                                             .order_by(UserCommissionAgreement.user_id,
                                                       UserCommissionAgreement.transaction_type)
                                             .all()
            ],
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>', methods=['PUT'])
def update_branch(branch_id):
    """
    Update branch details
    
    PUT /api/organizations/branches/1
    
    Request Body: (all fields optional)
    {
        "name": "New Branch Name",
        "manager_user_id": 10,
        "is_active": false
    }
    
    Returns:
    {
        "success": true,
        "branch": {...},
        "message": "Branch updated successfully"
    }
    """
    try:
        branch = Branch.query.get(branch_id)
        if not branch:
            return jsonify({'success': False, 'error': 'Branch not found'}), 404
        
        data = request.get_json()
        
        # Update fields if provided
        updatable_fields = [
            'name', 'address1', 'address2', 'city', 'province',
            'postal_code', 'phone', 'email', 'manager_user_id',
            'parent_branch_id', 'commission_structure_id', 'separate_accounting',
            'cost_center_code', 'is_active'
        ]
        
        for field in updatable_fields:
            if field in data:
                setattr(branch, field, data[field])
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'branch': branch.to_dict(),
            'message': 'Branch updated successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>', methods=['DELETE'])
def delete_branch(branch_id):
    """
    Delete a branch
    
    DELETE /api/organizations/branches/1
    
    Returns:
    {
        "success": true,
        "message": "Branch deleted successfully"
    }
    """
    try:
        branch = Branch.query.get(branch_id)
        if not branch:
            return jsonify({'success': False, 'error': 'Branch not found'}), 404
        
        # Check if branch has users
        user_count = branch.users.count()
        if user_count > 0:
            return jsonify({
                'success': False,
                'error': f'Cannot delete branch with {user_count} users. Reassign users first.'
            }), 400
        
        # Check if branch has child branches
        child_count = Branch.query.filter_by(parent_branch_id=branch_id).count()
        if child_count > 0:
            return jsonify({
                'success': False,
                'error': f'Cannot delete branch with {child_count} child branches. Delete or reassign them first.'
            }), 400

        # Check if branch has linked policies (Postgres FK is RESTRICT by default)
        policy_count = Policy.query.filter_by(branch_id=branch_id).count()
        if policy_count > 0:
            return jsonify({
                'success': False,
                'error': f'Cannot delete branch with {policy_count} linked policies. Reassign or remove policies first.'
            }), 400
        
        db.session.delete(branch)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Branch deleted successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>/performance', methods=['GET'])
def get_branch_performance(branch_id):
    """
    Get branch performance metrics
    
    GET /api/organizations/branches/1/performance?year=2026&month=2
    
    Query Parameters:
    - year: Year (default: current year)
    - month: Month (default: current month)
    
    Returns:
    {
        "success": true,
        "branch_id": 1,
        "period": "2026-02",
        "metrics": {
            "total_policies": 45,
            "new_business": 12,
            "renewals": 30,
            "cancellations": 3,
            "total_premium": 125000.50,
            "total_commission": 15625.06,
            "brokerage_share": 1562.51,
            "branch_share": 3906.27,
            "agents_share": 10156.28
        },
        "top_agents": [...]
    }
    """
    try:
        branch = Branch.query.get(branch_id)
        if not branch:
            return jsonify({'success': False, 'error': 'Branch not found'}), 404
        
        # Get period parameters
        year = request.args.get('year', type=int, default=datetime.now().year)
        month = request.args.get('month', type=int, default=datetime.now().month)
        period = f"{year}-{month:02d}"
        
        # Query policy events for this branch in the period
        from models import PolicyEvent
        events = db.session.query(PolicyEvent).join(Policy).filter(
            Policy.branch_id == branch_id,
            PolicyEvent.statement_month == period
        ).all()
        
        # Calculate metrics
        metrics = {
            'total_policies': len(events),
            'new_business': len([e for e in events if e.transaction_type == 'NBS']),
            'renewals': len([e for e in events if e.transaction_type == 'RWL']),
            'cancellations': len([e for e in events if e.transaction_type == 'CNC']),
            'total_premium': float(sum(e.premium or 0 for e in events)),
            'total_commission': 0,
            'brokerage_share': 0,
            'branch_share': 0,
            'agents_share': 0
        }
        
        # Sum commission splits from calculations
        calculations = CommissionCalculation.query.filter(
            CommissionCalculation.policy_event_id.in_([e.id for e in events])
        ).all()
        
        for calc in calculations:
            metrics['total_commission'] += float(calc.total_commission)
            metrics['brokerage_share'] += float(calc.brokerage_amount)
            metrics['branch_share'] += float(calc.branch_amount)
            metrics['agents_share'] += float(calc.user_amount)
        
        # Get top agents
        agent_performance = {}
        for calc in calculations:
            user_id = calc.calculated_by
            if user_id:
                if user_id not in agent_performance:
                    agent_performance[user_id] = {
                        'policies': 0,
                        'premium': 0,
                        'commission': 0
                    }
                agent_performance[user_id]['policies'] += 1
                agent_performance[user_id]['premium'] += float(calc.premium)
                agent_performance[user_id]['commission'] += float(calc.user_amount)
        
        # Build top agents list
        top_agents = []
        for user_id, perf in sorted(agent_performance.items(), key=lambda x: x[1]['commission'], reverse=True)[:10]:
            user = User.query.get(user_id)
            if user:
                top_agents.append({
                    'user_id': user.id,
                    'username': user.username,
                    'policies': perf['policies'],
                    'premium': perf['premium'],
                    'commission': perf['commission']
                })
        
        return jsonify({
            'success': True,
            'branch_id': branch_id,
            'period': period,
            'metrics': metrics,
            'top_agents': top_agents
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ---------------------------------------------------------------------------
# BROKERAGE-BRANCH AGREEMENT ENDPOINTS
# ---------------------------------------------------------------------------

@organizations_bp.route('/branches/<int:branch_id>/agreements/brokerage', methods=['GET'])
def list_brokerage_agreements(branch_id):
    """List all brokerage-branch commission agreements for a branch."""
    try:
        Branch.query.get_or_404(branch_id)
        include_inactive = request.args.get('include_inactive', 'false').lower() == 'true'
        q = BrokerageBranchAgreement.query.filter_by(branch_id=branch_id)
        if not include_inactive:
            q = q.filter_by(is_active=True)
        agreements = q.order_by(
            BrokerageBranchAgreement.transaction_type,
            BrokerageBranchAgreement.effective_date.desc()
        ).all()
        return jsonify({
            'success': True,
            'agreements': [a.to_dict() for a in agreements],
            'branch_id': branch_id,
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>/agreements/brokerage', methods=['POST'])
def create_brokerage_agreement(branch_id):
    """Create a new brokerage-branch commission agreement."""
    try:
        branch = Branch.query.get_or_404(branch_id)
        data = request.get_json() or {}

        required = ['transaction_type', 'brokerage_percentage', 'effective_date']
        for field in required:
            if field not in data:
                return jsonify({'success': False, 'error': f'Missing field: {field}'}), 400

        if data['transaction_type'] not in ('NBS', 'RWL'):
            return jsonify({'success': False, 'error': 'transaction_type must be NBS or RWL'}), 400

        brokerage_pct = float(data['brokerage_percentage'])
        if not (0 <= brokerage_pct <= 100):
            return jsonify({'success': False, 'error': 'brokerage_percentage must be 0-100'}), 400

        from datetime import date as _date
        effective_date = _date.fromisoformat(data['effective_date'])
        end_date = _date.fromisoformat(data['end_date']) if data.get('end_date') else None

        agreement = BrokerageBranchAgreement(
            brokerage_id=branch.brokerage_id,
            branch_id=branch_id,
            transaction_type=data['transaction_type'],
            brokerage_percentage=brokerage_pct,
            effective_date=effective_date,
            end_date=end_date,
            is_active=data.get('is_active', True),
            notes=data.get('notes', ''),
            created_by=(get_current_user().id if get_current_user() else None),
        )
        db.session.add(agreement)
        db.session.commit()
        return jsonify({'success': True, 'agreement': agreement.to_dict()}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>/agreements/brokerage/<int:agr_id>', methods=['PUT'])
def update_brokerage_agreement(branch_id, agr_id):
    """Update a brokerage-branch commission agreement."""
    try:
        agreement = BrokerageBranchAgreement.query.filter_by(id=agr_id, branch_id=branch_id).first_or_404()
        data = request.get_json() or {}

        from datetime import date as _date
        if 'transaction_type' in data:
            if data['transaction_type'] not in ('NBS', 'RWL'):
                return jsonify({'success': False, 'error': 'transaction_type must be NBS or RWL'}), 400
            agreement.transaction_type = data['transaction_type']
        if 'brokerage_percentage' in data:
            pct = float(data['brokerage_percentage'])
            if not (0 <= pct <= 100):
                return jsonify({'success': False, 'error': 'brokerage_percentage must be 0-100'}), 400
            agreement.brokerage_percentage = pct
        if 'effective_date' in data:
            agreement.effective_date = _date.fromisoformat(data['effective_date'])
        if 'end_date' in data:
            agreement.end_date = _date.fromisoformat(data['end_date']) if data['end_date'] else None
        if 'is_active' in data:
            agreement.is_active = bool(data['is_active'])
        if 'notes' in data:
            agreement.notes = data['notes']

        db.session.commit()
        return jsonify({'success': True, 'agreement': agreement.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>/agreements/brokerage/<int:agr_id>', methods=['DELETE'])
def delete_brokerage_agreement(branch_id, agr_id):
    """Deactivate (soft-delete) a brokerage-branch commission agreement."""
    try:
        agreement = BrokerageBranchAgreement.query.filter_by(id=agr_id, branch_id=branch_id).first_or_404()
        agreement.is_active = False
        db.session.commit()
        return jsonify({'success': True, 'message': 'Agreement deactivated'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


# ---------------------------------------------------------------------------
# USER COMMISSION AGREEMENT ENDPOINTS
# ---------------------------------------------------------------------------

@organizations_bp.route('/branches/<int:branch_id>/agreements/users', methods=['GET'])
def list_user_agreements(branch_id):
    """List all user commission agreements for a branch."""
    try:
        Branch.query.get_or_404(branch_id)
        include_inactive = request.args.get('include_inactive', 'false').lower() == 'true'
        q = UserCommissionAgreement.query.filter_by(branch_id=branch_id)
        if not include_inactive:
            q = q.filter_by(is_active=True)
        agreements = q.order_by(
            UserCommissionAgreement.user_id,
            UserCommissionAgreement.transaction_type,
            UserCommissionAgreement.effective_date.desc()
        ).all()
        return jsonify({
            'success': True,
            'agreements': [a.to_dict(include_user=True) for a in agreements],
            'branch_id': branch_id,
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>/agreements/users', methods=['POST'])
def create_user_agreement(branch_id):
    """Create a new user commission agreement for a branch member."""
    try:
        Branch.query.get_or_404(branch_id)
        data = request.get_json() or {}

        required = ['user_id', 'transaction_type', 'user_percentage', 'effective_date']
        for field in required:
            if field not in data:
                return jsonify({'success': False, 'error': f'Missing field: {field}'}), 400

        if data['transaction_type'] not in ('NBS', 'RWL'):
            return jsonify({'success': False, 'error': 'transaction_type must be NBS or RWL'}), 400

        user_pct = float(data['user_percentage'])
        if not (0 <= user_pct <= 100):
            return jsonify({'success': False, 'error': 'user_percentage must be 0-100'}), 400

        from datetime import date as _date
        effective_date = _date.fromisoformat(data['effective_date'])
        end_date = _date.fromisoformat(data['end_date']) if data.get('end_date') else None

        agreement = UserCommissionAgreement(
            branch_id=branch_id,
            user_id=int(data['user_id']),
            transaction_type=data['transaction_type'],
            user_percentage=user_pct,
            effective_date=effective_date,
            end_date=end_date,
            is_active=data.get('is_active', True),
            notes=data.get('notes', ''),
            created_by=(get_current_user().id if get_current_user() else None),
        )
        db.session.add(agreement)
        db.session.commit()
        return jsonify({'success': True, 'agreement': agreement.to_dict(include_user=True)}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>/agreements/users/<int:agr_id>', methods=['PUT'])
def update_user_agreement(branch_id, agr_id):
    """Update a user commission agreement."""
    try:
        agreement = UserCommissionAgreement.query.filter_by(id=agr_id, branch_id=branch_id).first_or_404()
        data = request.get_json() or {}

        from datetime import date as _date
        if 'transaction_type' in data:
            if data['transaction_type'] not in ('NBS', 'RWL'):
                return jsonify({'success': False, 'error': 'transaction_type must be NBS or RWL'}), 400
            agreement.transaction_type = data['transaction_type']
        if 'user_percentage' in data:
            pct = float(data['user_percentage'])
            if not (0 <= pct <= 100):
                return jsonify({'success': False, 'error': 'user_percentage must be 0-100'}), 400
            agreement.user_percentage = pct
        if 'effective_date' in data:
            agreement.effective_date = _date.fromisoformat(data['effective_date'])
        if 'end_date' in data:
            agreement.end_date = _date.fromisoformat(data['end_date']) if data['end_date'] else None
        if 'is_active' in data:
            agreement.is_active = bool(data['is_active'])
        if 'notes' in data:
            agreement.notes = data['notes']

        db.session.commit()
        return jsonify({'success': True, 'agreement': agreement.to_dict(include_user=True)})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>/agreements/users/<int:agr_id>', methods=['DELETE'])
def delete_user_agreement(branch_id, agr_id):
    """Deactivate (soft-delete) a user commission agreement."""
    try:
        agreement = UserCommissionAgreement.query.filter_by(id=agr_id, branch_id=branch_id).first_or_404()
        agreement.is_active = False
        db.session.commit()
        return jsonify({'success': True, 'message': 'Agreement deactivated'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


# ---------------------------------------------------------------------------
# USER-BRANCH ASSIGNMENT ENDPOINTS
# ---------------------------------------------------------------------------

@organizations_bp.route('/users/unassigned', methods=['GET'])
def get_unassigned_users():
    """Return users not currently assigned to any branch."""
    try:
        users = User.query.filter(
            (User.branch_id == None) | (User.branch_id == 0),
            User.active == True
        ).order_by(User.id).all()
        return jsonify({
            'success': True,
            'users': [
                {
                    'id': u.id,
                    'username': u.username,
                    'email': u.email,
                    'full_name': (u.personal_info.full_name if u.personal_info else None) or u.username,
                }
                for u in users
            ]
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>/users/<int:user_id>/assign', methods=['POST'])
def assign_user_to_branch(branch_id, user_id):
    """Assign a user to a branch (sets User.branch_id and User.brokerage_id)."""
    try:
        branch = Branch.query.get_or_404(branch_id)
        user = User.query.get_or_404(user_id)
        user.branch_id = branch_id
        user.brokerage_id = branch.brokerage_id
        db.session.commit()
        return jsonify({
            'success': True,
            'message': 'User assigned to branch',
            'user_id': user_id,
            'branch_id': branch_id,
            'brokerage_id': branch.brokerage_id,
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>/users/<int:user_id>/remove', methods=['DELETE'])
def remove_user_from_branch(branch_id, user_id):
    """Remove a user from a branch (sets User.branch_id and brokerage_id to None)."""
    try:
        user = User.query.filter_by(id=user_id, branch_id=branch_id).first_or_404()
        user.branch_id = None
        user.brokerage_id = None
        db.session.commit()
        return jsonify({
            'success': True,
            'message': 'User removed from branch',
            'user_id': user_id,
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/users/<int:user_id>/commission-agreements', methods=['GET'])
def get_user_commission_agreements(user_id):
    """Return all commission agreements for a specific user across all branches."""
    try:
        get_current_user()
        User.query.get_or_404(user_id)
        include_inactive = request.args.get('include_inactive', 'false').lower() == 'true'
        q = UserCommissionAgreement.query.filter_by(user_id=user_id)
        if not include_inactive:
            q = q.filter_by(is_active=True)
        agreements = q.order_by(
            UserCommissionAgreement.effective_date.desc()
        ).all()
        result = []
        for a in agreements:
            d = a.to_dict()
            if a.branch_rel:
                d['branch_name'] = a.branch_rel.name
            result.append(d)
        return jsonify({'success': True, 'agreements': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
