"""DEPRECATED(modernization): Unregistered from ``app/api/__init__.py`` and replaced
by ``app/routers/finance.py`` + ``app/schemas/finance.py`` (Track D). Retained
temporarily for historical reference until final Flask removal.

Debt tracking API — CRUD for revolving debts (credit cards, LOCs).
"""
from flask import jsonify, request, g
from marshmallow import ValidationError
from app.extensions import db
from . import api_bp
from .schemas import DebtSchema
import models

_schema = DebtSchema()
_schemas = DebtSchema(many=True)


def _uid():
    return getattr(g, 'current_user_id', None)


def _require():
    if not _uid():
        return jsonify({'error': 'Authentication required'}), 401
    return None


@api_bp.route('/debts', methods=['GET'])
def list_debts():
    """List all debts for the authenticated user."""
    err = _require()
    if err:
        return err
    active_only = request.args.get('active', 'true').lower() != 'false'
    q = models.Debt.query.filter_by(user_id=_uid())
    if active_only:
        q = q.filter_by(is_active=True)
    return jsonify(_schemas.dump(q.order_by(models.Debt.balance.desc()).all()))


@api_bp.route('/debts', methods=['POST'])
def create_debt():
    """Create a new debt record."""
    err = _require()
    if err:
        return err
    try:
        debt = _schema.load(request.get_json() or {})
    except ValidationError as e:
        return jsonify({'error': 'Validation failed', 'details': e.messages}), 422
    debt.user_id = _uid()
    db.session.add(debt)
    db.session.commit()
    return jsonify(_schema.dump(debt)), 201


@api_bp.route('/debts/<int:id>', methods=['PUT'])
def update_debt(id):
    """Update a debt record."""
    err = _require()
    if err:
        return err
    debt = models.Debt.query.filter_by(id=id, user_id=_uid()).first_or_404()
    try:
        _schema.load(request.get_json() or {}, instance=debt, partial=True)
    except ValidationError as e:
        return jsonify({'error': 'Validation failed', 'details': e.messages}), 422
    db.session.commit()
    return jsonify(_schema.dump(debt))


@api_bp.route('/debts/<int:id>', methods=['DELETE'])
def delete_debt(id):
    """Delete a debt record."""
    err = _require()
    if err:
        return err
    debt = models.Debt.query.filter_by(id=id, user_id=_uid()).first_or_404()
    db.session.delete(debt)
    db.session.commit()
    return '', 204
