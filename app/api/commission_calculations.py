"""
DEPRECATED(modernization): Legacy Commission Calculation endpoints.

Calculates/recalculates legacy ``PolicyTransaction`` / ``CommissionAllocation``
records (superseded by policy rewrite ledgers). Retained temporarily and locked
down behind ``commissions.manage`` IAM permission.
"""
from flask import Blueprint, g, request, jsonify
from datetime import datetime, date
from marshmallow import ValidationError
from sqlalchemy import or_

from app.extensions import db
from models import CommissionAllocation, PolicyTransaction, PolicyTerm, User, Branch
from app.services.auth.permissions import user_has_permission
from app.services.auth.rbac import user_is_admin
from app.services.commission_calculator import CommissionCalculator, CommissionCalculationError
from .schemas import CalculationRequestSchema, RecalculationRequestSchema
from .utils import register_error_handlers

_calc_schema   = CalculationRequestSchema()
_recalc_schema = RecalculationRequestSchema()

commission_calculations_bp = Blueprint('commission_calculations', __name__)
register_error_handlers(commission_calculations_bp)


@commission_calculations_bp.before_request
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


def _alloc_to_dict(alloc: CommissionAllocation) -> dict:
    return {
        'id': alloc.id,
        'transaction_id': alloc.transaction_id,
        'recipient_type': alloc.recipient_type,
        'recipient_id': alloc.recipient_id,
        'percentage': float(alloc.percentage),
        'amount': float(alloc.amount),
        'allow_chargeback': alloc.allow_chargeback,
        'agreement_snapshot': alloc.agreement_snapshot,
        'calculated_at': alloc.calculated_at.isoformat() if alloc.calculated_at else None,
        'calculated_by': alloc.calculated_by,
    }


def _transaction_calculation_dict(tx: PolicyTransaction) -> dict:
    """Return a transaction with its three allocation rows as a unified dict."""
    allocs = {a.recipient_type: a for a in tx.allocations}
    return {
        'transaction_id': tx.id,
        'policy_id': tx.policy_id,
        'policy_number': tx.policy_number,
        'transaction_type': tx.transaction_type,
        'transaction_date': tx.transaction_date.isoformat() if tx.transaction_date else None,
        'statement_month': tx.statement_month,
        'premium': float(tx.premium) if tx.premium is not None else None,
        'commission_rate': float(tx.commission_rate) if tx.commission_rate is not None else None,
        'gross_commission': float(tx.gross_commission) if tx.gross_commission is not None else None,
        'actual_commission': float(tx.actual_commission) if tx.actual_commission is not None else None,
        'status': tx.status,
        'allocations': {k: _alloc_to_dict(v) for k, v in allocs.items()},
        'brokerage_amount': float(allocs['brokerage'].amount) if 'brokerage' in allocs else None,
        'branch_amount': float(allocs['branch'].amount) if 'branch' in allocs else None,
        'agent_amount': float(allocs['agent'].amount) if 'agent' in allocs else None,
    }


@commission_calculations_bp.route('/calculate', methods=['POST'])
def calculate_commission():
    """
    Calculate commission for a policy transaction.

    POST /api/commissions/calculate
    Accepts: transaction_id (preferred) or policy_event_id (backward compat)
    """
    try:
        data = _calc_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    try:
        tx_id = data.get('transaction_id') or data.get('policy_event_id')
        transaction = PolicyTransaction.query.get(tx_id)
        if not transaction:
            return jsonify({'success': False, 'error': 'Policy transaction not found'}), 404

        CommissionCalculator.calculate_for_transaction(
            transaction=transaction,
            user_id=data.get('user_id'),
            commit=True,
        )
        return jsonify({
            'success': True,
            'calculation': _transaction_calculation_dict(transaction),
            'message': 'Commission calculated successfully',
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
            user_id=data.get('user_id'),
            branch_id=data.get('branch_id'),
            force=data.get('force', False),
        )
        return jsonify({
            'success': True,
            'results': results,
            'message': (
                f"Recalculation complete: {results['success']} succeeded, "
                f"{results['failed']} failed, {results['skipped']} skipped"
            ),
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@commission_calculations_bp.route('/calculations/<int:transaction_id>', methods=['GET'])
def get_calculation(transaction_id):
    """Get calculation details for a transaction (by transaction_id)."""
    try:
        transaction = PolicyTransaction.query.get(transaction_id)
        if not transaction:
            return jsonify({'success': False, 'error': 'Transaction not found'}), 404

        return jsonify({'success': True, 'calculation': _transaction_calculation_dict(transaction)})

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

        query = CommissionAllocation.query.filter_by(
            recipient_type='agent',
            recipient_id=user_id,
        )

        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        if start_date:
            query = query.filter(CommissionAllocation.calculated_at >= date.fromisoformat(start_date))
        if end_date:
            query = query.filter(CommissionAllocation.calculated_at <= date.fromisoformat(end_date))

        allocs = query.order_by(CommissionAllocation.calculated_at.desc()).all()

        # Fetch corresponding transactions for premium/rate context
        tx_ids = [a.transaction_id for a in allocs]
        txs = {tx.id: tx for tx in PolicyTransaction.query.filter(PolicyTransaction.id.in_(tx_ids)).all()}

        summary = {
            'total_policies': len(allocs),
            'total_premium': float(sum(txs[a.transaction_id].premium or 0 for a in allocs if a.transaction_id in txs)),
            'total_commission': float(sum(txs[a.transaction_id].gross_commission or 0 for a in allocs if a.transaction_id in txs)),
            'total_agent_share': float(sum(a.amount for a in allocs)),
        }

        return jsonify({
            'success': True,
            'user_id': user_id,
            'calculations': [_alloc_to_dict(a) for a in allocs],
            'summary': summary,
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

        transactions = PolicyTransaction.query.filter(
            PolicyTransaction.branch_id == branch_id,
            PolicyTransaction.statement_month == period,
        ).all()

        tx_ids = [tx.id for tx in transactions]
        allocs = CommissionAllocation.query.filter(
            CommissionAllocation.transaction_id.in_(tx_ids),
        ).all()

        def _sum_type(rtype):
            return float(sum(a.amount for a in allocs if a.recipient_type == rtype))

        summary = {
            'total_policies': len(transactions),
            'total_premium': float(sum(tx.premium or 0 for tx in transactions)),
            'total_commission': float(sum(tx.gross_commission or 0 for tx in transactions)),
            'brokerage_share': _sum_type('brokerage'),
            'branch_share': _sum_type('branch'),
            'agents_share': _sum_type('agent'),
        }

        return jsonify({
            'success': True,
            'branch_id': branch_id,
            'period': period,
            'calculations': [_transaction_calculation_dict(tx) for tx in transactions],
            'summary': summary,
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
