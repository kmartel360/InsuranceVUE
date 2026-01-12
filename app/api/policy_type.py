from flask import jsonify
from apifairy import authenticate, body, response, other_responses
from app.extensions import db
from . import api_bp
from .schemas import PolicyTypeSchema
import models

policy_type_schema = PolicyTypeSchema()
policy_types_schema = PolicyTypeSchema(many=True)


@api_bp.route('/policy-types', methods=['GET'])
@response(policy_types_schema)
def get_policy_types():
    """Get all policy types"""
    types = models.Policy_Type.query.all()
    return types


@api_bp.route('/policy-types/<int:id>', methods=['GET'])
@response(policy_type_schema)
@other_responses({404: 'Policy type not found'})
def get_policy_type(id):
    """Get a policy type by ID"""
    policy_type = models.Policy_Type.query.get_or_404(id)
    return policy_type


@api_bp.route('/policy-types', methods=['POST'])
@body(policy_type_schema)
@response(policy_type_schema, 201)
def create_policy_type(policy_type):
    """Create a new policy type"""
    db.session.add(policy_type)
    db.session.commit()
    return policy_type


@api_bp.route('/policy-types/<int:id>', methods=['PUT'])
@body(policy_type_schema)
@response(policy_type_schema)
@other_responses({404: 'Policy type not found'})
def update_policy_type(id, policy_type):
    """Update a policy type"""
    existing = models.Policy_Type.query.get_or_404(id)
    
    for field in ['name', 'commission_rate', 'raw_lobs']:
        if hasattr(policy_type, field):
            setattr(existing, field, getattr(policy_type, field))
    
    db.session.commit()
    return existing


@api_bp.route('/policy-types/<int:id>', methods=['DELETE'])
@other_responses({404: 'Policy type not found'})
def delete_policy_type(id):
    """Delete a policy type"""
    policy_type = models.Policy_Type.query.get_or_404(id)
    db.session.delete(policy_type)
    db.session.commit()
    return '', 204
