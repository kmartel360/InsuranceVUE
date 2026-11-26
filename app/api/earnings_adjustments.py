"""
DEPRECATED(modernization): Replaced by ``app/routers/commissions.py`` (FastAPI)
and ``app/services/commissions/earnings_adjustment_service.py``.

``adj_bp`` is no longer registered and will be deleted once legacy cleanup
completes.
"""
from flask import Blueprint, jsonify, request, g
from decimal import Decimal, InvalidOperation

import models
from app.extensions import db
from app.api.utils import register_error_handlers

adj_bp = Blueprint('earnings_adjustments', __name__, url_prefix='/earnings-adjustments')
register_error_handlers(adj_bp)


def _adj_to_dict(adj: models.EarningsAdjustment) -> dict:
    return {
        'id':            adj.id,
        'payment_month': adj.payment_month,
        'amount':        float(adj.amount),
        'description':   adj.description,
        'created_by':    adj.created_by,
        'created_at':    adj.created_at.isoformat() if adj.created_at else None,
        'updated_at':    adj.updated_at.isoformat() if adj.updated_at else None,
    }


def _operator() -> str | None:
    """Best-effort operator label from request headers or session."""
    for header in ('X-Operator', 'X-User'):
        v = request.headers.get(header)
        if v:
            return v
    user = getattr(g, 'current_user', None)
    if user:
        return getattr(user, 'email', None) or str(user)
    return None


# ── List / create ────────────────────────────────────────────────────────────

@adj_bp.route('', methods=['GET'])
def list_adjustments():
    """List adjustments, optionally filtered by payment_month or fiscal_year."""
    payment_month = request.args.get('payment_month')        # YYYY-MM
    fiscal_year   = request.args.get('fiscal_year', type=int)

    q = db.session.query(models.EarningsAdjustment)

    if payment_month:
        q = q.filter(models.EarningsAdjustment.payment_month == payment_month)
    elif fiscal_year:
        # Fiscal year Y covers payment months Jan Y – Dec Y
        months = [f"{fiscal_year}-{m:02d}" for m in range(1, 13)]
        q = q.filter(models.EarningsAdjustment.payment_month.in_(months))

    adjs = q.order_by(
        models.EarningsAdjustment.payment_month,
        models.EarningsAdjustment.id,
    ).all()
    return jsonify({'success': True, 'data': [_adj_to_dict(a) for a in adjs]})


@adj_bp.route('', methods=['POST'])
def create_adjustment():
    body = request.get_json(silent=True) or {}

    payment_month = (body.get('payment_month') or '').strip()
    if not payment_month or len(payment_month) != 7 or payment_month[4] != '-':
        return jsonify({'success': False, 'error': 'payment_month must be YYYY-MM'}), 422

    raw_amount = body.get('amount')
    try:
        amount = Decimal(str(raw_amount))
    except (InvalidOperation, TypeError):
        return jsonify({'success': False, 'error': 'amount must be a number'}), 422

    adj = models.EarningsAdjustment(
        payment_month=payment_month,
        amount=amount,
        description=(body.get('description') or '').strip() or None,
        created_by=_operator(),
    )
    db.session.add(adj)
    db.session.commit()
    return jsonify({'success': True, 'data': _adj_to_dict(adj)}), 201


# ── Single record ────────────────────────────────────────────────────────────

@adj_bp.route('/<int:adj_id>', methods=['GET'])
def get_adjustment(adj_id: int):
    adj = db.session.get(models.EarningsAdjustment, adj_id)
    if not adj:
        return jsonify({'success': False, 'error': 'Not found'}), 404
    return jsonify({'success': True, 'data': _adj_to_dict(adj)})


@adj_bp.route('/<int:adj_id>', methods=['PUT'])
def update_adjustment(adj_id: int):
    adj = db.session.get(models.EarningsAdjustment, adj_id)
    if not adj:
        return jsonify({'success': False, 'error': 'Not found'}), 404

    body = request.get_json(silent=True) or {}

    if 'payment_month' in body:
        pm = (body['payment_month'] or '').strip()
        if not pm or len(pm) != 7 or pm[4] != '-':
            return jsonify({'success': False, 'error': 'payment_month must be YYYY-MM'}), 422
        adj.payment_month = pm

    if 'amount' in body:
        try:
            adj.amount = Decimal(str(body['amount']))
        except (InvalidOperation, TypeError):
            return jsonify({'success': False, 'error': 'amount must be a number'}), 422

    if 'description' in body:
        adj.description = (body['description'] or '').strip() or None

    db.session.commit()
    return jsonify({'success': True, 'data': _adj_to_dict(adj)})


@adj_bp.route('/<int:adj_id>', methods=['DELETE'])
def delete_adjustment(adj_id: int):
    adj = db.session.get(models.EarningsAdjustment, adj_id)
    if not adj:
        return jsonify({'success': False, 'error': 'Not found'}), 404
    db.session.delete(adj)
    db.session.commit()
    return jsonify({'success': True})
