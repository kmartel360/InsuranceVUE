"""DEPRECATED(modernization): Replaced by ``app/routers/crm.py`` (FastAPI) and ``app/services/crm/additional_interest_service.py``."""
from flask import jsonify, request
import logging
logger = logging.getLogger(__name__)
from marshmallow import ValidationError
from app.extensions import db
from app.utils.settings_service import SettingsService
from . import api_bp
from .schemas import AdditionalInterestSchema
from .utils import require_auth
import models

additional_interest_schema = AdditionalInterestSchema()
additional_interests_schema = AdditionalInterestSchema(many=True)


@api_bp.route('/additional-interests', methods=['GET'])
def get_additional_interests():
    """Get all additional interests with pagination"""
    auth_error = require_auth()
    if auth_error:
        return auth_error

    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 50, type=int), 100)

    search = request.args.get('search', '').strip()

    query = models.AdditionalInterest.query.order_by(models.AdditionalInterest.name)
    if search:
        query = query.filter(models.AdditionalInterest.name.ilike(f'%{search}%'))

    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    return jsonify({
        'data': additional_interests_schema.dump(pagination.items),
        'pagination': {
            'page': pagination.page,
            'per_page': pagination.per_page,
            'total': pagination.total,
            'pages': pagination.pages,
        },
    })


@api_bp.route('/additional-interests/<int:id>', methods=['GET'])
def get_additional_interest(id):
    """Get an additional interest by ID"""
    auth_error = require_auth()
    if auth_error:
        return auth_error

    interest = models.AdditionalInterest.query.get_or_404(id)
    return jsonify(additional_interest_schema.dump(interest))


@api_bp.route('/additional-interests', methods=['POST'])
def create_additional_interest():
    """Create a new additional interest"""
    auth_error = require_auth()
    if auth_error:
        return auth_error

    try:
        interest = additional_interest_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    db.session.add(interest)
    db.session.commit()
    return jsonify(additional_interest_schema.dump(interest)), 201


@api_bp.route('/additional-interests/<int:id>', methods=['PUT'])
def update_additional_interest(id):
    """Update an additional interest"""
    auth_error = require_auth()
    if auth_error:
        return auth_error

    interest = models.AdditionalInterest.query.get_or_404(id)
    data = request.get_json()

    if not data:
        return jsonify({'error': 'Request body is required'}), 400

    try:
        additional_interest_schema.load(data, instance=interest, partial=True)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500

    return jsonify(additional_interest_schema.dump(interest))


@api_bp.route('/additional-interests/<int:id>', methods=['DELETE'])
def delete_additional_interest(id):
    """Delete an additional interest"""
    auth_error = require_auth()
    if auth_error:
        return auth_error

    interest = models.AdditionalInterest.query.get_or_404(id)

    try:
        db.session.delete(interest)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500

    return '', 204
