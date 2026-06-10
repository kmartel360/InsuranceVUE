"""
Commission Structure endpoints
CRUD + preview calculation for CommissionStructure records.
"""
from flask import Blueprint, request, jsonify
from sqlalchemy import or_
from datetime import date
from decimal import Decimal

from app.extensions import db
from models import CommissionStructure, CommissionCalculation
from app.services.commission_calculator import CommissionCalculator
from app.services.validation_helpers import (
    validate_commission_percentages, validate_transaction_types,
    validate_date_range, ValidationError,
)
from .utils import register_error_handlers

commission_structures_bp = Blueprint('commission_structures', __name__)
register_error_handlers(commission_structures_bp)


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
        data = request.get_json()

        if not data.get('code'):
            return jsonify({'success': False, 'error': 'Code is required'}), 400

        if not data.get('name'):
            return jsonify({'success': False, 'error': 'Name is required'}), 400

        try:
            validate_commission_percentages(
                Decimal(str(data.get('brokerage_percentage', 0))),
                Decimal(str(data.get('branch_percentage', 0))),
                Decimal(str(data.get('user_percentage', 0)))
            )
        except ValidationError as e:
            return jsonify({'success': False, 'error': str(e)}), 400

        if data.get('transaction_types'):
            try:
                validate_transaction_types(
                    data['transaction_types'],
                    ['NBS', 'RWL', 'END', 'CNC', 'CHG']
                )
            except ValidationError as e:
                return jsonify({'success': False, 'error': str(e)}), 400

        effective_date = data.get('effective_date')
        end_date = data.get('end_date')
        if effective_date and end_date:
            try:
                validate_date_range(
                    date.fromisoformat(effective_date),
                    date.fromisoformat(end_date)
                )
            except ValidationError as e:
                return jsonify({'success': False, 'error': str(e)}), 400

        existing = CommissionStructure.query.filter_by(code=data['code']).first()
        if existing:
            return jsonify({'success': False, 'error': f"Structure with code '{data['code']}' already exists"}), 400

        structure = CommissionStructure(
            code=data['code'],
            name=data['name'],
            description=data.get('description'),
            brokerage_percentage=Decimal(str(data.get('brokerage_percentage', 10))),
            branch_percentage=Decimal(str(data.get('branch_percentage', 25))),
            user_percentage=Decimal(str(data.get('user_percentage', 65))),
            transaction_types=data.get('transaction_types'),
            effective_date=date.fromisoformat(effective_date) if effective_date else None,
            end_date=date.fromisoformat(end_date) if end_date else None,
            user_id=data.get('user_id'),
            branch_id=data.get('branch_id'),
            is_active=data.get('is_active', True),
            is_default=data.get('is_default', False),
            notes=data.get('notes')
        )

        db.session.add(structure)
        db.session.commit()

        return jsonify({
            'success': True,
            'structure': structure.to_dict(),
            'message': 'Commission structure created successfully'
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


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

        calculations = CommissionCalculation.query.filter_by(
            commission_structure_id=structure_id
        ).all()

        usage_stats = {
            'total_calculations': len(calculations),
            'last_used': max([c.calculated_at for c in calculations]).date().isoformat() if calculations else None,
            'total_commission': float(sum(c.total_commission for c in calculations))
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

        data = request.get_json()

        brokerage = Decimal(str(data.get('brokerage_percentage', structure.brokerage_percentage)))
        branch = Decimal(str(data.get('branch_percentage', structure.branch_percentage)))
        user = Decimal(str(data.get('user_percentage', structure.user_percentage)))

        try:
            validate_commission_percentages(brokerage, branch, user)
        except ValidationError as e:
            return jsonify({'success': False, 'error': str(e)}), 400

        updatable_fields = [
            'name', 'description', 'brokerage_percentage', 'branch_percentage',
            'user_percentage', 'transaction_types', 'effective_date', 'end_date',
            'is_active', 'is_default', 'notes'
        ]

        for field in updatable_fields:
            if field in data:
                if field in ['brokerage_percentage', 'branch_percentage', 'user_percentage']:
                    setattr(structure, field, Decimal(str(data[field])))
                elif field in ['effective_date', 'end_date'] and data[field]:
                    setattr(structure, field, date.fromisoformat(data[field]))
                else:
                    setattr(structure, field, data[field])

        db.session.commit()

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
        data = request.get_json()

        if not data.get('structure_id'):
            return jsonify({'success': False, 'error': 'Structure ID is required'}), 400

        structure = CommissionStructure.query.get(data['structure_id'])
        if not structure:
            return jsonify({'success': False, 'error': 'Structure not found'}), 404

        premium = Decimal(str(data.get('premium', 0)))
        rate = Decimal(str(data.get('commission_rate', 0)))

        preview = CommissionCalculator.preview_calculation(
            premium=premium,
            commission_rate=rate,
            structure=structure
        )

        return jsonify({
            'success': True,
            'preview': preview
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
