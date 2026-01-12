from flask import jsonify
from apifairy import authenticate, body, response, other_responses
from app.extensions import db
from . import api_bp
from .schemas import UserSchema
import models

user_schema = UserSchema()
users_schema = UserSchema(many=True)


@api_bp.route('/users', methods=['GET'])
@response(users_schema)
def get_users():
    """Get all users"""
    users = models.User.query.all()
    return users


@api_bp.route('/users/<int:id>', methods=['GET'])
@response(user_schema)
@other_responses({404: 'User not found'})
def get_user(id):
    """Get a user by ID"""
    user = models.User.query.get_or_404(id)
    return user


@api_bp.route('/users', methods=['POST'])
@body(user_schema)
@response(user_schema, 201)
def create_user(user):
    """Create a new user"""
    db.session.add(user)
    db.session.commit()
    return user


@api_bp.route('/users/<int:id>', methods=['PUT'])
@body(user_schema)
@response(user_schema)
@other_responses({404: 'User not found'})
def update_user(id, user):
    """Update a user"""
    existing = models.User.query.get_or_404(id)
    
    for field in ['email', 'first_name', 'last_name', 'active', 'confirmed_at']:
        if hasattr(user, field):
            setattr(existing, field, getattr(user, field))
    
    db.session.commit()
    return existing


@api_bp.route('/users/<int:id>', methods=['DELETE'])
@other_responses({404: 'User not found'})
def delete_user(id):
    """Delete a user"""
    user = models.User.query.get_or_404(id)
    db.session.delete(user)
    db.session.commit()
    return '', 204
