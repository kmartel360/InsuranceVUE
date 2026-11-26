"""
DEPRECATED(modernization): Legacy Commission Structure endpoints.

Superseded by BrokerageBranchAgreement + UserCommissionAgreement in
``app/routers/organizations.py``. Retained temporarily for legacy reference only
and locked down behind ``commissions.manage`` IAM permission.
"""
from flask import Blueprint, g, request, jsonify
from sqlalchemy import or_
from decimal import Decimal
from marshmallow import ValidationError

from app.extensions import db
from models import CommissionStructure
from app.services.auth.permissions import user_has_permission
from app.services.auth.rbac import user_is_admin
from app.services.commission_calculator import CommissionCalculator
from .schemas import CommissionStructureInputSchema, CommissionStructureUpdateSchema, PreviewCalculationSchema
from .utils import register_error_handlers

_create_schema  = CommissionStructureInputSchema()
_update_schema  = CommissionStructureUpdateSchema()
_preview_schema = PreviewCalculationSchema()

commission_structures_bp = Blueprint('commission_structures', __name__)
register_error_handlers(commission_structures_bp)


@commission_structures_bp.before_request
def _require_commissions_manage():
    if request.method == 'OPTIONS':
        return None
    user = getattr(g, 'current_user', None)
    if user is None:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    if not (user_is_admin(user) or user_has_permission(user, 'commissions.manage')):
        return jsonify({
            'success': False,
            'error': 'Forbidden',
            'required_permission': 'commissions.manage',
        }), 403
    return None


@commission_structures_bp.route('/structures', methods=['POST'])
def create_structure():
    """
    Create a new commission structure

    POST /api/commissions/structures

    Request Body:
    {
        "code": "AGENT_BONUS",
        "name": "Agent Bonus Structure",
        "brokerage_percentage": 5.00,
        "branch_percentage": 15.00,
        "user_percentage": 80.00,
        "transaction_types": "NBS,RWL",
        "effective_date": "2026-03-01",
        "end_date": null,
        "user_id": 5,
        "branch_id": null,
        "is_active": true,
        "is_default": false,
        "notes": "Special bonus structure for top performers"
    }
    """
    try:
        data = _create_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    existing = CommissionStructure.query.filter_by(code=data['code']).first()
    if existing:
        return jsonify({'success': False, 'error': f"Structure with code '{data['code']}' already exists"}), 409

    structure = CommissionStructure(**data)
    try:
        db.session.add(structure)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

    return jsonify({
        'success': True,
        'structure': structure.to_dict(),
        'message': 'Commission structure created successfully'
    }), 201


@commission_structures_bp.route('/structures', methods=['GET'])
def list_structures():
    """
    List all commission structures with filtering

    GET /api/commissions/structures?is_active=true&user_id=5&branch_id=1
    """
    try:
        query = CommissionStructure.query

        is_active = request.args.get('is_active')
        if is_active is not None:
            query = query.filter_by(is_active=is_active.lower() == 'true')

        is_default = request.args.get('is_default')
        if is_default is not None:
            query = query.filter_by(is_default=is_default.lower() == 'true')

        user_id = request.args.get('user_id', type=int)
        if user_id:
            query = query.filter_by(user_id=user_id)

        branch_id = request.args.get('branch_id', type=int)
        if branch_id:
            query = query.filter_by(branch_id=branch_id)

        search = request.args.get('search')
        if search:
            query = query.filter(
                or_(
                    CommissionStructure.code.ilike(f'%{search}%'),
                    CommissionStructure.name.ilike(f'%{search}%')
                )
            )

        structures = query.order_by(CommissionStructure.created_at.desc()).all()

        return jsonify({
            'success': True,
            'structures': [s.to_dict() for s in structures],
            'count': len(structures)
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@commission_structures_bp.route('/structures/<int:structure_id>', methods=['GET'])
def get_structure(structure_id):
    """Get commission structure details with usage stats."""
    try:
        structure = CommissionStructure.query.get(structure_id)
        if not structure:
            return jsonify({'success': False, 'error': 'Structure not found'}), 404

        # CommissionStructure is no longer the direct calculation unit; splits are
        # now in CommissionAllocation.agreement_snapshot.
        usage_stats = {
            'total_calculations': 0,
            'last_used': None,
            'total_commission': 0.0,
        }

        return jsonify({
            'success': True,
            'structure': structure.to_dict(),
            'usage_stats': usage_stats
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@commission_structures_bp.route('/structures/<int:structure_id>', methods=['PUT'])
def update_structure(structure_id):
    """Update commission structure."""
    try:
        structure = CommissionStructure.query.get(structure_id)
        if not structure:
            return jsonify({'success': False, 'error': 'Structure not found'}), 404

        try:
            data = _update_schema.load(request.get_json() or {})
        except ValidationError as err:
            return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

        # If percentages are partially provided, fill gaps from existing values before validating sum.
        pct_fields = ('brokerage_percentage', 'branch_percentage', 'user_percentage')
        if any(f in data for f in pct_fields):
            merged = {
                f: data.get(f, getattr(structure, f))
                for f in pct_fields
            }
            total = sum(merged.values())
            if total != Decimal('100.00'):
                return jsonify({'success': False, 'error': f'brokerage + branch + user percentages must sum exactly to 100 (got {total}).'}), 422
            data.update(merged)

        effective_date = data.get('effective_date', structure.effective_date)
        end_date = data.get('end_date', structure.end_date)
        if effective_date and end_date and end_date < effective_date:
            return jsonify({
                'success': False,
                'error': 'end_date must be on or after effective_date.',
            }), 422

        for field, value in data.items():
            setattr(structure, field, value)

        try:
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'error': str(e)}), 500

        return jsonify({
            'success': True,
            'structure': structure.to_dict(),
            'message': 'Structure updated successfully'
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@commission_structures_bp.route('/structures/<int:structure_id>', methods=['DELETE'])
def deactivate_structure(structure_id):
    """Deactivate commission structure (soft delete)."""
    try:
        structure = CommissionStructure.query.get(structure_id)
        if not structure:
            return jsonify({'success': False, 'error': 'Structure not found'}), 404

        structure.is_active = False
        db.session.commit()

        return jsonify({
            'success': True,
            'message': 'Structure deactivated successfully'
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@commission_structures_bp.route('/structures/preview', methods=['POST'])
def preview_calculation():
    """Preview commission calculation without saving."""
    try:
        data = _preview_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    structure = CommissionStructure.query.get(data['structure_id'])
    if not structure:
        return jsonify({'success': False, 'error': 'Structure not found'}), 404

    preview = CommissionCalculator.preview_calculation(
        premium=data['premium'],
        commission_rate=data['commission_rate'],
        structure=structure
    )
    return jsonify({'success': True, 'preview': preview})
