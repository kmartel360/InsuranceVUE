from flask import jsonify, request, g, current_app
from apifairy import authenticate, body, response, other_responses
from app.utils.password import hash_password, verify_password
from app.extensions import db
from . import api_bp
from .schemas import UserSchema
import models

user_schema = UserSchema()
users_schema = UserSchema(many=True)


def get_current_user_id():
    """Helper to get current user ID from Flask g object"""
    return getattr(g, 'current_user_id', None)


@api_bp.route('/users/me', methods=['GET'])
def get_current_user():
    """Get current logged-in user with personal info"""
    user_id = get_current_user_id()
    if not user_id:
        return jsonify({"error": "Not authenticated"}), 401
    
    user = models.User.query.get_or_404(user_id)
    
    # Build response with user and personal_info data
    user_data = {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "active": user.active,
        "is_admin": user.is_admin,
        "confirmed_at": user.confirmed_at.isoformat() if user.confirmed_at else None,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "roles": [role.name for role in user.roles] if user.roles else [],
    }
    
    # Add personal info if it exists
    if user.personal_info:
        personal_info = user.personal_info
        user_data.update({
            "personal_info_id": personal_info.id,
            "full_name": personal_info.full_name,
            "business_name": personal_info.business_name,
            "phone": personal_info.phone,
            "address": personal_info.address,
            "city": personal_info.city,
            "province": personal_info.province,
            "postal_code": personal_info.postal_code,
            "country": personal_info.country,
            "timezone": personal_info.timezone,
            "has_spouse": personal_info.has_spouse,
            "num_dependent_children": personal_info.num_dependent_children,
        })
    else:
        # Provide default values if no personal info exists
        user_data.update({
            "personal_info_id": None,
            "full_name": None,
            "business_name": None,
            "phone": None,
            "address": None,
            "city": None,
            "province": None,
            "postal_code": None,
            "country": "Canada",
            "timezone": None,
            "has_spouse": False,
            "num_dependent_children": 0,
        })
    
    return jsonify(user_data)


@api_bp.route('/users/me', methods=['PUT'])
def update_current_user():
    """Update current logged-in user and personal info"""
    user_id = get_current_user_id()
    if not user_id:
        return jsonify({"error": "Not authenticated"}), 401
    
    user = models.User.query.get_or_404(user_id)
    data = request.get_json()
    
    if not data:
        return jsonify({"error": "No data provided"}), 400
    
    # Update User fields
    if "email" in data:
        # Check if email is already taken by another user
        existing = models.User.query.filter_by(email=data["email"]).first()
        if existing and existing.id != user.id:
            return jsonify({"error": "Email already in use"}), 400
        user.email = data["email"]
    
    if "username" in data:
        user.username = data["username"]
    
    if "active" in data and user.is_admin:  # Only admin can change active status
        user.active = data["active"]
    
    # Update or create PersonalInfo
    personal_info = user.personal_info
    if not personal_info:
        personal_info = models.PersonalInfo(user_id=user.id)
        db.session.add(personal_info)
    
    # Update PersonalInfo fields
    personal_info_fields = [
        'full_name', 'business_name', 'phone', 'address', 
        'city', 'province', 'postal_code', 'country', 'timezone',
        'has_spouse', 'num_dependent_children'
    ]
    
    for field in personal_info_fields:
        if field in data:
            setattr(personal_info, field, data[field])
    
    try:
        db.session.commit()
        
        # Return updated user data
        return get_current_user()
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Failed to update user", "details": str(e)}), 500


# DEPRECATED: These endpoints have been replaced by user_management.py
# @api_bp.route('/users', methods=['GET'])
# @response(users_schema)
# def get_users():
#     """Get all users"""
#     users = models.User.query.all()
#     return users


@api_bp.route('/users/<int:id>', methods=['GET'])
@response(user_schema)
@other_responses({404: 'User not found'})
def get_user(id):
    """Get a user by ID"""
    user = models.User.query.get_or_404(id)
    return user


# DEPRECATED: This endpoint has been replaced by user_management.py
# @api_bp.route('/users', methods=['POST'])
# @body(user_schema)
# @response(user_schema, 201)
# def create_user(user):
#     """Create a new user"""
#     db.session.add(user)
#     db.session.commit()
#     return user


@api_bp.route('/users/<int:id>', methods=['PUT'])
@body(user_schema)
@response(user_schema)
@other_responses({404: 'User not found'})
def update_user(id, user):
    """Update a user"""
    current_app.logger.info(f"[USER UPDATE] Updating user {id}")
    current_app.logger.info(f"[USER UPDATE] Request data: {request.get_json()}")
    current_app.logger.info(f"[USER UPDATE] Parsed user object: email={getattr(user, 'email', None)}, username={getattr(user, 'username', None)}, active={getattr(user, 'active', None)}")
    
    existing = models.User.query.get_or_404(id)
    
    # Only update fields that exist on the User model
    for field in ['email', 'username', 'active', 'is_admin']:
        if hasattr(user, field):
            value = getattr(user, field)
            if value is not None:  # Only update if value is provided
                current_app.logger.info(f"[USER UPDATE] Setting {field} = {value}")
                setattr(existing, field, value)
    
    db.session.commit()
    current_app.logger.info(f"[USER UPDATE] User {id} updated successfully")
    return existing


@api_bp.route('/users/<int:id>', methods=['DELETE'])
@other_responses({404: 'User not found'})
def delete_user(id):
    """Delete a user"""
    user = models.User.query.get_or_404(id)
    db.session.delete(user)
    db.session.commit()
    return '', 204


@api_bp.route('/users/me/change-password', methods=['POST'])
def change_password():
    """Change password for current logged-in user"""
    user_id = get_current_user_id()
    if not user_id:
        return jsonify({"error": "Not authenticated"}), 401
    
    user = models.User.query.get_or_404(user_id)
    data = request.get_json()
    
    if not data:
        return jsonify({"error": "No data provided"}), 400
    
    current_password = data.get('current_password', '')
    new_password = data.get('new_password', '')
    confirm_password = data.get('confirm_password', '')
    
    # Validate required fields
    if not current_password:
        return jsonify({"error": "Current password is required"}), 400
    
    if not new_password:
        return jsonify({"error": "New password is required"}), 400
    
    if not confirm_password:
        return jsonify({"error": "Please confirm your new password"}), 400
    
    # Verify current password
    if not verify_password(current_password, user.password):
        return jsonify({"error": "Current password is incorrect"}), 400
    
    # Check if new passwords match
    if new_password != confirm_password:
        return jsonify({"error": "New passwords do not match"}), 400
    
    # Validate new password strength
    if len(new_password) < 8:
        return jsonify({"error": "Password must be at least 8 characters long"}), 400
    
    # Hash and save new password
    try:
        user.password = hash_password(new_password)
        db.session.commit()
        return jsonify({"message": "Password changed successfully"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Failed to change password", "details": str(e)}), 500
