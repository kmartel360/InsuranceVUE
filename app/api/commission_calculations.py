"""
Commission Calculation endpoints
Calculate, recalculate, and report on CommissionCalculation records.
"""
from flask import Blueprint, request, jsonify
from datetime import datetime, date
from marshmallow import ValidationError

from app.extensions import db
from models import CommissionCalculation, PolicyEvent, Policy, User, Branch
from app.services.commission_calculator import CommissionCalculator, CommissionCalculationError
from .schemas import CalculationRequestSchema, RecalculationRequestSchema
from .utils import register_error_handlers

_calc_schema   = CalculationRequestSchema()
_recalc_schema = RecalculationRequestSchema()

commission_calculations_bp = Blueprint('commission_calculations', __name__)
register_error_handlers(commission_calculations_bp)


@commission_calculations_bp.route('/calculate', methods=['POST'])
def calculate_commission():
    """
    Calculate commission for a policy event.

    POST /api/commissions/calculate
    Required: policy_event_id
    """
    try:
        data = _calc_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    try:
        event = PolicyEvent.query.get(data['policy_event_id'])
        if not event:
            return jsonify({'success': False, 'error': 'Policy event not found'}), 404

        calculation = CommissionCalculator.calculate_for_policy_event(
            event=event,
            user_id=data['user_id'],
            commit=True
        )
        return jsonify({
            'success': True,
            'calculation': calculation.to_dict(),
            'message': 'Commission calculated successfully'
        })
    except CommissionCalculationError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@commission_calculations_bp.route('/recalculate', methods=['POST'])
def recalculate_commissions():
    """
    Bulk recalculate commissions for a date range.

    POST /api/commissions/recalculate
    Required: start_date, end_date
    """
    try:
        data = _recalc_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    try:
        results = CommissionCalculator.recalculate_for_date_range(
            start_date=data['start_date'],
            end_date=data['end_date'],
            user_id=data['user_id'],
            branch_id=data['branch_id'],
            force=data['force']
        )
        return jsonify({
            'success': True,
            'results': results,
            'message': (
                f"Recalculation complete: {results['success']} succeeded, "
                f"{results['failed']} failed, {results['skipped']} skipped"
            )
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@commission_calculations_bp.route('/calculations/<int:calculation_id>', methods=['GET'])
def get_calculation(calculation_id):
    """Get calculation details."""
    try:
        calculation = CommissionCalculation.query.get(calculation_id)
        if not calculation:
            return jsonify({'success': False, 'error': 'Calculation not found'}), 404

        return jsonify({'success': True, 'calculation': calculation.to_dict()})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@commission_calculations_bp.route('/calculations/by-user/<int:user_id>', methods=['GET'])
def get_user_commissions(user_id):
    """
    Get user commission history.

    GET /api/commissions/calculations/by-user/5?start_date=2026-01-01&end_date=2026-01-31
    """
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({'success': False, 'error': 'User not found'}), 404

        query = CommissionCalculation.query.filter_by(calculated_by=user_id)

        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')

        if start_date:
            query = query.filter(CommissionCalculation.calculated_at >= date.fromisoformat(start_date))
        if end_date:
            query = query.filter(CommissionCalculation.calculated_at <= date.fromisoformat(end_date))

        calculations = query.order_by(CommissionCalculation.calculated_at.desc()).all()

        summary = {
            'total_policies': len(calculations),
            'total_premium': float(sum(c.premium for c in calculations)),
            'total_commission': float(sum(c.total_commission for c in calculations)),
            'total_agent_share': float(sum(c.user_amount for c in calculations))
        }

        return jsonify({
            'success': True,
            'user_id': user_id,
            'calculations': [c.to_dict() for c in calculations],
            'summary': summary
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@commission_calculations_bp.route('/calculations/by-branch/<int:branch_id>', methods=['GET'])
def get_branch_commissions(branch_id):
    """
    Get branch commission report.

    GET /api/commissions/calculations/by-branch/1?period=2026-02
    """
    try:
        branch = Branch.query.get(branch_id)
        if not branch:
            return jsonify({'success': False, 'error': 'Branch not found'}), 404

        period = request.args.get('period', datetime.now().strftime('%Y-%m'))

        events = db.session.query(PolicyEvent).join(Policy).filter(
            Policy.branch_id == branch_id,
            PolicyEvent.statement_month == period
        ).all()

        event_ids = [e.id for e in events]
        calculations = CommissionCalculation.query.filter(
            CommissionCalculation.policy_event_id.in_(event_ids)
        ).all()

        summary = {
            'total_policies': len(calculations),
            'total_premium': float(sum(c.premium for c in calculations)),
            'total_commission': float(sum(c.total_commission for c in calculations)),
            'brokerage_share': float(sum(c.brokerage_amount for c in calculations)),
            'branch_share': float(sum(c.branch_amount for c in calculations)),
            'agents_share': float(sum(c.user_amount for c in calculations))
        }

        return jsonify({
            'success': True,
            'branch_id': branch_id,
            'period': period,
            'calculations': [c.to_dict() for c in calculations],
            'summary': summary
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
