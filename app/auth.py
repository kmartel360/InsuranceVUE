from flask import Blueprint, request, jsonify, g
from flask_httpauth import HTTPTokenAuth
from app.utils.password import hash_password, verify_password
from datetime import datetime, timedelta
from app.extensions import db, limiter
import models
import jwt
import os
import uuid

auth_bp = Blueprint('auth', __name__, url_prefix='/api/auth')

# JWT Configuration
JWT_SECRET = os.getenv('SECRET_KEY', 'change-me')
JWT_ALGORITHM = 'HS256'
JWT_EXPIRATION_HOURS = 24  # Token expires after 24 hours

# Create HTTPTokenAuth instance for APIFairy
token_auth = HTTPTokenAuth(scheme='Bearer')


@token_auth.verify_token
def verify_bearer_token(token):
    """
    Verify JWT token for APIFairy @authenticate decorator.

    This function is called by HTTPTokenAuth when @authenticate(token_auth) is used.
    Returns the user object if token is valid, None otherwise.
    """
    if not token:
        return None

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        # Reject tokens that have been explicitly revoked (logout blacklist)
        jti = payload.get('jti')
        if jti and models.TokenBlacklist.query.filter_by(jti=jti).first():
            return None

        user = models.User.query.get(payload['user_id'])
        if user and user.active:
            g.current_user = user
            return user
        return None
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None
    except Exception:
        return None


@token_auth.error_handler
def token_auth_error(status):
    """
    Custom error handler for authentication failures.
    Returns JSON error response for APIFairy.
    """
    if status == 401:
        return jsonify({
            'error': 'Unauthorized',
            'message': 'Invalid or expired authentication token'
        }), 401
    return jsonify({
        'error': 'Authentication required',
        'message': 'Please provide a valid Bearer token'
    }), 401


def generate_token(user, expiration_hours=None):
    """Generate JWT token for a user.

    Args:
        user: User model instance
        expiration_hours: Override the default expiry (e.g. 1 for password-reset tokens)
    """
    hours = expiration_hours if expiration_hours is not None else JWT_EXPIRATION_HOURS
    payload = {
        'jti': str(uuid.uuid4()),  # Unique token ID — used for server-side blacklisting
        'user_id': user.id,
        'email': user.email,
        'username': user.username,
        'exp': datetime.utcnow() + timedelta(hours=hours),
        'iat': datetime.utcnow()
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return token


def verify_token(token):
    """Verify JWT token and return payload, or None if invalid/blacklisted."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        # Reject blacklisted tokens
        jti = payload.get('jti')
        if jti and models.TokenBlacklist.query.filter_by(jti=jti).first():
            return None
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


@auth_bp.route('/register', methods=['POST'])
def register():
    """Self-registration is disabled. Users must be created by an administrator."""
    return jsonify({
        'error': 'Registration is disabled. Contact your administrator to create an account.'
    }), 403


@auth_bp.route('/login', methods=['POST'])
@limiter.limit('20 per minute; 100 per hour')
def login():
    """Login user and return JWT token"""
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    email = data.get('email', '').strip()
    password = data.get('password', '')
    
    if not email or not password:
        return jsonify({'error': 'Email and password are required'}), 400
    
    # Find user by email
    user = models.User.query.filter_by(email=email).first()
    
    if not user:
        return jsonify({'error': 'Invalid email or password'}), 401
    
    # Verify password
    password_valid = verify_password(password, user.password)
    
    if not password_valid:
        return jsonify({'error': 'Invalid email or password'}), 401
    
    # Check if user is active
    if not user.active:
        return jsonify({'error': 'Account is deactivated'}), 401
    
    # Generate token
    token = generate_token(user)
    
    # Return user data
    user_data = {
        'id': user.id,
        'email': user.email,
        'username': user.username,
        'active': user.active,
        'is_admin': user.is_admin,
        'brokerage_id': user.brokerage_id,
        'branch_id': user.branch_id,
        'roles': [{'id': role.id, 'name': role.name} for role in user.roles]
    }
    
    return jsonify({
        'access_token': token,
        'user': user_data,
        'message': 'Login successful'
    }), 200


@auth_bp.route('/logout', methods=['POST'])
def logout():
    """Logout user — blacklists the current JWT so it cannot be reused."""
    auth_header = request.headers.get('Authorization', '')
    if auth_header.startswith('Bearer '):
        token = auth_header.split(' ', 1)[1]
        try:
            # Decode without blacklist check so we can read the jti before revoking
            payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            jti = payload.get('jti')
            if jti:
                exp_ts = payload.get('exp')
                expires_at = (
                    datetime.utcfromtimestamp(exp_ts) if exp_ts
                    else datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS)
                )
                # Only insert if not already revoked
                if not models.TokenBlacklist.query.filter_by(jti=jti).first():
                    entry = models.TokenBlacklist(
                        jti=jti,
                        user_id=payload['user_id'],
                        expires_at=expires_at,
                    )
                    db.session.add(entry)
                    db.session.commit()
        except (jwt.InvalidTokenError, KeyError):
            # Expired or malformed token — nothing to blacklist
            pass
    return jsonify({'message': 'Logout successful'}), 200


@auth_bp.route('/forgot-password', methods=['POST'])
@limiter.limit('5 per minute; 20 per hour')
def forgot_password():
    """Generate password reset token for user"""
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    email = data.get('email', '').strip()
    
    if not email:
        return jsonify({'error': 'Email is required'}), 400
    
    # Find user
    user = models.User.query.filter_by(email=email).first()
    
    if not user:
        # Don't reveal if email exists or not for security
        return jsonify({'message': 'If that email exists, a reset link has been sent'}), 200
    
    # Generate reset token (valid for 1 hour)
    reset_token = generate_token(user, expiration_hours=1)
    
    # TODO: send reset_token via email in production.
    # Log to server console only — never expose the token in the API response.
    print(f"[PASSWORD-RESET] Token for {email} (send via email, do not expose in response): {reset_token}")

    return jsonify({
        'message': 'If that email is registered, a password reset link has been sent.'
    }), 200


@auth_bp.route('/reset-password', methods=['POST'])
@limiter.limit('10 per minute')
def reset_password():
    """Reset password using reset token"""
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    reset_token = data.get('reset_token', '').strip()
    new_password = data.get('new_password', '')
    
    if not reset_token:
        return jsonify({'error': 'Reset token is required'}), 400
    
    if not new_password:
        return jsonify({'error': 'New password is required'}), 400
    
    # Validate password strength
    if len(new_password) < 8:
        return jsonify({'error': 'Password must be at least 8 characters long'}), 400
    
    # Verify token and get user
    payload = verify_token(reset_token)
    
    if not payload:
        return jsonify({'error': 'Invalid or expired reset token'}), 401
    
    user = models.User.query.get(payload['user_id'])
    
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    # Update password
    try:
        user.password = hash_password(new_password)
        db.session.commit()
        
        return jsonify({'message': 'Password reset successful'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to reset password'}), 500


@auth_bp.route('/verify', methods=['GET'])
def verify():
    """Verify JWT token and return user data"""
    auth_header = request.headers.get('Authorization', '')
    
    if not auth_header.startswith('Bearer '):
        return jsonify({'error': 'No token provided'}), 401
    
    token = auth_header.split(' ')[1]
    payload = verify_token(token)
    
    if not payload:
        return jsonify({'error': 'Invalid or expired token'}), 401
    
    # Get user from database
    user = models.User.query.get(payload['user_id'])
    
    if not user or not user.active:
        return jsonify({'error': 'User not found or inactive'}), 401
    
    user_data = {
        'id': user.id,
        'email': user.email,
        'username': user.username,
        'active': user.active,
        'is_admin': user.is_admin,
        'brokerage_id': user.brokerage_id,
        'branch_id': user.branch_id,
        'roles': [{'id': role.id, 'name': role.name} for role in user.roles]
    }
    
    return jsonify({'user': user_data}), 200


@auth_bp.route('/ping')
def ping():
    return 'auth ok'


# Middleware to extract user from JWT token
def get_current_user():
    """Extract user from JWT token in request header"""
    auth_header = request.headers.get('Authorization', '')
    
    if not auth_header.startswith('Bearer '):
        return None
    
    token = auth_header.split(' ')[1]
    payload = verify_token(token)
    
    if not payload:
        return None
    
    user = models.User.query.get(payload['user_id'])
    return user


# Public endpoints that don't require authentication
PUBLIC_ENDPOINTS = [
    '/api/auth/login',
    # /auth/register is disabled — users are created by admins only
    '/api/auth/forgot-password',
    '/api/auth/reset-password',
    '/health',
    '/static',  # Static files
    # NOTE: /admin is NOT a public endpoint — it uses SecureAdminMixin (is_accessible check).
    # NOTE: /api/policy-types removed from public list; authenticated users only.
]

def is_public_endpoint(path):
    """Check if the request path is a public endpoint"""
    # Check exact matches
    if path in PUBLIC_ENDPOINTS:
        return True
    
    # Check prefix matches (for /static/*, /admin/*)
    for public_path in PUBLIC_ENDPOINTS:
        if path.startswith(public_path):
            return True
    
    # NOTE: public_token bypass removed — no endpoint currently validates the token,
    # so it was an unconditional authentication bypass. Re-add only after
    # implementing proper HMAC-signed token validation in the handler.
    return False


# Global authentication middleware - will be registered with app.before_request
def load_user_from_token():
    """
    Global authentication middleware that:
    1. Loads user from JWT token for each request
    2. Enforces authentication for all API endpoints (except public ones)
    3. Sets g.current_user and g.current_user_id for authenticated requests
    """
    # Skip auth for public endpoints
    if is_public_endpoint(request.path):
        return None
    
    # Skip auth for OPTIONS requests (CORS preflight)
    if request.method == 'OPTIONS':
        return None
    
    # Get Authorization header
    auth_header = request.headers.get('Authorization', '')
    
    # For API endpoints, require authentication
    if request.path.startswith('/api/'):
        # print(f"[AUTH] ========== AUTH CHECK ==========")
        # print(f"[AUTH] Method: {request.method}")
        # print(f"[AUTH] Path: {request.path}")
        # print(f"[AUTH] Content-Type: {request.content_type}")
        # print(f"[AUTH] Auth header present: {bool(auth_header)}")
        #print(f"[AUTH] Auth header value: {auth_header[:50] if auth_header else 'None'}...")
        
        if not auth_header or not auth_header.startswith('Bearer '):
            print("[AUTH] No Bearer token found - returning 401")
            return jsonify({
                'error': 'Authentication required',
                'message': 'Please provide a valid authentication token'
            }), 401
        
        # Extract and verify token
        token = auth_header.replace('Bearer ', '')
        payload = verify_token(token)
        
        # Check if token verification failed
        if not payload:
            print("[AUTH] Token verification failed")
            return jsonify({
                'error': 'Invalid or expired token',
                'message': 'Please log in again'
            }), 401
        
        # Load user from token payload
        user_id = payload.get('user_id')
        # print(f"[AUTH] User ID from token: {user_id}")
        
        if user_id:
            user = models.User.query.get(user_id)
          #  print(f"[AUTH] User found: {user.email if user else 'None'}")
          #  print(f"[AUTH] User active: {user.active if user else 'N/A'}")
            
            if user and user.active:
                g.current_user = user
                g.current_user_id = user.id
                # print(f"[AUTH] User authenticated: {user.id} - {user.email}")
                return None
            else:
                return jsonify({
                    'error': 'User not found or inactive',
                    'message': 'Please contact administrator'
                }), 401
        else:
            return jsonify({
                'error': 'Invalid token payload',
                'message': 'Token does not contain user information'
            }), 401
    
    # For non-API endpoints, try to load user if token exists (optional auth)
    elif auth_header and auth_header.startswith('Bearer '):
        token = auth_header.replace('Bearer ', '')
        payload = verify_token(token)
        if payload:
            user_id = payload.get('user_id')
            if user_id:
                user = models.User.query.get(user_id)
                if user and user.active:
                    g.current_user = user
                    g.current_user_id = user.id
