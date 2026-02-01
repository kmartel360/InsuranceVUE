from flask import jsonify, request, g, current_app
from apifairy import authenticate, body, response, other_responses
from app.utils.password import hash_password, verify_password
from app.extensions import db
from . import api_bp
from .schemas import UserSchema, PersonalInfoSchema
import models

user_schema = UserSchema()
users_schema = UserSchema(many=True)
personal_info_schema = PersonalInfoSchema()


def get_current_user_id():
    """Helper to get current user ID from Flask g object"""
    return getattr(g, 'current_user_id', None)


@api_bp.route('/users/me', methods=['GET'])
@other_responses({401: 'Not authenticated', 404: 'User not found'})
def get_current_user():
    """Get current logged-in user with personal info"""
    user_id = get_current_user_id()
    if not user_id:
        return jsonify({"error": "Not authenticated"}), 401
    
    user = models.User.query.get_or_404(user_id)
    
    # Use schema to serialize user with nested personal_info
    return jsonify(user_schema.dump(user))


@api_bp.route('/users/me', methods=['PUT'])
@other_responses({400: 'Invalid request data', 401: 'Not authenticated', 404: 'User not found', 500: 'Internal server error'})
def update_current_user():
    """Update current logged-in user and personal info"""
    user_id = get_current_user_id()
    if not user_id:
        return jsonify({"error": "Not authenticated"}), 401
    
    user = models.User.query.get_or_404(user_id)
    data = request.get_json()
    
    if not data:
        return jsonify({"error": "No data provided"}), 400
    
    # Separate user fields from personal_info fields
    user_fields = {k: v for k, v in data.items() if k in ['email', 'username', 'active']}
    personal_info_fields = {k: v for k, v in data.items() if k in [
        'full_name', 'business_name', 'phone', 'address', 
        'city', 'province', 'postal_code', 'country', 'timezone',
        'has_spouse', 'num_dependent_children'
    ]}
    
    # Validate and update user fields if present
    if user_fields:
        # Check email uniqueness if changing email
        if 'email' in user_fields:
            existing = models.User.query.filter_by(email=user_fields['email']).first()
            if existing and existing.id != user.id:
                return jsonify({"error": "Email already in use"}), 400
        
        # Validate user data with schema
        errors = user_schema.validate(user_fields, partial=True)
        if errors:
            return jsonify({"error": "Validation failed", "details": errors}), 400
        
        # Update user fields using schema
        user_schema.load(user_fields, instance=user, partial=True, session=db.session)
    
    # Update or create PersonalInfo
    if personal_info_fields:
        personal_info = user.personal_info
        if not personal_info:
            personal_info = models.PersonalInfo(user_id=user.id)
            db.session.add(personal_info)
            db.session.flush()  # Get personal_info.id
        
        # Validate personal_info data with schema
        errors = personal_info_schema.validate(personal_info_fields, partial=True)
        if errors:
            return jsonify({"error": "Validation failed", "details": errors}), 400
        
        # Update personal_info using schema
        personal_info_schema.load(personal_info_fields, instance=personal_info, partial=True, session=db.session)
    
    try:
        db.session.commit()
        # Return updated user data using schema
        return jsonify(user_schema.dump(user))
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
@other_responses({400: 'Invalid password', 401: 'Not authenticated', 404: 'User not found', 500: 'Internal server error'})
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
