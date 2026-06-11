from flask import jsonify, request
import logging
logger = logging.getLogger(__name__)
from apifairy import authenticate, body, response, other_responses
from marshmallow import ValidationError
from app.extensions import db
from app.utils.pagination import paginate
from app.utils.settings_service import SettingsService
from . import api_bp
from .schemas import ContactSchema
from .utils import get_current_user_id, require_auth
import models

contact_schema = ContactSchema()
contacts_schema = ContactSchema(many=True)


@api_bp.route('/contacts', methods=['GET'])
@other_responses({500: 'Internal server error'})
def get_contacts():
    """Get all contacts with pagination"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    # Get pagination parameters
    page = request.args.get('page', 1, type=int)
    _default = SettingsService.get('pagination.default_page_size', default=50)
    _max = SettingsService.get('pagination.max_page_size', default=100)
    per_page = request.args.get('per_page', _default, type=int)
    per_page = min(per_page, _max)  # enforce ceiling

    # Optional search filter
    search = request.args.get('search', '').strip()

    # Query contacts
    query = models.Contact.query.order_by(models.Contact.name)
    if search:
        query = query.filter(models.Contact.name.ilike(f'%{search}%'))
    
    # Paginate
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    # Serialize contacts
    contacts = contacts_schema.dump(pagination.items)
    
    return jsonify({
        'data': contacts,
        'pagination': {
            'page': pagination.page,
            'per_page': pagination.per_page,
            'total': pagination.total,
            'pages': pagination.pages
        }
    })


@api_bp.route('/contacts/<int:id>', methods=['GET'])
@response(contact_schema)
@other_responses({404: 'Contact not found', 500: 'Internal server error'})
def get_contact(id):
    """Get a contact by ID"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    contact = models.Contact.query.get_or_404(id)
    return contact


@api_bp.route('/contacts', methods=['POST'])
@body(contact_schema)
@response(contact_schema, 201)
@other_responses({400: 'Invalid request data', 500: 'Internal server error'})
def create_contact(contact):
    """Create a new contact"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    db.session.add(contact)
    db.session.commit()
    return contact


@api_bp.route('/contacts/<int:id>', methods=['PUT'])
@other_responses({400: 'Invalid request data', 404: 'Contact not found', 500: 'Internal server error'})
def update_contact(id):
    """Update a contact"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    contact = models.Contact.query.get_or_404(id)
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'Request body is required'}), 400
    
    # Validate and load data with Marshmallow (partial=True allows updating only some fields)
    errors = contact_schema.validate(data, partial=True)
    if errors:
        return jsonify(errors), 400
    
    # Load validated data into the existing instance using Marshmallow
    try:
        contact_schema.load(data, instance=contact, partial=True)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
    
    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500
    
    return jsonify(contact_schema.dump(contact))


@api_bp.route('/contacts/<int:id>', methods=['DELETE'])
@other_responses({404: 'Contact not found', 500: 'Internal server error'})
def delete_contact(id):
    """Delete a contact"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    contact = models.Contact.query.get_or_404(id)
    
    try:
        db.session.delete(contact)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500
    
    return '', 204
