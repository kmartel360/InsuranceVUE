from flask import jsonify
from apifairy import authenticate, body, response, other_responses
from app.extensions import db
from . import api_bp
from .schemas import ContactSchema
import models

contact_schema = ContactSchema()
contacts_schema = ContactSchema(many=True)


@api_bp.route('/contacts', methods=['GET'])
@response(contacts_schema)
def get_contacts():
    """Get all contacts"""
    contacts = models.Contact.query.all()
    return contacts


@api_bp.route('/contacts/<int:id>', methods=['GET'])
@response(contact_schema)
@other_responses({404: 'Contact not found'})
def get_contact(id):
    """Get a contact by ID"""
    contact = models.Contact.query.get_or_404(id)
    return contact


@api_bp.route('/contacts', methods=['POST'])
@body(contact_schema)
@response(contact_schema, 201)
def create_contact(contact):
    """Create a new contact"""
    db.session.add(contact)
    db.session.commit()
    return contact


@api_bp.route('/contacts/<int:id>', methods=['PUT'])
@body(contact_schema)
@response(contact_schema)
@other_responses({404: 'Contact not found'})
def update_contact(id, contact):
    """Update a contact"""
    existing = models.Contact.query.get_or_404(id)
    
    for field in ['name', 'address1', 'address2', 'city', 'province', 'postal_code']:
        if hasattr(contact, field):
            setattr(existing, field, getattr(contact, field))
    
    db.session.commit()
    return existing


@api_bp.route('/contacts/<int:id>', methods=['DELETE'])
@other_responses({404: 'Contact not found'})
def delete_contact(id):
    """Delete a contact"""
    contact = models.Contact.query.get_or_404(id)
    db.session.delete(contact)
    db.session.commit()
    return '', 204
