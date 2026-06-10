"""
User Management API
Admin endpoints for managing users, roles, and passwords.
"""
from flask import Blueprint, request, jsonify
from werkzeug.security import generate_password_hash
from sqlalchemy import or_
from datetime import datetime

from models import db, User, Role
from app.auth import get_current_user
from app.utils.audit import create_audit_log
from app.api.utils import require_admin
from app.api.schemas import UserSchema

bp = Blueprint('user_management', __name__, url_prefix='/users')

_user_schema = UserSchema()
_users_schema = UserSchema(many=True)


# ---------------------------------------------------------------------------
# Helper — serialise a user for admin responses (includes roles array)
# ---------------------------------------------------------------------------

def _dump_user(user: User) -> dict:
    """Serialise user via UserSchema and augment with roles list."""
    data = _user_schema.dump(user)
    data['roles'] = [
        {'id': r.id, 'name': r.name, 'description': r.description}
        for r in user.roles
    ]
    return data


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@bp.route('', methods=['GET'])
def list_users():
    """
    List all users with optional filtering and search.

    Query params:
    - search: Search in email and username
    - active: Filter by active status (true/false)
    - role: Filter by role name
    - page: Page number (default: 1)
    - per_page: Items per page (default: 50, max: 500)
    """
    err = require_admin()
    if err:
        return err

    search       = request.args.get('search', '').strip()
    active_filter = request.args.get('active', '').lower()
    role_filter  = request.args.get('role', '').strip()
    page         = max(1, int(request.args.get('page', 1)))
    per_page     = min(500, max(1, int(request.args.get('per_page', 50))))

    query = User.query

    if search:
        query = query.filter(
            or_(User.email.ilike(f'%{search}%'), User.username.ilike(f'%{search}%'))
        )
    if active_filter in ('true', '1'):
        query = query.filter(User.active == True)   # noqa: E712
    elif active_filter in ('false', '0'):
        query = query.filter(User.active == False)  # noqa: E712
    if role_filter:
        query = query.join(User.roles).filter(Role.name == role_filter)

    query = query.order_by(User.created_at.desc())
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    return jsonify({
        'data': [_dump_user(u) for u in pagination.items],
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'total_pages': pagination.pages,
    }), 200


@bp.route('/<int:user_id>', methods=['GET'])
def get_user(user_id):
    """Get a single user by ID."""
    err = require_admin()
    if err:
        return err

    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    return jsonify({'data': _dump_user(user)}), 200


@bp.route('', methods=['POST'])
def create_user():
    """
    Create a new user.

    Required: email, password
    Optional: username, active, is_admin, role_ids, brokerage_id, branch_id,
              user_level, department, employment_type, employee_number, hire_date,
              license_number, license_expiry, license_province,
              first_name, middle_name, last_name
    """
    err = require_admin()
    if err:
        return err

    data = request.get_json() or {}

    if not data.get('email'):
        return jsonify({'error': 'Email is required'}), 400
    if not data.get('password'):
        return jsonify({'error': 'Password is required'}), 400
    if User.query.filter_by(email=data['email']).first():
        return jsonify({'error': 'Email already exists'}), 409
    if data.get('username') and User.query.filter_by(username=data['username']).first():
        return jsonify({'error': 'Username already exists'}), 409

    user = User(
        email=data['email'],
        username=data.get('username'),
        password=generate_password_hash(data['password']),
        active=data.get('active', True),
        is_admin=data.get('is_admin', False),
        confirmed_at=datetime.utcnow() if data.get('confirmed', True) else None,
        brokerage_id=data.get('brokerage_id'),
        branch_id=data.get('branch_id'),
        user_level=data.get('user_level'),
        department=data.get('department'),
        employment_type=data.get('employment_type'),
        employee_number=data.get('employee_number'),
        hire_date=data.get('hire_date'),
        license_number=data.get('license_number'),
        license_expiry=data.get('license_expiry'),
        license_province=data.get('license_province'),
    )

    role_ids = data.get('role_ids', [])
    if role_ids:
        user.roles = Role.query.filter(Role.id.in_(role_ids)).all()

    db.session.add(user)

    if data.get('first_name') or data.get('last_name'):
        from models import PersonalInfo
        db.session.flush()  # materialise user.id
        db.session.add(PersonalInfo(
            user_id=user.id,
            first_name=data.get('first_name', ''),
            middle_name=data.get('middle_name', ''),
            last_name=data.get('last_name', ''),
        ))

    db.session.commit()

    actor = get_current_user()
    create_audit_log(
        db, 'user_create', 'User', user.id,
        changes={'email': user.email, 'username': user.username,
                 'is_admin': user.is_admin, 'active': user.active,
                 'roles': [r.name for r in user.roles]},
        note=f"Created by {actor.email if actor else 'system'}",
    )

    return jsonify({'message': 'User created successfully', 'data': _dump_user(user)}), 201


@bp.route('/<int:user_id>', methods=['PUT'])
def update_user(user_id):
    """
    Update a user.

    Updatable: username, email, active, is_admin, role_ids, extended org/employment/
               licensing fields, and name fields (first_name, middle_name, last_name).
    Password is updated via the separate reset-password endpoint.
    """
    err = require_admin()
    if err:
        return err

    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    data = request.get_json() or {}
    changes: dict = {}

    if 'email' in data and data['email'] != user.email:
        if User.query.filter(User.email == data['email'], User.id != user_id).first():
            return jsonify({'error': 'Email already exists'}), 409
        changes['email'] = {'old': user.email, 'new': data['email']}
        user.email = data['email']

    if 'username' in data and data['username'] != user.username:
        if data['username'] and User.query.filter(User.username == data['username'], User.id != user_id).first():
            return jsonify({'error': 'Username already exists'}), 409
        changes['username'] = {'old': user.username, 'new': data['username']}
        user.username = data['username']

    for simple_field in ('active', 'is_admin'):
        if simple_field in data and data[simple_field] != getattr(user, simple_field):
            changes[simple_field] = {'old': getattr(user, simple_field), 'new': data[simple_field]}
            setattr(user, simple_field, data[simple_field])

    if 'role_ids' in data:
        old_roles = [r.name for r in user.roles]
        user.roles = Role.query.filter(Role.id.in_(data['role_ids'])).all()
        new_roles = [r.name for r in user.roles]
        if old_roles != new_roles:
            changes['roles'] = {'old': old_roles, 'new': new_roles}

    for field in ('brokerage_id', 'branch_id', 'user_level', 'department',
                  'employment_type', 'employee_number', 'hire_date',
                  'license_number', 'license_expiry', 'license_province'):
        if field in data:
            old_val = getattr(user, field)
            if old_val != data[field]:
                changes[field] = {'old': str(old_val) if old_val else None,
                                  'new': str(data[field]) if data[field] else None}
            setattr(user, field, data[field])

    name_fields = ('first_name', 'middle_name', 'last_name')
    if any(f in data for f in name_fields):
        from models import PersonalInfo
        pi = user.personal_info
        if pi is None:
            pi = PersonalInfo(user_id=user.id)
            db.session.add(pi)
        for f in name_fields:
            if f in data:
                setattr(pi, f, data[f])

    db.session.commit()

    if changes:
        actor = get_current_user()
        create_audit_log(
            db, 'user_update', 'User', user.id, changes=changes,
            note=f"Updated by {actor.email if actor else 'system'}",
        )

    return jsonify({'message': 'User updated successfully', 'data': _dump_user(user)}), 200


@bp.route('/<int:user_id>', methods=['DELETE'])
def delete_user(user_id):
    """Soft-delete a user by setting active=False."""
    err = require_admin()
    if err:
        return err

    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    actor = get_current_user()
    if actor and actor.id == user_id:
        return jsonify({'error': 'Cannot deactivate your own account'}), 400

    user.active = False
    db.session.commit()

    create_audit_log(
        db, 'user_delete', 'User', user.id,
        changes={'active': False, 'email': user.email},
        note=f"Deactivated by {actor.email if actor else 'system'}",
    )

    return jsonify({'message': 'User deactivated successfully'}), 200


@bp.route('/<int:user_id>/reset-password', methods=['POST'])
def reset_password(user_id):
    """Reset a user's password. Required field: new_password."""
    err = require_admin()
    if err:
        return err

    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    data = request.get_json() or {}
    if not data.get('new_password'):
        return jsonify({'error': 'New password is required'}), 400

    user.password = generate_password_hash(data['new_password'])
    db.session.commit()

    actor = get_current_user()
    create_audit_log(
        db, 'user_password_reset', 'User', user.id,
        changes={'user_email': user.email},
        note=f"Password reset by {actor.email if actor else 'system'}",
    )

    return jsonify({'message': 'Password reset successfully'}), 200


@bp.route('/roles', methods=['GET'])
def list_roles():
    """List all available roles."""
    err = require_admin()
    if err:
        return err

    roles = Role.query.all()
    return jsonify({
        'data': [{'id': r.id, 'name': r.name, 'description': r.description} for r in roles]
    }), 200



def get_current_user():
    """Get the current authenticated user from Flask g object."""
    user_id = getattr(g, 'current_user_id', None)
    if not user_id:
        return None
    return User.query.get(user_id)


def require_admin():
    """Check if current user is admin. Returns (is_admin, error_response)"""
    user = get_current_user()
    if not user:
        return False, (jsonify({"error": "Authentication required"}), 401)
    
    # Check if user is admin (either is_admin flag or has 'admin' role)
    is_admin = user.is_admin or any(role.name.lower() == 'admin' for role in user.roles)
    
    if not is_admin:
        return False, (jsonify({"error": "Admin access required"}), 403)
    
    return True, None


def user_to_dict(user, include_sensitive=False):
    """Convert user model to dictionary."""
    # Resolve name from personal_info if not stored flat on User
    pi = user.personal_info
    data = {
        'id': user.id,
        'email': user.email,
        'username': user.username,
        'active': user.active,
        'is_admin': user.is_admin,
        'confirmed_at': user.confirmed_at.isoformat() if user.confirmed_at else None,
        'created_at': user.created_at.isoformat() if user.created_at else None,
        'roles': [{'id': role.id, 'name': role.name, 'description': role.description} for role in user.roles],
        # Organizational
        'brokerage_id': user.brokerage_id,
        'branch_id': user.branch_id,
        'user_level': user.user_level,
        'department': user.department,
        # Employment
        'employment_type': user.employment_type,
        'employee_number': user.employee_number,
        'hire_date': user.hire_date.isoformat() if user.hire_date else None,
        # Licensing
        'license_number': user.license_number,
        'license_expiry': user.license_expiry.isoformat() if user.license_expiry else None,
        'license_province': user.license_province,
        # Name — stored flat on User model; fall back to PersonalInfo
        'first_name': getattr(user, 'first_name', None) or (pi.first_name if pi else None),
        'middle_name': getattr(user, 'middle_name', None) or (pi.middle_name if pi else None),
        'last_name': getattr(user, 'last_name', None) or (pi.last_name if pi else None),
        # Personal info (nested, for backwards compat)
        'personal_info': {
            'first_name': pi.first_name if pi else None,
            'middle_name': pi.middle_name if pi else None,
            'last_name': pi.last_name if pi else None,
        } if pi else None,
    }

    if include_sensitive:
        data['fs_uniquifier'] = user.fs_uniquifier

    return data


@bp.route('', methods=['GET'])
def list_users():
    """
    List all users with optional filtering and search.
    Query params:
    - search: Search in email and username
    - active: Filter by active status (true/false)
    - role: Filter by role name
    - page: Page number (default: 1)
    - per_page: Items per page (default: 50, max: 500)
    """
    # Debug logging
    from flask import request
    
    is_admin, error = require_admin()
    if not is_admin:
        return error
    
    # Get query parameters
    search = request.args.get('search', '').strip()
    active_filter = request.args.get('active', '').lower()
    role_filter = request.args.get('role', '').strip()
    page = max(1, int(request.args.get('page', 1)))
    per_page = min(500, max(1, int(request.args.get('per_page', 50))))
    
    # Build query
    query = User.query
    
    # Apply search
    if search:
        query = query.filter(
            or_(
                User.email.ilike(f'%{search}%'),
                User.username.ilike(f'%{search}%')
            )
        )
    
    # Apply active filter
    if active_filter in ['true', '1']:
        query = query.filter(User.active == True)
    elif active_filter in ['false', '0']:
        query = query.filter(User.active == False)
    
    # Apply role filter
    if role_filter:
        query = query.join(User.roles).filter(Role.name == role_filter)
    
    # Order by creation date
    query = query.order_by(User.created_at.desc())
    
    # Paginate
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    result = {
        'data': [user_to_dict(user) for user in pagination.items],
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'total_pages': pagination.pages
    }
    
    
    return jsonify(result), 200


@bp.route('/<int:user_id>', methods=['GET'])
def get_user(user_id):
    """Get a single user by ID."""
    is_admin, error = require_admin()
    if not is_admin:
        return error
    
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    return jsonify({'data': user_to_dict(user)}), 200


@bp.route('', methods=['POST'])
def create_user():
    """
    Create a new user.
    Required fields: email, password
    Optional fields: username, active, is_admin, role_ids
    """
    is_admin, error = require_admin()
    if not is_admin:
        return error
    
    data = request.get_json()
    
    # Validate required fields
    if not data.get('email'):
        return jsonify({'error': 'Email is required'}), 400
    if not data.get('password'):
        return jsonify({'error': 'Password is required'}), 400
    
    # Check if email already exists
    if User.query.filter_by(email=data['email']).first():
        return jsonify({'error': 'Email already exists'}), 409
    
    # Check if username already exists
    if data.get('username') and User.query.filter_by(username=data['username']).first():
        return jsonify({'error': 'Username already exists'}), 409
    
    # Create user
    user = User(
        email=data['email'],
        username=data.get('username'),
        password=generate_password_hash(data['password']),
        active=data.get('active', True),
        is_admin=data.get('is_admin', False),
        confirmed_at=datetime.utcnow() if data.get('confirmed', True) else None,
        brokerage_id=data.get('brokerage_id'),
        branch_id=data.get('branch_id'),
        user_level=data.get('user_level'),
        department=data.get('department'),
        employment_type=data.get('employment_type'),
        employee_number=data.get('employee_number'),
        hire_date=data.get('hire_date'),
        license_number=data.get('license_number'),
        license_expiry=data.get('license_expiry'),
        license_province=data.get('license_province'),
    )

    # Assign roles
    role_ids = data.get('role_ids', [])
    if role_ids:
        roles = Role.query.filter(Role.id.in_(role_ids)).all()
        user.roles = roles

    db.session.add(user)

    # Update PersonalInfo if name fields provided
    if data.get('first_name') or data.get('last_name'):
        from models import PersonalInfo
        pi = PersonalInfo(
            user_id=None,  # assigned after flush
            first_name=data.get('first_name', ''),
            middle_name=data.get('middle_name', ''),
            last_name=data.get('last_name', ''),
        )
        db.session.flush()  # get user.id
        pi.user_id = user.id
        db.session.add(pi)

    db.session.commit()
    
    # Log action
    current_user = get_current_user()
    create_audit_log(
        db,
        'user_create',
        'User',
        user.id,
        changes={
            'email': user.email,
            'username': user.username,
            'is_admin': user.is_admin,
            'active': user.active,
            'roles': [role.name for role in user.roles]
        },
        note=f"Created by {current_user.email if current_user else 'system'}"
    )
    
    return jsonify({
        'message': 'User created successfully',
        'data': user_to_dict(user)
    }), 201


@bp.route('/<int:user_id>', methods=['PUT'])
def update_user(user_id):
    """
    Update a user.
    Allowed fields: username, email, active, is_admin, role_ids
    Note: Password is updated via separate endpoint
    """
    is_admin, error = require_admin()
    if not is_admin:
        return error
    
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    data = request.get_json()
    changes = {}
    
    # Update email
    if 'email' in data and data['email'] != user.email:
        # Check if new email already exists
        if User.query.filter(User.email == data['email'], User.id != user_id).first():
            return jsonify({'error': 'Email already exists'}), 409
        changes['email'] = {'old': user.email, 'new': data['email']}
        user.email = data['email']
    
    # Update username
    if 'username' in data and data['username'] != user.username:
        # Check if new username already exists
        if data['username'] and User.query.filter(User.username == data['username'], User.id != user_id).first():
            return jsonify({'error': 'Username already exists'}), 409
        changes['username'] = {'old': user.username, 'new': data['username']}
        user.username = data['username']
    
    # Update active status
    if 'active' in data and data['active'] != user.active:
        changes['active'] = {'old': user.active, 'new': data['active']}
        user.active = data['active']
    
    # Update admin status
    if 'is_admin' in data and data['is_admin'] != user.is_admin:
        changes['is_admin'] = {'old': user.is_admin, 'new': data['is_admin']}
        user.is_admin = data['is_admin']
    
    # Update roles
    if 'role_ids' in data:
        old_roles = [role.name for role in user.roles]
        roles = Role.query.filter(Role.id.in_(data['role_ids'])).all()
        user.roles = roles
        new_roles = [role.name for role in user.roles]
        if old_roles != new_roles:
            changes['roles'] = {'old': old_roles, 'new': new_roles}

    # Update extended fields
    extended_fields = [
        'brokerage_id', 'branch_id', 'user_level', 'department',
        'employment_type', 'employee_number', 'hire_date',
        'license_number', 'license_expiry', 'license_province',
    ]
    for field in extended_fields:
        if field in data:
            old_val = getattr(user, field)
            new_val = data[field]
            if old_val != new_val:
                changes[field] = {'old': str(old_val) if old_val else None, 'new': str(new_val) if new_val else None}
            setattr(user, field, new_val)

    # Update PersonalInfo name fields
    name_fields = ['first_name', 'middle_name', 'last_name']
    if any(f in data for f in name_fields):
        from models import PersonalInfo
        pi = user.personal_info
        if pi is None:
            pi = PersonalInfo(user_id=user.id)
            db.session.add(pi)
        for f in name_fields:
            if f in data:
                setattr(pi, f, data[f])

    db.session.commit()
    
    # Log action
    if changes:
        current_user = get_current_user()
        create_audit_log(
            db,
            'user_update',
            'User',
            user.id,
            changes=changes,
            note=f"Updated by {current_user.email if current_user else 'system'}"
        )
    
    return jsonify({
        'message': 'User updated successfully',
        'data': user_to_dict(user)
    }), 200


@bp.route('/<int:user_id>', methods=['DELETE'])
def delete_user(user_id):
    """Delete a user (soft delete by setting active=False)."""
    is_admin, error = require_admin()
    if not is_admin:
        return error
    
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    # Prevent deleting yourself
    current_user = get_current_user()
    if current_user and current_user.id == user_id:
        return jsonify({'error': 'Cannot delete your own account'}), 400
    
    # Soft delete by deactivating
    user.active = False
    db.session.commit()
    
    # Log action
    create_audit_log(
        db,
        'user_delete',
        'User',
        user.id,
        changes={'active': False, 'email': user.email},
        note=f"Deactivated by {current_user.email if current_user else 'system'}"
    )
    
    return jsonify({'message': 'User deactivated successfully'}), 200


@bp.route('/<int:user_id>/reset-password', methods=['POST'])
def reset_password(user_id):
    """
    Reset a user's password.
    Required field: new_password
    """
    is_admin, error = require_admin()
    if not is_admin:
        return error
    
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    data = request.get_json()
    if not data.get('new_password'):
        return jsonify({'error': 'New password is required'}), 400
    
    # Update password
    user.password = generate_password_hash(data['new_password'])
    db.session.commit()
    
    # Log action
    current_user = get_current_user()
    create_audit_log(
        db,
        'user_password_reset',
        'User',
        user.id,
        changes={'user_email': user.email},
        note=f"Password reset by {current_user.email if current_user else 'system'}"
    )
    
    return jsonify({'message': 'Password reset successfully'}), 200


@bp.route('/roles', methods=['GET'])
def list_roles():
    """List all available roles."""
    is_admin, error = require_admin()
    if not is_admin:
        return error
    
    roles = Role.query.all()
    return jsonify({
        'data': [{'id': role.id, 'name': role.name, 'description': role.description} for role in roles]
    }), 200
