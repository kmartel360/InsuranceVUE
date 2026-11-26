"""
API Error Handlers and Utilities

Common error handling, response formatting, and utilities for all API blueprints.
"""
from functools import wraps
from flask import jsonify, request, g
from werkzeug.exceptions import HTTPException
from apifairy.exceptions import ValidationError as ApifairyValidationError
from decimal import Decimal, InvalidOperation
from datetime import date, datetime
from sqlalchemy.orm.exc import StaleDataError
from app.validation import DomainValidationError


# ============================================================================
# ERROR HANDLERS
# ============================================================================

class ApiError(HTTPException):
    """HTTP error that carries its complete JSON body.

    Views wrapped in apifairy's @response cannot return (response, status)
    error tuples because the first element is dumped through the response
    schema, which turns the error into a 500. They raise this instead.
    """

    def __init__(self, status_code, body):
        super().__init__(description=body.get('message'))
        self.code = status_code
        self.body = body


def register_error_handlers(bp):
    """Register error handlers for a blueprint"""

    @bp.errorhandler(ApiError)
    def handle_api_error(e):
        return jsonify(e.body), e.code

    @bp.errorhandler(StaleDataError)
    def handle_database_version_conflict(e):
        from app.utils.core.optimistic_locking import database_version_conflict
        return database_version_conflict()

    @bp.errorhandler(ApifairyValidationError)
    def handle_apifairy_validation_error(e):
        """Handle apifairy's @body(schema) validation failures.

        This is not a werkzeug HTTPException, so without a dedicated handler
        it would otherwise match the blueprint's generic `Exception` handler
        below and incorrectly return 500. See
        design_docs/CODE_AUDIT_FINDINGS.md finding #6.
        """
        return jsonify({'error': 'Validation failed', 'details': e.messages}), e.status_code

    @bp.errorhandler(DomainValidationError)
    def handle_domain_validation_error(e):
        """Handle app-owned validation errors that bubble out of services or Pydantic models."""
        return jsonify({'error': 'Validation failed', 'details': e.details}), e.status_code

    @bp.errorhandler(400)
    def handle_bad_request(e):
        """Handle 400 Bad Request errors"""
        return jsonify({
            'success': False,
            'error': 'Bad Request',
            'message': str(e.description) if hasattr(e, 'description') else 'Invalid request'
        }), 400
    
    @bp.errorhandler(404)
    def handle_not_found(e):
        """Handle 404 Not Found errors"""
        return jsonify({
            'success': False,
            'error': 'Not Found',
            'message': str(e.description) if hasattr(e, 'description') else 'Resource not found'
        }), 404
    
    @bp.errorhandler(500)
    def handle_internal_error(e):
        """Handle 500 Internal Server errors"""
        return jsonify({
            'success': False,
            'error': 'Internal Server Error',
            'message': 'An unexpected error occurred'
        }), 500
    
    @bp.errorhandler(Exception)
    def handle_exception(e):
        """Handle all other exceptions"""
        # If it's an HTTP exception, pass it through
        if isinstance(e, HTTPException):
            return jsonify({
                'success': False,
                'error': e.name,
                'message': e.description
            }), e.code
        
        # For non-HTTP exceptions, return 500
        return jsonify({
            'success': False,
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


# ============================================================================
# REQUEST VALIDATION UTILITIES
# ============================================================================


# ============================================================================
# AUTH HELPERS
# ============================================================================

def get_current_user_id() -> int | None:
    """Return the current user's ID from the Flask ``g`` object (set by JWT middleware)."""
    return getattr(g, 'current_user_id', None)


def require_auth():
    """Return a 401 JSON response if the request is not authenticated, else ``None``."""
    if not get_current_user_id():
        return jsonify({'error': 'Authentication required'}), 401
    return None


def require_admin():
    """Return a 401/403 JSON response if the user is not an admin, else ``None``."""
    from app.auth import get_current_user as _get_user  # local import avoids circular dep
    user = _get_user()
    if not user:
        return jsonify({'error': 'Authentication required'}), 401
    if not user_is_admin(user):
        return jsonify({'error': 'Admin access required'}), 403
    return None


# ============================================================================
# ROLE / BRANCH SCOPING HELPERS
# ============================================================================
# See design_docs/auth/AUTH_MODULE_AUDIT.md for the RBAC design this implements.
#
# Two independent axes:
# - user_level (agent | branch_manager | corporate | admin) — the data-visibility
#   hierarchy: how much of the org's data a user can see (branch vs. brokerage vs. all).
# - Role (many-to-many `roles` table) — named feature-level permission grants
#   (today only the bootstrap 'admin' role; intended for future one-off grants
#   like 'commission_admin' that don't fit the user_level hierarchy).

def user_is_admin(user) -> bool:
    """True if the user has the super-admin flag or the bootstrap 'admin' role."""
    return bool(user and (user.is_admin or any(r.name.lower() == 'admin' for r in user.roles)))


def user_has_role(user, role_name: str) -> bool:
    """True if user has a named Role (case-insensitive), independent of is_admin."""
    return bool(user and any(r.name.lower() == role_name.lower() for r in user.roles))


def get_account_branch_scope(user) -> set:
    """
    Branch IDs a non-admin, non-corporate user may see Account rows for:
    their own branch_id plus any explicitly granted accessible_branch_ids.
    """
    if not user:
        return set()
    ids = set(user.accessible_branch_ids) if user.accessible_branch_ids else set()
    if user.branch_id:
        ids.add(user.branch_id)
    return ids


def apply_account_visibility(query, user):
    """
    Restrict an Account query to what `user` is permitted to see.

    - admin (is_admin / 'admin' role) or can_view_all_clients=True -> unrestricted
    - user_level == 'corporate' -> all accounts in the user's brokerage (all branches)
    - everyone else (agent, branch_manager, or unset user_level) -> only accounts in
      their own branch_id plus any explicitly granted accessible_branch_ids
    - a user with no branch_id and no accessible_branch_ids sees nothing (fail closed —
      assign a branch to grant access)
    """
    import sqlalchemy as sa
    import models

    if not user:
        return query.filter(sa.false())
    if user_is_admin(user) or user.can_view_all_clients:
        return query
    if user.user_level == 'corporate' and user.brokerage_id:
        return query.filter(models.Account.brokerage_id == user.brokerage_id)
    branch_ids = get_account_branch_scope(user)
    if not branch_ids:
        return query.filter(sa.false())
    return query.filter(models.Account.branch_id.in_(branch_ids))


def account_in_scope(user, account) -> bool:
    """Single-record equivalent of apply_account_visibility, for get/update/delete/merge routes."""
    if not user or account is None:
        return False
    if user_is_admin(user) or user.can_view_all_clients:
        return True
    if user.user_level == 'corporate':
        return bool(user.brokerage_id) and account.brokerage_id == user.brokerage_id
    branch_ids = get_account_branch_scope(user)
    return bool(branch_ids) and account.branch_id in branch_ids


def _apply_branch_visibility(query, branch_column, user):
    """
    Shared visibility filter for models that carry their own `branch_id` column
    directly (Policy, PolicyTransaction — both set it from the writing agent's branch
    at creation, independent of the owning Account's branch_id). Unlike Account,
    these models have no brokerage_id of their own, so the corporate-level check
    joins through Branch to resolve it.
    """
    import sqlalchemy as sa
    import models

    if not user:
        return query.filter(sa.false())
    if user_is_admin(user) or user.can_view_all_clients:
        return query
    if user.user_level == 'corporate' and user.brokerage_id:
        return query.join(models.Branch, models.Branch.id == branch_column).filter(
            models.Branch.brokerage_id == user.brokerage_id
        )
    branch_ids = get_account_branch_scope(user)
    if not branch_ids:
        return query.filter(sa.false())
    return query.filter(branch_column.in_(branch_ids))


def _branch_in_scope(user, branch_id, branch_rel) -> bool:
    """Shared single-record check backing policy_in_scope / policy_event_in_scope."""
    if not user:
        return False
    if user_is_admin(user) or user.can_view_all_clients:
        return True
    if user.user_level == 'corporate':
        return bool(user.brokerage_id) and branch_rel is not None and branch_rel.brokerage_id == user.brokerage_id
    branch_ids = get_account_branch_scope(user)
    return bool(branch_ids) and branch_id in branch_ids


def apply_policy_visibility(query, user):
    """Restrict a Policy query using the policy's own branch_id (see
    app/api/policy.py:_resolve_policy_user_context, which sets it at creation)."""
    import models
    return _apply_branch_visibility(query, models.PolicyTerm.branch_id, user)


def policy_in_scope(user, policy) -> bool:
    """Single-record equivalent of apply_policy_visibility."""
    if policy is None:
        return False
    return _branch_in_scope(user, policy.branch_id, policy.branch)


def apply_policy_event_visibility(query, user):
    """Restrict a PolicyTransaction query using the event's own branch_id."""
    import models
    return _apply_branch_visibility(query, models.PolicyTransaction.branch_id, user)


def policy_event_in_scope(user, event) -> bool:
    """Single-record equivalent of apply_policy_event_visibility."""
    if event is None:
        return False
    return _branch_in_scope(user, event.branch_id, event.branch_rel)


def apply_auto_policy_visibility(query, user):
    """Restrict an AutoPolicy query using the policy's own branch_id (see
    app/api/auto_policy/policies.py:_resolve_branch_id, which sets it at creation)."""
    import models
    return _apply_branch_visibility(query, models.AutoPolicy.branch_id, user)


def auto_policy_in_scope(user, auto_policy) -> bool:
    """Single-record equivalent of apply_auto_policy_visibility."""
    if auto_policy is None:
        return False
    return _branch_in_scope(user, auto_policy.branch_id, auto_policy.branch_rel)


def apply_home_policy_visibility(query, user):
    """Restrict a HomePolicy query using the policy's own branch_id (see
    app/api/home_policy/policies.py:_resolve_branch_id, which sets it at creation)."""
    import models
    return _apply_branch_visibility(query, models.HomePolicy.branch_id, user)


def home_policy_in_scope(user, home_policy) -> bool:
    """Single-record equivalent of apply_home_policy_visibility."""
    if home_policy is None:
        return False
    return _branch_in_scope(user, home_policy.branch_id, home_policy.branch_rel)


def member_in_scope(user, member) -> bool:
    """True if `member` is visible to `user` — i.e. at least one Account they're
    linked to (active or historical) is in the user's Account visibility scope.

    Used for global, account-independent member lookups (e.g. the auto policy
    module's cross-policy driver history endpoints) where there's no single
    owning Account to check directly.
    """
    if not user or member is None:
        return False
    if user_is_admin(user) or user.can_view_all_clients:
        return True
    import models
    codes = {link.customer_code for link in member.account_links}
    if not codes:
        return False
    accounts = models.Account.query.filter(models.Account.customer_code.in_(codes)).all()
    return any(account_in_scope(user, a) for a in accounts)


def apply_activity_visibility(query, user):
    """
    Scope ClientActivity rows to what `user` is permitted to see:
    - Client-linked activities follow Account visibility.
    - Standalone activities (client_customer_code IS NULL) are private to their
      creator or assignee.
    """
    import sqlalchemy as sa
    import models

    if not user:
        return query.filter(sa.false())

    query = query.outerjoin(
        models.Account,
        models.Account.customer_code == models.ClientActivity.client_customer_code,
    )
    standalone_own = sa.and_(
        models.ClientActivity.client_customer_code.is_(None),
        sa.or_(
            models.ClientActivity.created_by_user_id == user.id,
            models.ClientActivity.assigned_to_user_id == user.id,
        ),
    )

    if user_is_admin(user) or user.can_view_all_clients:
        return query.filter(
            sa.or_(models.ClientActivity.client_customer_code.isnot(None), standalone_own)
        )
    if user.user_level == 'corporate' and user.brokerage_id:
        return query.filter(
            sa.or_(
                sa.and_(
                    models.ClientActivity.client_customer_code.isnot(None),
                    models.Account.brokerage_id == user.brokerage_id,
                ),
                standalone_own,
            )
        )
    branch_ids = get_account_branch_scope(user)
    if not branch_ids:
        return query.filter(standalone_own)
    return query.filter(
        sa.or_(
            sa.and_(
                models.ClientActivity.client_customer_code.isnot(None),
                models.Account.branch_id.in_(branch_ids),
            ),
            standalone_own,
        )
    )


def activity_in_scope(user, activity) -> bool:
    """Single-record equivalent of apply_activity_visibility."""
    if not user or activity is None:
        return False
    if activity.client_customer_code is None:
        return activity.created_by_user_id == user.id or activity.assigned_to_user_id == user.id
    return account_in_scope(user, activity.client)


def scoped_to(model, in_scope_fn, *, param='id', target=None):
    """Route decorator consolidating the `get_or_404` + `*_in_scope` + `abort(404)`
    pattern repeated across single-record routes.

    Loads ``model.query.get_or_404(kwargs[param])``, checks
    ``in_scope_fn(get_current_user(), instance)`` (aborting 404 — not 403 — on
    failure, so scope is never leaked via status code), then calls the view
    with the raw lookup kwarg replaced by the loaded instance under ``target``
    (defaults to ``param``, so ``def get_policy(id):`` just becomes
    ``def get_policy(id):`` receiving the instance instead of the raw id —
    pass an explicit ``target=`` to use a different kwarg name instead).

    Example::

        @api_bp.route('/policies/<int:id>', methods=['GET'])
        @scoped_to(models.PolicyTerm, policy_in_scope, target='policy')
        def get_policy(policy):
            return policy
    """
    from app.auth import get_current_user

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(*args, **kwargs):
            lookup_value = kwargs.pop(param)
            instance = model.query.get_or_404(lookup_value)
            if not in_scope_fn(get_current_user(), instance):
                from flask import abort
                abort(404)
            kwargs[target or param] = instance
            return view_func(*args, **kwargs)
        return wrapper
    return decorator


# ============================================================================
# REQUEST VALIDATION UTILITIES (legacy class — prefer Marshmallow schemas)
# ============================================================================

class RequestValidator:
    """Utilities for validating API request data"""
    
    @staticmethod
    def validate_required_fields(data, required_fields):
        """
        Validate that required fields are present in data
        
        Args:
            data: Dictionary of request data
            required_fields: List of required field names
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        missing = [field for field in required_fields if not data.get(field)]
        
        if missing:
            return False, f"Missing required fields: {', '.join(missing)}"
        
        return True, None
    
    @staticmethod
    def parse_decimal(value, field_name="value"):
        """
        Parse value to Decimal with error handling
        
        Args:
            value: Value to parse
            field_name: Name of field for error message
            
        Returns:
            Decimal value
            
        Raises:
            ValueError: If value cannot be parsed
        """
        try:
            return Decimal(str(value))
        except (InvalidOperation, ValueError, TypeError):
            raise ValueError(f"Invalid decimal value for {field_name}: {value}")
    
    @staticmethod
    def parse_date(value, field_name="date"):
        """
        Parse value to date with error handling
        
        Args:
            value: Value to parse (ISO format string)
            field_name: Name of field for error message
            
        Returns:
            date object
            
        Raises:
            ValueError: If value cannot be parsed
        """
        if not value:
            return None
        
        try:
            if isinstance(value, date):
                return value
            if isinstance(value, datetime):
                return value.date()
            return date.fromisoformat(str(value))
        except (ValueError, AttributeError):
            raise ValueError(f"Invalid date format for {field_name}: {value}. Expected YYYY-MM-DD")
    
    @staticmethod
    def parse_boolean(value, field_name="value"):
        """
        Parse value to boolean
        
        Args:
            value: Value to parse
            field_name: Name of field for error message
            
        Returns:
            Boolean value
        """
        if isinstance(value, bool):
            return value
        
        if isinstance(value, str):
            return value.lower() in ('true', '1', 'yes', 'on')
        
        return bool(value)
    
    @staticmethod
    def parse_integer(value, field_name="value", min_value=None, max_value=None):
        """
        Parse value to integer with optional range validation
        
        Args:
            value: Value to parse
            field_name: Name of field for error message
            min_value: Optional minimum value
            max_value: Optional maximum value
            
        Returns:
            Integer value
            
        Raises:
            ValueError: If value cannot be parsed or is out of range
        """
        try:
            int_value = int(value)
            
            if min_value is not None and int_value < min_value:
                raise ValueError(f"{field_name} must be at least {min_value}")
            
            if max_value is not None and int_value > max_value:
                raise ValueError(f"{field_name} must be at most {max_value}")
            
            return int_value
            
        except (ValueError, TypeError) as e:
            if "must be" in str(e):
                raise
            raise ValueError(f"Invalid integer value for {field_name}: {value}")


# ============================================================================
# RESPONSE FORMATTING UTILITIES
# ============================================================================

class ResponseFormatter:
    """Utilities for formatting API responses"""
    
    @staticmethod
    def success(data=None, message=None, **kwargs):
        """
        Format a success response
        
        Args:
            data: Response data (dict or list)
            message: Success message
            **kwargs: Additional fields to include in response
            
        Returns:
            Tuple of (response_dict, status_code)
        """
        response = {'success': True}
        
        if data is not None:
            if isinstance(data, dict):
                response.update(data)
            else:
                response['data'] = data
        
        if message:
            response['message'] = message
        
        response.update(kwargs)
        
        return jsonify(response), 200
    
    @staticmethod
    def created(data=None, message=None, **kwargs):
        """
        Format a 201 Created response
        
        Args:
            data: Response data
            message: Success message
            **kwargs: Additional fields
            
        Returns:
            Tuple of (response_dict, status_code)
        """
        response = {'success': True}
        
        if data is not None:
            response.update(data if isinstance(data, dict) else {'data': data})
        
        if message:
            response['message'] = message
        
        response.update(kwargs)
        
        return jsonify(response), 201
    
    @staticmethod
    def error(message, status_code=400, error_type=None, **kwargs):
        """
        Format an error response
        
        Args:
            message: Error message
            status_code: HTTP status code
            error_type: Optional error type/category
            **kwargs: Additional fields
            
        Returns:
            Tuple of (response_dict, status_code)
        """
        response = {
            'success': False,
            'error': error_type or 'Error',
            'message': message
        }
        
        response.update(kwargs)
        
        return jsonify(response), status_code


# ============================================================================
# AUTHENTICATION/AUTHORIZATION DECORATORS
# ============================================================================

def require_user_level(allowed_levels):
    """
    Decorator to require the current user's `user_level` be in `allowed_levels`.
    Admins (is_admin / 'admin' role) always pass regardless of user_level.

    Args:
        allowed_levels: List of allowed user levels (e.g., ['corporate', 'branch_manager'])
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            from app.auth import get_current_user as _get_user
            user = _get_user()
            if not user:
                return jsonify({'error': 'Authentication required'}), 401
            if user_is_admin(user) or user.user_level in allowed_levels:
                return f(*args, **kwargs)
            return jsonify({
                'error': 'Insufficient permissions',
                'message': f'Requires one of: {", ".join(allowed_levels)}'
            }), 403
        return decorated_function
    return decorator


def require_branch_access(f):
    """
    Decorator for routes with a `branch_id` URL kwarg — 403s unless the current
    user may access that branch (admin / can_view_all_clients, corporate user in
    the same brokerage, or branch_id in the user's own accessible branch set).
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        from app.auth import get_current_user as _get_user
        import models
        user = _get_user()
        if not user:
            return jsonify({'error': 'Authentication required'}), 401
        if user_is_admin(user) or user.can_view_all_clients:
            return f(*args, **kwargs)
        branch_id = kwargs.get('branch_id')
        if branch_id is not None:
            try:
                branch_id = int(branch_id)
            except (TypeError, ValueError):
                return jsonify({'error': 'Invalid branch_id'}), 400
        if user.user_level == 'corporate':
            branch = models.Branch.query.get(branch_id) if branch_id is not None else None
            if branch is not None and user.brokerage_id and branch.brokerage_id == user.brokerage_id:
                return f(*args, **kwargs)
        elif branch_id is not None and branch_id in get_account_branch_scope(user):
            return f(*args, **kwargs)
        return jsonify({'error': 'Branch access denied'}), 403
    return decorated_function


# ============================================================================
# PAGINATION UTILITIES
# ============================================================================

class Paginator:
    """Utilities for paginating API responses"""
    
    @staticmethod
    def paginate(query, page=1, per_page=50, max_per_page=100):
        """
        Paginate a SQLAlchemy query
        
        Args:
            query: SQLAlchemy query object
            page: Page number (1-indexed)
            per_page: Items per page
            max_per_page: Maximum items per page
            
        Returns:
            Dictionary with pagination info and items
        """
        # Validate pagination params
        page = max(1, page)
        per_page = min(max(1, per_page), max_per_page)
        
        # Get total count
        total = query.count()
        
        # Calculate pagination
        total_pages = (total + per_page - 1) // per_page
        offset = (page - 1) * per_page
        
        # Get items
        items = query.limit(per_page).offset(offset).all()
        
        return {
            'items': items,
            'page': page,
            'per_page': per_page,
            'total': total,
            'total_pages': total_pages,
            'has_next': page < total_pages,
            'has_prev': page > 1
        }
    
    @staticmethod
    def format_paginated_response(pagination, item_serializer=None):
        """
        Format a paginated response for JSON output
        
        Args:
            pagination: Dictionary from paginate()
            item_serializer: Optional function to serialize each item
            
        Returns:
            Dictionary ready for jsonify()
        """
        items = pagination['items']
        
        if item_serializer:
            items = [item_serializer(item) for item in items]
        elif hasattr(items[0] if items else None, 'to_dict'):
            items = [item.to_dict() for item in items]
        
        return {
            'success': True,
            'items': items,
            'pagination': {
                'page': pagination['page'],
                'per_page': pagination['per_page'],
                'total': pagination['total'],
                'total_pages': pagination['total_pages'],
                'has_next': pagination['has_next'],
                'has_prev': pagination['has_prev']
            }
        }


# ============================================================================
# QUERY PARAMETER PARSING
# ============================================================================

class QueryParser:
    """Utilities for parsing query parameters"""
    
    @staticmethod
    def get_pagination_params(default_per_page=50):
        """
        Get pagination parameters from request
        
        Returns:
            Tuple of (page, per_page)
        """
        page = RequestValidator.parse_integer(
            request.args.get('page', 1),
            'page',
            min_value=1
        )
        
        per_page = RequestValidator.parse_integer(
            request.args.get('per_page', default_per_page),
            'per_page',
            min_value=1,
            max_value=100
        )
        
        return page, per_page
    
    @staticmethod
    def get_date_range_params():
        """
        Get date range parameters from request
        
        Returns:
            Tuple of (start_date, end_date)
        """
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        if start_date:
            start_date = RequestValidator.parse_date(start_date, 'start_date')
        
        if end_date:
            end_date = RequestValidator.parse_date(end_date, 'end_date')
        
        return start_date, end_date
    
    @staticmethod
    def get_boolean_param(param_name, default=None):
        """
        Get boolean parameter from request
        
        Args:
            param_name: Name of parameter
            default: Default value if not provided
            
        Returns:
            Boolean value or None
        """
        value = request.args.get(param_name)
        
        if value is None:
            return default
        
        return RequestValidator.parse_boolean(value, param_name)
    
    @staticmethod
    def get_integer_param(param_name, default=None, min_value=None, max_value=None):
        """
        Get integer parameter from request
        
        Args:
            param_name: Name of parameter
            default: Default value if not provided
            min_value: Optional minimum value
            max_value: Optional maximum value
            
        Returns:
            Integer value or None
        """
        value = request.args.get(param_name)
        
        if value is None:
            return default
        
        return RequestValidator.parse_integer(value, param_name, min_value, max_value)


# ============================================================================
# DATA SERIALIZATION HELPERS
# ============================================================================

class DataSerializer:
    """Utilities for serializing data to JSON-safe formats"""
    
    @staticmethod
    def serialize_decimal(value):
        """Convert Decimal to float for JSON"""
        return float(value) if value is not None else None
    
    @staticmethod
    def serialize_date(value):
        """Convert date/datetime to ISO format string"""
        if value is None:
            return None
        if isinstance(value, datetime):
            return value.isoformat()
        if isinstance(value, date):
            return value.isoformat()
        return str(value)
    
    @staticmethod
    def serialize_model(model, include_fields=None, exclude_fields=None):
        """
        Serialize a SQLAlchemy model to dictionary
        
        Args:
            model: SQLAlchemy model instance
            include_fields: Optional list of fields to include
            exclude_fields: Optional list of fields to exclude
            
        Returns:
            Dictionary representation
        """
        if hasattr(model, 'to_dict'):
            data = model.to_dict()
        else:
            data = {c.name: getattr(model, c.name) for c in model.__table__.columns}
        
        if include_fields:
            data = {k: v for k, v in data.items() if k in include_fields}
        
        if exclude_fields:
            data = {k: v for k, v in data.items() if k not in exclude_fields}
        
        return data


def guard_coverage_request(shell_model, in_scope):
    """Flask before_request guard covering legacy coverage asset, detail, and change-log routes."""
    from flask import abort
    from app.auth import get_current_user
    from app.extensions import db
    from app.services.policy.history_service import (
        PolicyHistoryError,
        lock_coverage_policy,
        require_current_term,
        require_mutable_transaction,
    )
    import models

    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return None
    # Legacy conversion's policy_id identifies a PolicyTerm, not a coverage shell.
    if request.endpoint and request.endpoint.endswith(".convert_legacy_policy"):
        term = db.session.get(models.PolicyTerm, (request.view_args or {}).get("policy_id"))
        if term is None or not policy_in_scope(get_current_user(), term):
            abort(404)
        try:
            require_current_term(term)
        except PolicyHistoryError as exc:
            db.session.rollback()
            return jsonify({"success": False, "error": str(exc)}), 400
        return None
    shell_id = (request.view_args or {}).get("policy_id")
    if shell_id is None or request.path.endswith("/changes/start"):
        return None
    shell = db.session.get(shell_model, shell_id)
    if shell is None or not in_scope(get_current_user(), shell):
        abort(404)
    try:
        lock_coverage_policy(shell)
        if request.path.endswith("/financials"):
            log_model = models.AutoChangeLog if shell_model is models.AutoPolicy else models.HomePolicyChangeLog
            log = db.session.get(log_model, request.view_args["log_id"])
            parent_field = "auto_policy_id" if shell_model is models.AutoPolicy else "home_policy_id"
            parent_id = getattr(log, parent_field) if log else None
            if log is None or parent_id != shell.id:
                abort(404)
            if log.linked_policy_event_id:
                require_mutable_transaction(db.session.get(models.PolicyTransaction, log.linked_policy_event_id))
            data = request.get_json(silent=True) or {}
            if "linked_policy_event_id" in data and data["linked_policy_event_id"] != log.linked_policy_event_id:
                if log.linked_policy_event_id is not None:
                    raise PolicyHistoryError("A bound coverage change cannot be detached or reassigned through financial edits.")
                event_id = data["linked_policy_event_id"]
                if not isinstance(event_id, int) or isinstance(event_id, bool):
                    raise PolicyHistoryError("A linked transaction ID must be an integer.")
                event = db.session.get(models.PolicyTransaction, event_id)
                if event is None or event.policy_id != shell.linked_policy_id:
                    raise PolicyHistoryError("The linked transaction must belong to this coverage policy's bound term.")
                require_mutable_transaction(event)
    except PolicyHistoryError as exc:
        db.session.rollback()
        return jsonify({"success": False, "error": str(exc)}), 400
    return None
