"""
Commission Agreement endpoints
CRUD, conflict checking, and end-dating for CommissionCompanyAgreement records.
"""
from flask import Blueprint, request, jsonify
from sqlalchemy import or_
from datetime import date
from decimal import Decimal

from app.extensions import db
from models import CommissionCompanyAgreement
from app.services.company_agreement_service import CompanyAgreementService, CompanyAgreementError
from .utils import register_error_handlers

commission_agreements_bp = Blueprint('commission_agreements', __name__)
register_error_handlers(commission_agreements_bp)

# Shared helper: serialize an agreement to dict
def _agreement_dict(a):
    return {
        'id': a.id,
        'insurance_company_id': a.insurance_company_id,
        'line_of_business_id': a.line_of_business_id,
        'label': a.label,
        'commission_rate': float(a.commission_rate),
        'effective_date': a.effective_date.isoformat(),
        'end_date': a.end_date.isoformat() if a.end_date else None,
        'transaction_types': a.transaction_types,
        'priority': a.priority,
        'notes': a.notes,
    }


@commission_agreements_bp.route('/agreements', methods=['POST'])
def create_agreement():
    """
    Create a new company commission agreement.

    POST /api/commissions/agreements

    Required fields: insurance_company_id, line_of_business_id, commission_rate, effective_date
    """
    try:
        data = request.get_json()

        required = ['insurance_company_id', 'line_of_business_id', 'commission_rate', 'effective_date']
        for field in required:
            if not data.get(field):
                return jsonify({'success': False, 'error': f'{field} is required'}), 400

        agreement = CompanyAgreementService.create_agreement(
            insurance_company_id=data['insurance_company_id'],
            line_of_business_id=data['line_of_business_id'],
            commission_rate=Decimal(str(data['commission_rate'])),
            effective_date=date.fromisoformat(data['effective_date']),
            label=data.get('label'),
            transaction_types=data.get('transaction_types'),
            end_date=date.fromisoformat(data['end_date']) if data.get('end_date') else None,
            priority=data.get('priority', 1),
            notes=data.get('notes'),
            check_conflicts=data.get('check_conflicts', False),
            commit=True
        )

        return jsonify({
            'success': True,
            'agreement': agreement.to_dict() if hasattr(agreement, 'to_dict') else _agreement_dict(agreement),
            'message': 'Agreement created successfully'
        }), 201

    except CompanyAgreementError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@commission_agreements_bp.route('/agreements', methods=['GET'])
def list_agreements():
    """
    List all company agreements with filtering.

    GET /api/commissions/agreements?insurance_company_id=1&line_of_business_id=2&is_active=true
    """
    try:
        insurance_company_id = request.args.get('insurance_company_id', type=int)
        line_of_business_id = request.args.get('line_of_business_id', type=int)
        is_active = request.args.get('is_active')

        if is_active and is_active.lower() == 'true':
            if insurance_company_id:
                agreements = CompanyAgreementService.get_active_agreements(
                    insurance_company_id=insurance_company_id,
                    line_of_business_id=line_of_business_id
                )
            else:
                today = date.today()
                agreements = CommissionCompanyAgreement.query.filter(
                    CommissionCompanyAgreement.effective_date <= today,
                    or_(
                        CommissionCompanyAgreement.end_date.is_(None),
                        CommissionCompanyAgreement.end_date >= today
                    )
                ).all()
        else:
            query = CommissionCompanyAgreement.query

            if insurance_company_id:
                query = query.filter_by(insurance_company_id=insurance_company_id)

            if line_of_business_id:
                query = query.filter_by(line_of_business_id=line_of_business_id)

            agreements = query.order_by(
                CommissionCompanyAgreement.effective_date.desc()
            ).all()

        return jsonify({
            'success': True,
            'agreements': [_agreement_dict(a) for a in agreements],
            'count': len(agreements)
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@commission_agreements_bp.route('/agreements/<int:agreement_id>', methods=['GET'])
def get_agreement(agreement_id):
    """Get agreement details."""
    try:
        agreement = CommissionCompanyAgreement.query.get(agreement_id)
        if not agreement:
            return jsonify({'success': False, 'error': 'Agreement not found'}), 404

        return jsonify({'success': True, 'agreement': _agreement_dict(agreement)})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@commission_agreements_bp.route('/agreements/<int:agreement_id>', methods=['PUT'])
def update_agreement(agreement_id):
    """Update company agreement."""
    try:
        data = request.get_json()

        update_params = {'agreement_id': agreement_id, 'commit': True}

        if 'commission_rate' in data:
            update_params['commission_rate'] = Decimal(str(data['commission_rate']))
        if 'line_of_business_id' in data:
            update_params['line_of_business_id'] = data['line_of_business_id']
        if 'effective_date' in data:
            update_params['effective_date'] = date.fromisoformat(data['effective_date'])
        if 'end_date' in data:
            update_params['end_date'] = date.fromisoformat(data['end_date']) if data['end_date'] else None
        if 'transaction_types' in data:
            update_params['transaction_types'] = data['transaction_types']
        if 'priority' in data:
            update_params['priority'] = data['priority']
        if 'notes' in data:
            update_params['notes'] = data['notes']
        if 'label' in data:
            update_params['label'] = data['label']

        update_params['check_conflicts'] = data.get('check_conflicts', True)

        agreement = CompanyAgreementService.update_agreement(**update_params)

        return jsonify({
            'success': True,
            'agreement': _agreement_dict(agreement),
            'message': 'Agreement updated successfully'
        })

    except CompanyAgreementError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@commission_agreements_bp.route('/agreements/<int:agreement_id>', methods=['DELETE'])
def delete_agreement(agreement_id):
    """Hard-delete a commission agreement. Clears FK references first."""
    try:
        CompanyAgreementService.delete(agreement_id, commit=True)
        return jsonify({'success': True, 'message': 'Agreement deleted'})
    except CompanyAgreementError as e:
        return jsonify({'success': False, 'error': str(e)}), 404
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@commission_agreements_bp.route('/agreements/<int:agreement_id>/end', methods=['PUT'])
def end_agreement(agreement_id):
    """End a company agreement by setting an end_date."""
    try:
        data = request.get_json()

        if not data.get('end_date'):
            return jsonify({'success': False, 'error': 'end_date is required'}), 400

        agreement = CompanyAgreementService.end_agreement(
            agreement_id=agreement_id,
            end_date=date.fromisoformat(data['end_date']),
            notes=data.get('notes'),
            commit=True
        )

        return jsonify({
            'success': True,
            'agreement': {'id': agreement.id, 'end_date': agreement.end_date.isoformat()},
            'message': 'Agreement ended successfully'
        })

    except CompanyAgreementError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@commission_agreements_bp.route('/agreements/conflicts', methods=['POST'])
def check_conflicts():
    """Check for conflicting agreements."""
    try:
        data = request.get_json()

        required = ['insurance_company_id', 'line_of_business_id', 'effective_date']
        for field in required:
            if not data.get(field):
                return jsonify({'success': False, 'error': f'{field} is required'}), 400

        conflicts = CompanyAgreementService.find_conflicts(
            insurance_company_id=data['insurance_company_id'],
            line_of_business_id=data['line_of_business_id'],
            effective_date=date.fromisoformat(data['effective_date']),
            end_date=date.fromisoformat(data['end_date']) if data.get('end_date') else None,
            transaction_types=data.get('transaction_types'),
            exclude_id=data.get('exclude_agreement_id')
        )

        return jsonify({
            'success': True,
            'has_conflicts': len(conflicts) > 0,
            'conflicts': [_agreement_dict(c) for c in conflicts]
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
