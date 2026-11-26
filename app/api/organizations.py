"""DEPRECATED(modernization): Legacy Flask Organization Management APIs.

Unregistered from ``app/api/__init__.py`` and superseded by FastAPI
``app/routers/organizations.py`` + ``app/services/organizations/``
+ ``app/schemas/organizations.py``.
Safe to delete during final legacy Flask cleanup.
"""
from flask import Blueprint, request, jsonify
from sqlalchemy import func, or_
from datetime import datetime, date
from decimal import Decimal

from app.extensions import db
from models import Brokerage, Branch, User, PolicyTerm, CommissionStructure, CommissionAllocation, PolicyTransaction, BrokerageBranchAgreement, UserCommissionAgreement
from app.services.validation_helpers import (
    validate_office_code, validate_percentage_range, ValidationError
)
from marshmallow import ValidationError as MarshmallowValidationError
from .schemas import (
    BrokerageSchema, BranchSchema,
    BrokerageBranchAgreementSchema, UserCommissionAgreementSchema,
)
from .utils import register_error_handlers, require_admin
from app.auth import get_current_user

organizations_bp = Blueprint('organizations', __name__, url_prefix='/organizations')

# Register error handlers
register_error_handlers(organizations_bp)

_brokerage_schema = BrokerageSchema()
_brokerages_schema = BrokerageSchema(many=True)
_branch_schema = BranchSchema()
_branches_schema = BranchSchema(many=True)
_brokerage_agreement_schema = BrokerageBranchAgreementSchema()
_brokerage_agreements_schema = BrokerageBranchAgreementSchema(many=True)


# ============================================================================
# BROKERAGE ENDPOINTS
# ============================================================================

@organizations_bp.route('/brokerages', methods=['POST'])
def create_brokerage():
    err = require_admin()
    if err:
        return err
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
        data = request.get_json() or {}
        
        # Handle 'address' alias
        if 'address' in data and 'address_line1' not in data:
            data['address_line1'] = data.pop('address')
        
        try:
            brokerage = _brokerage_schema.load(data)
        except MarshmallowValidationError as err:
            return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422
        
        db.session.add(brokerage)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'brokerage': _brokerage_schema.dump(brokerage),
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
            'brokerages': _brokerages_schema.dump(brokerages),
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
            'brokerage': _brokerage_schema.dump(brokerage),
            'stats': stats
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/brokerages/<int:brokerage_id>', methods=['PUT'])
def update_brokerage(brokerage_id):
    err = require_admin()
    if err:
        return err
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
        
        data = request.get_json() or {}
        
        # Handle 'address' alias
        if 'address' in data and 'address_line1' not in data:
            data['address_line1'] = data.pop('address')
        
        try:
            _brokerage_schema.load(data, instance=brokerage, partial=True)
        except MarshmallowValidationError as err:
            return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'brokerage': _brokerage_schema.dump(brokerage),
            'message': 'Brokerage updated successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/brokerages/<int:brokerage_id>', methods=['DELETE'])
def delete_brokerage(brokerage_id):
    err = require_admin()
    if err:
        return err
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
    err = require_admin()
    if err:
        return err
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
        data = request.get_json() or {}

        try:
            branch = _branch_schema.load(data)
        except MarshmallowValidationError as err:
            return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

        # Format validation for office_code (beyond length check in schema)
        try:
            validate_office_code(branch.office_code)
        except ValidationError as e:
            return jsonify({'success': False, 'error': str(e)}), 400

        # Check for duplicate office code
        if Branch.query.filter_by(office_code=branch.office_code).first():
            return jsonify({'success': False, 'error': f"Branch with office code '{branch.office_code}' already exists"}), 409

        # Verify brokerage exists
        if not Brokerage.query.get(branch.brokerage_id):
            return jsonify({'success': False, 'error': 'Brokerage not found'}), 404

        db.session.add(branch)
        db.session.commit()

        return jsonify({
            'success': True,
            'branch': _branch_schema.dump(branch),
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
            'branches': _branches_schema.dump(branches),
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
            'total_policies': branch.policy_terms.count()
        }
        
        # Calculate monthly premium (current month)
        from datetime import datetime
        current_month = datetime.now().strftime('%Y-%m')
        from models import PolicyTransaction
        monthly_premium = db.session.query(func.sum(PolicyTransaction.premium)).filter(
            PolicyTransaction.policy_id.in_([p.id for p in branch.policy_terms.all()]),
            PolicyTransaction.statement_month == current_month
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
            'branch': _branch_schema.dump(branch),
            'brokerage': _brokerage_schema.dump(branch.brokerage),
            'users': users,
            'stats': stats,
            'brokerage_agreements': [
                _brokerage_agreement_schema.dump(a) for a in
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
    err = require_admin()
    if err:
        return err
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
        
        data = request.get_json() or {}
        
        try:
            _branch_schema.load(data, instance=branch, partial=True)
        except MarshmallowValidationError as err:
            return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'branch': _branch_schema.dump(branch),
            'message': 'Branch updated successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>', methods=['DELETE'])
def delete_branch(branch_id):
    err = require_admin()
    if err:
        return err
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
        policy_count = PolicyTerm.query.filter_by(branch_id=branch_id).count()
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
        
        # Query policy transactions for this branch in the period
        from models import PolicyTransaction
        events = db.session.query(PolicyTransaction).join(PolicyTerm).filter(
            PolicyTerm.branch_id == branch_id,
            PolicyTransaction.statement_month == period
        ).all()
        tx_ids = [e.id for e in events]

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

        allocs = CommissionAllocation.query.filter(
            CommissionAllocation.transaction_id.in_(tx_ids)
        ).all() if tx_ids else []

        for alloc in allocs:
            if alloc.recipient_type == 'brokerage':
                metrics['brokerage_share'] += float(alloc.amount)
            elif alloc.recipient_type == 'branch':
                metrics['branch_share'] += float(alloc.amount)
            elif alloc.recipient_type == 'agent':
                metrics['agents_share'] += float(alloc.amount)
        metrics['total_commission'] = (
            metrics['brokerage_share'] + metrics['branch_share'] + metrics['agents_share']
        )

        # Top agents: group agent allocations by recipient_id
        agent_performance = {}
        txs_by_id = {tx.id: tx for tx in PolicyTransaction.query.filter(
            PolicyTransaction.id.in_(tx_ids)
        ).all()} if tx_ids else {}
        for alloc in allocs:
            if alloc.recipient_type != 'agent' or not alloc.recipient_id:
                continue
            uid = alloc.recipient_id
            tx = txs_by_id.get(alloc.transaction_id)
            if uid not in agent_performance:
                agent_performance[uid] = {'policies': 0, 'premium': 0.0, 'commission': 0.0}
            agent_performance[uid]['policies'] += 1
            agent_performance[uid]['premium'] += float(tx.premium or 0) if tx else 0.0
            agent_performance[uid]['commission'] += float(alloc.amount)
        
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
            'agreements': _brokerage_agreements_schema.dump(agreements),
            'branch_id': branch_id,
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>/agreements/brokerage', methods=['POST'])
def create_brokerage_agreement(branch_id):
    """Create a new brokerage-branch commission agreement."""
    err = require_admin()
    if err:
        return err
    try:
        branch = Branch.query.get_or_404(branch_id)
        data = request.get_json() or {}

        data['brokerage_id'] = branch.brokerage_id
        data['branch_id'] = branch_id

        try:
            agreement = _brokerage_agreement_schema.load(data)
        except MarshmallowValidationError as err:
            return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

        agreement.created_by = (get_current_user().id if get_current_user() else None)
        db.session.add(agreement)
        db.session.commit()
        return jsonify({'success': True, 'agreement': _brokerage_agreement_schema.dump(agreement)}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>/agreements/brokerage/<int:agr_id>', methods=['PUT'])
def update_brokerage_agreement(branch_id, agr_id):
    """Update a brokerage-branch commission agreement."""
    err = require_admin()
    if err:
        return err
    try:
        agreement = BrokerageBranchAgreement.query.filter_by(id=agr_id, branch_id=branch_id).first_or_404()
        data = request.get_json() or {}

        try:
            _brokerage_agreement_schema.load(data, instance=agreement, partial=True)
        except MarshmallowValidationError as err:
            return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

        db.session.commit()
        return jsonify({'success': True, 'agreement': _brokerage_agreement_schema.dump(agreement)})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>/agreements/brokerage/<int:agr_id>', methods=['DELETE'])
def delete_brokerage_agreement(branch_id, agr_id):
    """Deactivate (soft-delete) a brokerage-branch commission agreement."""
    err = require_admin()
    if err:
        return err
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
    err = require_admin()
    if err:
        return err
    try:
        Branch.query.get_or_404(branch_id)
        data = request.get_json() or {}

        data['branch_id'] = branch_id

        try:
            agreement = UserCommissionAgreementSchema().load(data)
        except MarshmallowValidationError as err:
            return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

        agreement.created_by = (get_current_user().id if get_current_user() else None)
        db.session.add(agreement)
        db.session.commit()
        return jsonify({'success': True, 'agreement': agreement.to_dict(include_user=True)}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>/agreements/users/<int:agr_id>', methods=['PUT'])
def update_user_agreement(branch_id, agr_id):
    """Update a user commission agreement."""
    err = require_admin()
    if err:
        return err
    try:
        agreement = UserCommissionAgreement.query.filter_by(id=agr_id, branch_id=branch_id).first_or_404()
        data = request.get_json() or {}

        try:
            UserCommissionAgreementSchema().load(data, instance=agreement, partial=True)
        except MarshmallowValidationError as err:
            return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

        db.session.commit()
        return jsonify({'success': True, 'agreement': agreement.to_dict(include_user=True)})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@organizations_bp.route('/branches/<int:branch_id>/agreements/users/<int:agr_id>', methods=['DELETE'])
def delete_user_agreement(branch_id, agr_id):
    """Deactivate (soft-delete) a user commission agreement."""
    err = require_admin()
    if err:
        return err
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
    err = require_admin()
    if err:
        return err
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
    err = require_admin()
    if err:
        return err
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
