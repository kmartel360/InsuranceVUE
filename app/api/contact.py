from flask import jsonify, request, g
from apifairy import authenticate, body, response, other_responses
from app.extensions import db
from app.utils.pagination import paginate
from . import api_bp
from .schemas import ContactSchema
import models

contact_schema = ContactSchema()
contacts_schema = ContactSchema(many=True)


def get_current_user_id():
    """Get current user ID from g object (set by JWT auth middleware)"""
    return getattr(g, 'current_user_id', None)


def require_auth():
    """Check if user is authenticated"""
    user_id = get_current_user_id()
    if not user_id:
        return jsonify({'error': 'Authentication required'}), 401
    return None


@api_bp.route('/contacts', methods=['GET'])
def get_contacts():
    """Get all contacts with pagination"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    try:
        # Get pagination parameters
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 50, type=int)
        per_page = min(per_page, 100)  # Max 100 items per page
        
        # Query contacts
        query = models.Contact.query.order_by(models.Contact.name)
        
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
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_bp.route('/contacts/<int:id>', methods=['GET'])
def get_contact(id):
    """Get a contact by ID"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    try:
        contact = models.Contact.query.get_or_404(id)
        return jsonify(contact_schema.dump(contact))
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_bp.route('/contacts', methods=['POST'])
def create_contact():
    """Create a new contact"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Request body is required'}), 400
        
        contact = models.Contact(
            name=data.get('name'),
            address1=data.get('address1'),
            address2=data.get('address2'),
            city=data.get('city'),
            province=data.get('province'),
            postal_code=data.get('postal_code')
        )
        
        db.session.add(contact)
        db.session.commit()
        
        return jsonify(contact_schema.dump(contact)), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@api_bp.route('/contacts/<int:id>', methods=['PUT'])
def update_contact(id):
    """Update a contact"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    try:
        contact = models.Contact.query.get_or_404(id)
        data = request.get_json()
        
        if not data:
            return jsonify({'error': 'Request body is required'}), 400
        
        for field in ['name', 'address1', 'address2', 'city', 'province', 'postal_code']:
            if field in data:
                setattr(contact, field, data[field])
        
        db.session.commit()
        return jsonify(contact_schema.dump(contact))
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@api_bp.route('/contacts/<int:id>', methods=['DELETE'])
def delete_contact(id):
    """Delete a contact"""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    try:
        contact = models.Contact.query.get_or_404(id)
        db.session.delete(contact)
        db.session.commit()
        return '', 204
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
