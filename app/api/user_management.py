"""DEPRECATED(modernization): Legacy Flask user management blueprint superseded by ``app/routers/iam.py``.

Unregistered from ``app/api/__init__.py``. Safe to delete once IAM migration soak completes.
"""
from flask import Blueprint, request, jsonify
from werkzeug.security import generate_password_hash
from sqlalchemy import or_
from datetime import datetime
from marshmallow import ValidationError

from models import db, User, Role
from app.auth import get_current_user
from app.utils.audit import create_audit_log
from app.api.utils import require_admin
from app.api.schemas import UserSchema, CreateUserSchema, AdminResetPasswordSchema
from app.extensions import limiter

_create_schema        = CreateUserSchema()
_admin_reset_schema   = AdminResetPasswordSchema()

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

    try:
        data = _create_schema.load(request.get_json() or {})
    except ValidationError as ve:
        return jsonify({'error': 'Validation failed', 'details': ve.messages}), 422

    if User.query.filter_by(email=data['email']).first():
        return jsonify({'error': 'Email already exists'}), 409
    if data['username'] and User.query.filter_by(username=data['username']).first():
        return jsonify({'error': 'Username already exists'}), 409

    user = User(
        email=data['email'],
        username=data['username'],
        password=generate_password_hash(data['password']),
        active=data['active'],
        is_admin=data['is_admin'],
        confirmed_at=datetime.utcnow() if data['confirmed'] else None,
        brokerage_id=data['brokerage_id'],
        branch_id=data['branch_id'],
        user_level=data['user_level'],
        department=data['department'],
        employment_type=data['employment_type'],
        employee_number=data['employee_number'],
        hire_date=data['hire_date'],
        license_number=data['license_number'],
        license_expiry=data['license_expiry'],
        license_province=data['license_province'],
    )

    if data['role_ids']:
        user.roles = Role.query.filter(Role.id.in_(data['role_ids'])).all()

    db.session.add(user)

    if data['first_name'] or data['last_name']:
        from models import PersonalInfo
        db.session.flush()
        db.session.add(PersonalInfo(
            user_id=user.id,
            first_name=data['first_name'] or '',
            middle_name=data['middle_name'] or '',
            last_name=data['last_name'] or '',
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
@limiter.limit('10 per minute; 30 per hour')
def reset_password(user_id):
    """Reset a user's password. Required field: new_password."""
    err = require_admin()
    if err:
        return err

    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    try:
        data = _admin_reset_schema.load(request.get_json() or {})
    except ValidationError as ve:
        return jsonify({'error': 'Validation failed', 'details': ve.messages}), 422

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


