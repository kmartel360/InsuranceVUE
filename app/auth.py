from flask import Blueprint, request, jsonify, g, make_response, current_app, has_request_context
from flask_httpauth import HTTPTokenAuth
from app.utils.password import hash_password, verify_password
from datetime import datetime, timedelta
from app.extensions import db, limiter
from marshmallow import ValidationError as MarshmallowValidationError
import models
import jwt
import os
import re
import secrets
import uuid
import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

logger = logging.getLogger(__name__)

auth_bp = Blueprint('auth', __name__, url_prefix='/api/auth')

# JWT Configuration
JWT_SECRET = os.getenv('SECRET_KEY', 'change-me')
if not JWT_SECRET or JWT_SECRET in ('change-me', 'change-me-dev-only'):
    import logging as _log
    _log.getLogger(__name__).warning(
        'JWT_SECRET is using an insecure default. Set SECRET_KEY environment variable.'
    )
JWT_ALGORITHM = 'HS256'
JWT_EXPIRATION_HOURS = 1        # Access token — short-lived (1 hour)
REFRESH_TOKEN_EXPIRATION_DAYS = 30  # Refresh token — long-lived (30 days)


# ---------------------------------------------------------------------------
# Cookie helpers
# ---------------------------------------------------------------------------

def _cookie_secure() -> bool:
    """Return True when running in a production-like environment (HTTPS)."""
    return os.getenv('FLASK_ENV', 'production') != 'development'


def _set_auth_cookies(response, access_token: str, refresh_token: str | None = None, remember_me: bool = True) -> str:
    """Attach httpOnly auth cookies to *response* and return the CSRF token string."""
    secure = _cookie_secure()
    # SameSite=None requires Secure=True (browsers silently drop otherwise).
    # In local dev (HTTP) use Lax so cookies are actually stored.
    samesite = 'None' if secure else 'Lax'
    csrf = secrets.token_hex(32)
    response.set_cookie(
        'access_token', access_token,
        httponly=True, secure=secure, samesite=samesite,
        max_age=JWT_EXPIRATION_HOURS * 3600,
    )
    # csrf_token is intentionally NOT httpOnly so JS can read and echo it back.
    response.set_cookie(
        'csrf_token', csrf,
        httponly=False, secure=secure, samesite=samesite,
        max_age=JWT_EXPIRATION_HOURS * 3600,
    )
    if refresh_token is not None:
        # remember_me=True  → persistent cookie (survives browser restart)
        # remember_me=False → session cookie (cleared when browser closes)
        refresh_kwargs = dict(
            httponly=True, secure=secure, samesite=samesite,
            path='/api/auth/refresh',
        )
        if remember_me:
            refresh_kwargs['max_age'] = REFRESH_TOKEN_EXPIRATION_DAYS * 86400
        response.set_cookie('refresh_token', refresh_token, **refresh_kwargs)
    return csrf


def _clear_auth_cookies(response) -> None:
    """Expire all auth cookies on *response*."""
    secure = _cookie_secure()
    for name in ('access_token', 'csrf_token'):
        response.set_cookie(name, '', expires=0, secure=secure, samesite='None')
    response.set_cookie(
        'refresh_token', '', expires=0, secure=secure,
        samesite='None', path='/api/auth/refresh',
    )


def _validate_password_strength(password: str) -> str | None:
    """Return an error message if the password is too weak, otherwise None."""
    if len(password) < 12:
        return 'Password must be at least 12 characters'
    if not re.search(r'[A-Z]', password):
        return 'Password must contain at least one uppercase letter'
    if not re.search(r'[a-z]', password):
        return 'Password must contain at least one lowercase letter'
    if not re.search(r'[0-9]', password):
        return 'Password must contain at least one number'
    return None


def _send_reset_email(to_email: str, reset_token: str) -> None:
    """Send a password-reset link via Gmail SMTP (STARTTLS on port 587).

    Reads GMAIL_USER, GMAIL_APP_PASSWORD, and FRONTEND_URL from environment.
    Raises RuntimeError if credentials are not configured.
    Logs a warning and raises on SMTP failure so the caller can handle it.
    """
    gmail_user = os.environ.get('GMAIL_USER', '').strip()
    gmail_password = os.environ.get('GMAIL_APP_PASSWORD', '').strip()
    frontend_url = os.environ.get('FRONTEND_URL', 'http://localhost:5173').rstrip('/')

    if not gmail_user or not gmail_password:
        raise RuntimeError(
            'GMAIL_USER and GMAIL_APP_PASSWORD environment variables must be set '
            'to send password-reset emails.'
        )

    reset_link = f'{frontend_url}/reset-password?token={reset_token}'

    msg = MIMEMultipart('alternative')
    msg['Subject'] = 'InsureManager — Password Reset'
    msg['From'] = f'InsureManager <{gmail_user}>'
    msg['To'] = to_email

    text_body = (
        f'You requested a password reset for InsureManager.\n\n'
        f'Click the link below to set a new password (valid for 1 hour):\n\n'
        f'{reset_link}\n\n'
        f'If you did not request this, you can safely ignore this email.'
    )
    html_body = f'''\
<html><body style="font-family:sans-serif;color:#333;max-width:480px;margin:auto">
  <h2 style="color:#1d4ed8">InsureManager — Password Reset</h2>
  <p>You requested a password reset. Click the button below to set a new password.
     This link is valid for <strong>1 hour</strong>.</p>
  <p style="margin:24px 0">
    <a href="{reset_link}"
       style="background:#1d4ed8;color:#fff;padding:10px 20px;border-radius:6px;text-decoration:none;font-weight:600">
      Reset My Password
    </a>
  </p>
  <p style="font-size:12px;color:#888">
    Or copy this link: <a href="{reset_link}">{reset_link}</a>
  </p>
  <p style="font-size:12px;color:#888">If you did not request this, ignore this email.</p>
</body></html>'''

    msg.attach(MIMEText(text_body, 'plain'))
    msg.attach(MIMEText(html_body, 'html'))

    with smtplib.SMTP('smtp.gmail.com', 587, timeout=10) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(gmail_user, gmail_password)
        server.sendmail(gmail_user, to_email, msg.as_string())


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

        # Reject non-access tokens (e.g. refresh or password-reset tokens)
        if payload.get('type') != 'access':
            return None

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


def generate_token(user, expiration_hours=None, token_type='access'):
    """Generate a signed access JWT for a user.

    Args:
        user: User model instance
        expiration_hours: Override the default expiry.
        token_type: JWT ``type`` claim — 'access' (default) or 'password_reset'.
    """
    if expiration_hours is not None:
        hours = expiration_hours
    else:
        try:
            from app.utils.settings_service import SettingsService
            hours = int(SettingsService.get('auth.access_token_expiry_hours', default=JWT_EXPIRATION_HOURS))
        except Exception:
            hours = JWT_EXPIRATION_HOURS
    payload = {
        'jti': str(uuid.uuid4()),
        'type': token_type,
        'user_id': user.id,
        'email': user.email,
        'username': user.username,
        'exp': datetime.utcnow() + timedelta(hours=hours),
        'iat': datetime.utcnow(),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def generate_refresh_token(user) -> str:
    """Generate a long-lived refresh JWT and persist its JTI in RefreshToken.

    Each call commits a new RefreshToken row.  The token can be revoked
    server-side by setting that row's ``revoked`` flag.
    """
    jti = str(uuid.uuid4())
    expires_at = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRATION_DAYS)
    payload = {
        'jti': jti,
        'type': 'refresh',
        'user_id': user.id,
        'exp': expires_at,
        'iat': datetime.utcnow(),
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    db.session.add(models.RefreshToken(jti=jti, user_id=user.id, expires_at=expires_at))
    db.session.commit()
    return token


def verify_token(token: str, expected_type: str = 'access') -> dict | None:
    """Decode and validate a JWT.  Returns the payload or None on failure.

    Args:
        token: The raw JWT string.
        expected_type: Required value of the ``type`` claim.  Tokens with a
                       different type are rejected even if the signature is valid.
    """
    payload, _ = _verify_token_with_reason(token, expected_type)
    return payload


def _verify_token_with_reason(
    token: str, expected_type: str = 'access'
) -> tuple[dict | None, str | None]:
    """Decode and validate a JWT.  Returns ``(payload, None)`` on success or
    ``(None, error_code)`` on failure.

    Error codes:
        TOKEN_EXPIRED      — valid signature but past the ``exp`` claim
        TOKEN_REVOKED      — JTI found in the blacklist
        TOKEN_INVALID      — malformed, bad signature, or wrong type
    """
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        if payload.get('type') != expected_type:
            return None, 'TOKEN_INVALID'
        jti = payload.get('jti')
        if jti and models.TokenBlacklist.query.filter_by(jti=jti).first():
            return None, 'TOKEN_REVOKED'
        return payload, None
    except jwt.ExpiredSignatureError:
        return None, 'TOKEN_EXPIRED'
    except jwt.InvalidTokenError:
        return None, 'TOKEN_INVALID'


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
    from app.api.schemas import LoginSchema
    try:
        data = LoginSchema().load(request.get_json() or {})
    except MarshmallowValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    email       = data['email'].strip()
    password    = data['password']
    remember_me = data['remember_me']
    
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
    
    # Generate token pair
    access_token = generate_token(user)
    refresh_token = generate_refresh_token(user)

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

    # Build the response object first (cookies need a Response to attach to),
    # then set cookies and patch the CSRF token into the body so cross-origin
    # JS frontends can store it in localStorage and echo it as X-CSRF-Token.
    resp = make_response('', 200)
    csrf = _set_auth_cookies(resp, access_token, refresh_token, remember_me=remember_me)
    resp.set_data(jsonify({
        'user': user_data,
        'message': 'Login successful',
        'csrf_token': csrf,
        'access_token': access_token,
        'refresh_token': refresh_token,
    }).get_data())
    resp.headers['Content-Type'] = 'application/json'
    return resp


@auth_bp.route('/logout', methods=['POST'])
def logout():
    """Logout user — blacklists the access JWT and revokes the refresh token."""
    data = request.get_json(silent=True) or {}

    # Blacklist the access token so it cannot be reused within its 1-hour window.
    # Accept cookie-based token first, fall back to Authorization header.
    token = request.cookies.get('access_token', '')
    if not token:
        auth_header = request.headers.get('Authorization', '')
        if auth_header.startswith('Bearer '):
            token = auth_header.split(' ', 1)[1]

    if token:
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            jti = payload.get('jti')
            if jti:
                exp_ts = payload.get('exp')
                expires_at = (
                    datetime.utcfromtimestamp(exp_ts) if exp_ts
                    else datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS)
                )
                if not models.TokenBlacklist.query.filter_by(jti=jti).first():
                    db.session.add(models.TokenBlacklist(
                        jti=jti, user_id=payload['user_id'], expires_at=expires_at,
                    ))
        except (jwt.InvalidTokenError, KeyError):
            pass

    # Revoke the refresh token — cookie first, then JSON body fallback.
    refresh_token_str = request.cookies.get('refresh_token', '') or data.get('refresh_token', '')
    if refresh_token_str:
        try:
            rt_payload = jwt.decode(
                refresh_token_str, JWT_SECRET, algorithms=[JWT_ALGORITHM],
                options={'verify_exp': False},
            )
            rt_jti = rt_payload.get('jti')
            if rt_jti:
                rt_record = models.RefreshToken.query.filter_by(jti=rt_jti).first()
                if rt_record and not rt_record.revoked:
                    rt_record.revoked = True
        except jwt.InvalidTokenError:
            pass

    db.session.commit()
    resp = make_response(jsonify({'message': 'Logout successful'}), 200)
    _clear_auth_cookies(resp)
    return resp


@auth_bp.route('/refresh', methods=['POST'])
@limiter.limit('60 per minute')
def refresh():
    """Issue a fresh token pair given a valid refresh token (token rotation)."""
    # Accept cookie-based refresh token first, fall back to JSON body.
    refresh_token_str = request.cookies.get('refresh_token', '').strip()
    if not refresh_token_str:
        data = request.get_json(silent=True) or {}
        refresh_token_str = data.get('refresh_token', '').strip()
    if not refresh_token_str:
        return jsonify({'error': 'Refresh token is required'}), 401

    try:
        payload = jwt.decode(refresh_token_str, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        return jsonify({'error': 'Refresh token has expired, please log in again'}), 401
    except jwt.InvalidTokenError:
        return jsonify({'error': 'Invalid refresh token'}), 401

    if payload.get('type') != 'refresh':
        return jsonify({'error': 'Invalid token type'}), 401

    jti = payload.get('jti')
    db_token = models.RefreshToken.query.filter_by(jti=jti).first()
    if not db_token:
        return jsonify({'error': 'Refresh token not recognised'}), 401

    if db_token.revoked:
        # Reuse of a revoked token may indicate theft — in production, invalidate
        # all active refresh tokens for this user as a precaution. In development,
        # just reject this specific token (avoids blowing up sessions on server restart).
        import os
        if os.getenv('FLASK_ENV', 'production') != 'development':
            models.RefreshToken.query.filter_by(
                user_id=payload.get('user_id'), revoked=False
            ).update({'revoked': True})
            db.session.commit()
            logger.warning(
                'Revoked refresh token reuse for user_id=%s — all tokens invalidated',
                payload.get('user_id'),
            )
        else:
            logger.warning(
                'Revoked refresh token reuse for user_id=%s (dev mode — single token rejected)',
                payload.get('user_id'),
            )
        return jsonify({'error': 'Refresh token already used, please log in again'}), 401

    user = models.User.query.get(payload['user_id'])
    if not user or not user.active:
        return jsonify({'error': 'User not found or inactive'}), 401

    import os as _os
    import json as _json
    if _os.getenv('FLASK_ENV', 'production') == 'development':
        # Dev mode: skip rotation — reuse the same refresh token so stale cookies
        # don't accumulate across server restarts / hot-reloads.
        new_access_token = generate_token(user)
        resp = make_response('', 200)
        csrf = _set_auth_cookies(resp, new_access_token, refresh_token_str)
        resp.set_data(_json.dumps({
            'message': 'Token refreshed',
            'csrf_token': csrf,
            'access_token': new_access_token,
            'refresh_token': refresh_token_str,
        }))
        resp.headers['Content-Type'] = 'application/json'
        return resp

    # Production: rotate — revoke the old token, issue a fresh pair
    db_token.revoked = True
    new_access_token = generate_token(user)
    new_refresh_token = generate_refresh_token(user)  # commits new RefreshToken row

    resp = make_response('', 200)
    csrf = _set_auth_cookies(resp, new_access_token, new_refresh_token)
    # Include csrf_token and tokens in body so the cross-origin frontend and mobile
    # clients can store them without relying on Set-Cookie headers.
    resp.set_data(_json.dumps({
        'message': 'Token refreshed',
        'csrf_token': csrf,
        'access_token': new_access_token,
        'refresh_token': new_refresh_token,
    }))
    resp.headers['Content-Type'] = 'application/json'
    return resp


@auth_bp.route('/forgot-password', methods=['POST'])
@limiter.limit('5 per minute; 20 per hour')
def forgot_password():
    """Generate password reset token for user"""
    from app.api.schemas import ForgotPasswordSchema
    try:
        data = ForgotPasswordSchema().load(request.get_json() or {})
    except MarshmallowValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    email = data['email'].strip()
    
    # Find user
    user = models.User.query.filter_by(email=email).first()
    
    if not user:
        # Don't reveal if email exists or not for security
        return jsonify({'message': 'If that email exists, a reset link has been sent'}), 200
    
    # Generate reset token — lifetime from settings, fallback to 1 hour
    try:
        from app.utils.settings_service import SettingsService
        _reset_hours = int(SettingsService.get('auth.password_reset_expiry_hours', default=1))
    except Exception:
        _reset_hours = 1
    reset_token = generate_token(user, expiration_hours=_reset_hours, token_type='password_reset')

    try:
        _send_reset_email(user.email, reset_token)
    except RuntimeError as exc:
        # Credentials not configured — log server-side, return generic message
        logger.error('Password reset email not configured: %s', exc)
        return jsonify({
            'message': 'If that email is registered, a password reset link has been sent.'
        }), 200
    except Exception:
        logger.exception('Failed to send password reset email to %s', email)
        # Still return the generic message — don't leak whether the email exists
        return jsonify({
            'message': 'If that email is registered, a password reset link has been sent.'
        }), 200

    return jsonify({
        'message': 'If that email is registered, a password reset link has been sent.'
    }), 200


@auth_bp.route('/reset-password', methods=['POST'])
@limiter.limit('10 per minute')
def reset_password():
    """Reset password using reset token"""
    from app.api.schemas import ResetPasswordSchema
    try:
        data = ResetPasswordSchema().load(request.get_json() or {})
    except MarshmallowValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    reset_token  = data['reset_token']
    new_password = data['new_password']

    # Verify token and get user
    payload = verify_token(reset_token, expected_type='password_reset')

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
    try:
        # Accept cookie-based token first, fall back to Authorization header.
        token = request.cookies.get('access_token', '')
        if not token:
            auth_header = request.headers.get('Authorization', '')
            if auth_header.startswith('Bearer '):
                token = auth_header.split(' ', 1)[1]

        if not token:
            return jsonify({'error': 'No token provided'}), 401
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

        # Return the csrf_token from the request cookie so cross-origin JS
        # frontends can sync localStorage on every page load / session restore.
        csrf_token = request.cookies.get('csrf_token', '')
        return jsonify({'user': user_data, 'csrf_token': csrf_token}), 200
    except Exception:
        import logging
        logging.getLogger(__name__).exception('Unhandled error in /auth/verify')
        return jsonify({'error': 'Internal server error'}), 500


@auth_bp.route('/ping')
def ping():
    return 'auth ok'


# ---------------------------------------------------------------------------
# Sign in with Google — explicit-link only, no self-registration.
# OAuth plumbing lives in app/services/google/oauth_service.py; the actual
# callback (shared with Calendar/Contacts connect) is in app/api/google_auth.py.
# ---------------------------------------------------------------------------

@auth_bp.route('/google/login-url', methods=['GET'])
def google_login_url():
    """Public: authorization URL for the 'Sign in with Google' button (no session required)."""
    from app.services.google.logging_setup import get_google_auth_logger
    gauth_log = get_google_auth_logger()

    if not current_app.config.get('GOOGLE_CLIENT_ID'):
        gauth_log.error('google_login_url: GOOGLE_CLIENT_ID not configured')
        return jsonify({'error': 'Google sign-in is not configured'}), 503

    from app.services.google import oauth_service
    try:
        state = oauth_service.make_state_token(purpose='login')
        auth_url = oauth_service.build_auth_url(state, scopes=oauth_service.LOGIN_SCOPES)
        gauth_log.info('google_login_url: generated auth URL for anonymous login attempt')
        return jsonify({'auth_url': auth_url})
    except Exception:
        gauth_log.exception('google_login_url: failed to build auth URL')
        return jsonify({'error': 'Failed to start Google sign-in'}), 500


@auth_bp.route('/google/link-url', methods=['GET'])
def google_link_url():
    """Protected: authorization URL to link the current (already logged-in) user's Google identity."""
    from app.services.google.logging_setup import get_google_auth_logger
    gauth_log = get_google_auth_logger()

    user = getattr(g, 'current_user', None)
    if not user:
        return jsonify({'error': 'Authentication required'}), 401
    if not current_app.config.get('GOOGLE_CLIENT_ID'):
        gauth_log.error('google_link_url: GOOGLE_CLIENT_ID not configured (user=%s)', user.id)
        return jsonify({'error': 'Google sign-in is not configured'}), 503

    from app.services.google import oauth_service
    try:
        state = oauth_service.make_state_token(user.id, purpose='login_link')
        auth_url = oauth_service.build_auth_url(state, scopes=oauth_service.LOGIN_SCOPES)
        gauth_log.info('google_link_url: generated auth URL for user=%s', user.id)
        return jsonify({'auth_url': auth_url})
    except Exception:
        gauth_log.exception('google_link_url: failed to build auth URL (user=%s)', user.id)
        return jsonify({'error': 'Failed to start Google sign-in'}), 500


@auth_bp.route('/google/status', methods=['GET'])
def google_signin_status():
    """Protected: whether the current user has a linked Google Sign-In identity."""
    user = getattr(g, 'current_user', None)
    if not user:
        return jsonify({'error': 'Authentication required'}), 401
    return jsonify({'linked': bool(user.google_sub), 'email': user.google_login_email})


@auth_bp.route('/google/unlink', methods=['DELETE'])
def google_unlink():
    """Protected: remove the current user's linked Google Sign-In identity."""
    user = getattr(g, 'current_user', None)
    if not user:
        return jsonify({'error': 'Authentication required'}), 401
    user.google_sub = None
    user.google_login_email = None
    db.session.commit()
    from app.services.google.logging_setup import get_google_auth_logger
    get_google_auth_logger().info('google_unlink: user=%s unlinked Google Sign-In', user.id)
    return jsonify({'message': 'Google Sign-In unlinked'})


# Middleware to extract user from JWT token
def get_current_user():
    """Extract user from JWT token in request cookie or header"""
    if not has_request_context():
        return None
    token = request.cookies.get('access_token', '')
    if not token:
        auth_header = request.headers.get('Authorization', '')
        if auth_header.startswith('Bearer '):
            token = auth_header.split(' ', 1)[1]

    if not token:
        return None
    payload = verify_token(token)
    
    if not payload:
        return None
    
    user = models.User.query.get(payload['user_id'])
    return user


# Public endpoints that don't require authentication
PUBLIC_ENDPOINTS = [
    '/api/auth/login',
    # /auth/register is disabled — users are created by admins only
    '/api/auth/refresh',
    '/api/auth/forgot-password',
    '/api/auth/reset-password',
    '/api/auth/google/login-url',  # Sign in with Google — generates auth URL before any session exists
    '/api/copilot/github/callback',  # GitHub OAuth callback — state-bound user linking
    '/health',
    '/static',  # Static files
    # NOTE: /admin is NOT a public endpoint — it uses SecureAdminMixin (is_accessible check).
    # NOTE: /api/policy-types removed from public list; authenticated users only.
    '/auth/google/callback',  # Google OAuth callback — no JWT (browser redirect from Google)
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
    
    # Get token from cookie first, then Authorization header
    token = request.cookies.get('access_token', '')
    if not token:
        auth_header = request.headers.get('Authorization', '')
        if auth_header.startswith('Bearer '):
            token = auth_header.replace('Bearer ', '')
    
    # For API endpoints, require authentication
    if request.path.startswith('/api/'):
        if not token:
            logger.debug("[AUTH] No token found - returning 401")
            return jsonify({
                'error': 'Authentication required',
                'message': 'Please provide a valid authentication token'
            }), 401
        
        # Extract and verify token
        payload, error_code = _verify_token_with_reason(token)

        # Check if token verification failed
        if not payload:
            logger.debug(f"[AUTH] Token verification failed: {error_code}")
            if error_code == 'TOKEN_EXPIRED':
                return jsonify({
                    'error': 'Token expired',
                    'code': 'TOKEN_EXPIRED',
                    'message': 'Access token has expired. Please refresh.'
                }), 401
            if error_code == 'TOKEN_REVOKED':
                return jsonify({
                    'error': 'Token revoked',
                    'code': 'TOKEN_REVOKED',
                    'message': 'This token has been revoked. Please log in again.'
                }), 401
            return jsonify({
                'error': 'Invalid token',
                'code': 'TOKEN_INVALID',
                'message': 'The provided token is not valid. Please log in again.'
            }), 401
        
        # Load user from token payload
        user_id = payload.get('user_id')
        
        if user_id:
            user = models.User.query.get(user_id)
            
            if user and user.active:
                g.current_user = user
                g.current_user_id = user.id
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
    elif token:
        payload = verify_token(token)
        if payload:
            user_id = payload.get('user_id')
            if user_id:
                user = models.User.query.get(user_id)
                if user and user.active:
                    g.current_user = user
                    g.current_user_id = user.id
