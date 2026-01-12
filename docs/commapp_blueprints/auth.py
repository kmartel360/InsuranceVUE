from flask import Blueprint, current_app, jsonify, make_response, request
from datetime import date
import hashlib
from .auth_helpers import create_tokens, decode_token
from flasgger import swag_from

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def register(app):
    app.register_blueprint(bp)


def _jwt_req():
    return getattr(current_app, "jwt_required", None)


@bp.route("/login", methods=["POST"])
@swag_from({
    'tags': ['Authentication'],
    'summary': 'User login',
    'description': 'Authenticate user with email and password. Returns JWT access and refresh tokens.',
    'parameters': [{
        'name': 'body',
        'in': 'body',
        'required': True,
        'schema': {
            'type': 'object',
            'required': ['email', 'password'],
            'properties': {
                'email': {'type': 'string', 'format': 'email', 'example': 'user@example.com'},
                'password': {'type': 'string', 'format': 'password', 'example': 'password123'}
            }
        }
    }],
    'responses': {
        200: {
            'description': 'Login successful',
            'schema': {
                'type': 'object',
                'properties': {
                    'access_token': {'type': 'string', 'description': 'JWT access token (15 min expiry)'},
                    'refresh_token': {'type': 'string', 'description': 'JWT refresh token (30 day expiry)'},
                    'expires_in': {'type': 'integer', 'description': 'Token expiration in seconds', 'example': 900}
                }
            }
        },
        400: {'description': 'Missing email or password'},
        401: {'description': 'Invalid credentials'},
        429: {'description': 'Rate limit exceeded (max 5 attempts per minute)'}
    }
})
def api_auth_login():
    # Apply rate limiting: 5 attempts per minute per IP
    limiter = getattr(current_app, 'limiter', None)
    if limiter:
        try:
            @limiter.limit("5 per minute")
            def check_limit():
                pass
            check_limit()
        except Exception as e:
            if "rate limit" in str(e).lower() or "too many" in str(e).lower():
                return jsonify({"message": "rate_limit_exceeded", "error": "Too many login attempts. Please try again later."}), 429
    
    try:
        body = request.get_json(force=True) or {}
        email = body.get("email") or body.get("username")  # Accept both for transition
        password = body.get("password")
        if not email or not password:
            return jsonify({"message": "email_password_required"}), 400
        from models import User
        from werkzeug.security import check_password_hash

        user = User.query.filter_by(email=email).first()
        if not user:
            return jsonify({"message": "invalid_credentials"}), 401
        try:
            if not check_password_hash(user.password_hash, password):
                return jsonify({"message": "invalid_credentials"}), 401
        except Exception:
            return jsonify({"message": "invalid_credentials"}), 401

        # Use centralized helper
        access_token, refresh_token, rt = create_tokens(user)
        resp_body = {"access_token": access_token, "expires_in": 15 * 60}
        resp_body["refresh_token"] = refresh_token
        response = make_response(jsonify(resp_body))
        # Dev-friendly cookie flags (non-secure for localhost)
        response.set_cookie(
            "refresh_token",
            refresh_token,
            httponly=True,
            secure=False,
            samesite="Lax",
            max_age=30 * 24 * 3600,
        )
        return response
    except Exception as e:
        return jsonify({"message": "login_error", "error": str(e)}), 500


@bp.route("/refresh", methods=["POST"])
@swag_from({
    'tags': ['Authentication'],
    'summary': 'Refresh access token',
    'description': 'Exchange refresh token for new access token. Refresh token can be sent via cookie or request body.',
    'parameters': [{
        'name': 'body',
        'in': 'body',
        'schema': {
            'type': 'object',
            'properties': {
                'refresh_token': {'type': 'string', 'description': 'Refresh token (optional if sent via cookie)'}
            }
        }
    }],
    'responses': {
        200: {
            'description': 'New access token generated',
            'schema': {
                'type': 'object',
                'properties': {
                    'access_token': {'type': 'string'},
                    'refresh_token': {'type': 'string'},
                    'expires_in': {'type': 'integer'}
                }
            }
        },
        400: {'description': 'Missing refresh token'},
        401: {'description': 'Invalid or expired refresh token'}
    }
})
def api_auth_refresh():
    try:
        refresh_token = request.cookies.get("refresh_token")
        if not refresh_token:
            body = request.get_json(silent=True) or {}
            refresh_token = body.get("refresh_token")
        if not refresh_token:
            return jsonify({"message": "refresh_token_required"}), 400
        data = decode_token(refresh_token)
        if isinstance(data, dict) and data.get("error"):
            return jsonify({"message": "invalid_refresh", "error": data.get("error")}), 401
        if data.get("type") != "refresh":
            return jsonify({"message": "invalid_token_type"}), 401
        from models import RefreshToken, User

        token_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
        old_rt = RefreshToken.query.filter_by(token_hash=token_hash).first()
        if not old_rt or old_rt.revoked:
            return jsonify({"message": "invalid_refresh_token"}), 401
        try:
            if old_rt.expires_at and old_rt.expires_at < date.today():
                return jsonify({"message": "refresh_token_expired"}), 401
        except Exception:
            pass
        user = User.query.get(old_rt.user_id)
        if not user:
            return jsonify({"message": "invalid_refresh_token"}), 401

        access_token, new_refresh, new_rt = create_tokens(user)
        try:
            old_rt.revoked = True
            if new_rt is not None:
                old_rt.replaced_by = new_rt.id
            from models import db

            db.session.add(old_rt)
            db.session.commit()
        except Exception:
            try:
                from models import db

                db.session.rollback()
            except Exception:
                pass

        resp_body = {"access_token": access_token, "expires_in": 15 * 60}
        resp_body["refresh_token"] = new_refresh
        response = make_response(jsonify(resp_body))
        response.set_cookie(
            "refresh_token",
            new_refresh,
            httponly=True,
            secure=False,
            samesite="Lax",
            max_age=30 * 24 * 3600,
        )
        return response
    except Exception as e:
        return jsonify({"message": "refresh_error", "error": str(e)}), 500


@bp.route("/logout", methods=["POST"])
@swag_from({
    'tags': ['Authentication'],
    'summary': 'User logout',
    'description': 'Revoke refresh token and end session. Clears authentication cookies.',
    'parameters': [{
        'name': 'body',
        'in': 'body',
        'schema': {
            'type': 'object',
            'properties': {
                'refresh_token': {'type': 'string', 'description': 'Refresh token (optional if sent via cookie)'}
            }
        }
    }],
    'responses': {
        200: {'description': 'Logout successful'},
        500: {'description': 'Server error'}
    }
})
def api_auth_logout():
    try:
        refresh_token = request.cookies.get("refresh_token")
        if not refresh_token:
            body = request.get_json(silent=True) or {}
            refresh_token = body.get("refresh_token")
        if not refresh_token:
            resp = make_response(jsonify({"status": "ok"}))
            resp.set_cookie("refresh_token", "", expires=0, httponly=True, secure=False, samesite="Lax", path="/")
            return resp
        token_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
        from models import RefreshToken, db

        rt = RefreshToken.query.filter_by(token_hash=token_hash).first()
        if rt:
            try:
                rt.revoked = True
                db.session.add(rt)
                db.session.commit()
            except Exception:
                try:
                    db.session.rollback()
                except Exception:
                    pass
        resp = make_response(jsonify({"status": "revoked"}))
        resp.set_cookie("refresh_token", "", expires=0, httponly=True, secure=False, samesite="Lax", path="/")
        return resp
    except Exception as e:
        return jsonify({"message": "logout_error", "error": str(e)}), 500


@bp.route("/register", methods=["POST"])
@swag_from({
    'tags': ['Authentication'],
    'summary': 'Register new user',
    'description': 'Create a new user account with profile details. Password must be at least 8 characters with at least one letter and one number.',
    'parameters': [{
        'name': 'body',
        'in': 'body',
        'required': True,
        'schema': {
            'type': 'object',
            'required': ['email', 'password', 'full_name', 'phone', 'address', 'city', 'province', 'postal_code'],
            'properties': {
                'email': {'type': 'string', 'format': 'email', 'example': 'john.doe@example.com'},
                'password': {'type': 'string', 'minLength': 8, 'example': 'SecurePass123'},
                'full_name': {'type': 'string', 'example': 'John Doe'},
                'phone': {'type': 'string', 'example': '416-555-0100'},
                'address': {'type': 'string', 'example': '123 Main St'},
                'city': {'type': 'string', 'example': 'Toronto'},
                'province': {'type': 'string', 'example': 'ON'},
                'postal_code': {'type': 'string', 'example': 'M5H 2N2'},
                'business_name': {'type': 'string', 'example': 'Doe Insurance'},
                'timezone': {'type': 'string', 'default': 'America/Toronto'},
                'sin': {'type': 'string', 'example': '123-456-789'},
                'business_number': {'type': 'string', 'example': '123456789RC0001'},
                'country': {'type': 'string', 'default': 'Canada'}
            }
        }
    }],
    'responses': {
        201: {
            'description': 'User registered successfully',
            'schema': {
                'type': 'object',
                'properties': {
                    'message': {'type': 'string'},
                    'user': {
                        'type': 'object',
                        'properties': {
                            'id': {'type': 'integer'},
                            'email': {'type': 'string'},
                            'full_name': {'type': 'string'},
                            'created_at': {'type': 'string', 'format': 'date-time'}
                        }
                    }
                }
            }
        },
        400: {'description': 'Invalid data - missing fields or invalid format'},
        409: {'description': 'User with this email already exists'}
    }
})
def api_auth_register():
    """
    Register a new user with full profile details.
    Required: email, password, full_name, phone, address, city, province, postal_code
    Optional: business_name, timezone, sin, business_number, country
    """
    try:
        data = request.get_json() or {}
        
        # Validate required fields
        email = data.get("email", "").strip()
        password = data.get("password", "").strip()
        full_name = data.get("full_name", "").strip()
        phone = data.get("phone", "").strip()
        address = data.get("address", "").strip()
        city = data.get("city", "").strip()
        province = data.get("province", "").strip()
        postal_code = data.get("postal_code", "").strip()
        
        if not all([email, password, full_name, phone, address, city, province, postal_code]):
            return jsonify({
                "error": "Missing required fields",
                "required": ["email", "password", "full_name", "phone", "address", "city", "province", "postal_code"]
            }), 400
        
        # Validate email format
        import re
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, email):
            return jsonify({"error": "Invalid email format"}), 400
        
        # Validate password strength (min 8 chars, at least 1 letter and 1 number)
        if len(password) < 8:
            return jsonify({"error": "Password must be at least 8 characters"}), 400
        if not re.search(r'[A-Za-z]', password) or not re.search(r'\d', password):
            return jsonify({"error": "Password must contain at least one letter and one number"}), 400
        
        from models import User, PersonalInfo, db
        from werkzeug.security import generate_password_hash
        
        # Check if user already exists
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            return jsonify({"error": "User with this email already exists"}), 409
        
        # Create new user
        new_user = User(
            email=email,
            password_hash=generate_password_hash(password),
            is_admin=False
        )
        db.session.add(new_user)
        db.session.flush()  # Get user ID before creating personal info
        
        # Create personal info with profile details
        personal_info = PersonalInfo(
            user_id=new_user.id,
            full_name=full_name,
            business_name=data.get("business_name", "").strip() or None,
            email=email,  # Use same email as login
            phone=phone,
            address=address,
            city=city,
            province=province,
            postal_code=postal_code,
            country=data.get("country", "Canada").strip(),
            timezone=data.get("timezone", "America/Toronto").strip(),
            sin=data.get("sin", "").strip() or None,
            business_number=data.get("business_number", "").strip() or None
        )
        db.session.add(personal_info)
        db.session.commit()
        
        # Return user data (excluding password hash)
        return jsonify({
            "message": "User registered successfully",
            "user": {
                "id": new_user.id,
                "email": new_user.email,
                "full_name": full_name,
                "created_at": new_user.created_at.isoformat() if new_user.created_at else None
            }
        }), 201
        
    except Exception as e:
        try:
            from models import db
            db.session.rollback()
        except Exception:
            pass
        return jsonify({"error": "Registration failed", "details": str(e)}), 500


@bp.route("/change-password", methods=["POST"])
@swag_from({
    'tags': ['Authentication'],
    'summary': 'Change password',
    'description': 'Update the password for the currently authenticated user',
    'security': [{'Bearer': []}],
    'parameters': [{
        'name': 'body',
        'in': 'body',
        'required': True,
        'schema': {
            'type': 'object',
            'required': ['old_password', 'new_password'],
            'properties': {
                'old_password': {'type': 'string', 'example': 'OldPass123'},
                'new_password': {'type': 'string', 'minLength': 8, 'example': 'NewSecurePass123'}
            }
        }
    }],
    'responses': {
        200: {
            'description': 'Password changed successfully',
            'schema': {
                'type': 'object',
                'properties': {
                    'status': {'type': 'string', 'example': 'password_changed'}
                }
            }
        },
        400: {'description': 'Missing old_password or new_password'},
        401: {'description': 'Invalid old password or not authenticated'},
        404: {'description': 'User not found'}
    }
})
def api_change_password():
    jwt_req = _jwt_req()
    if jwt_req:
        decorated = jwt_req(lambda: None)
    try:
        data = request.get_json() or {}
        old_password = data.get("old_password")
        new_password = data.get("new_password")
        if not old_password or not new_password:
            return jsonify({"error": "old_password and new_password required"}), 400
        # Ensure caller is authenticated
        if not getattr(current_app, "jwt_required", None):
            return jsonify({"error": "authentication_not_configured"}), 500
        # Extract user from g (before_request in app sets g.current_user)
        from flask import g

        user_identifier = getattr(g, "current_user", None)
        if not user_identifier:
            return jsonify({"error": "authentication_required"}), 401
        from models import User, db
        from werkzeug.security import check_password_hash, generate_password_hash

        # Try email first, fall back to username for backward compatibility
        user = User.query.filter_by(email=user_identifier).first()
        if not user:
            user = User.query.filter_by(username=user_identifier).first()
        if not user:
            return jsonify({"error": "user_not_found"}), 404
        try:
            if not check_password_hash(user.password_hash, old_password):
                return jsonify({"error": "invalid_old_password"}), 401
        except Exception:
            return jsonify({"error": "invalid_old_password"}), 401
        user.password_hash = generate_password_hash(new_password)
        db.session.add(user)
        db.session.commit()
        return jsonify({"status": "password_changed"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
