from flask import Blueprint, request, jsonify, g
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from datetime import datetime, timedelta
from app.extensions import db
import models
import jwt
import os

# Initialize Argon2 password hasher
ph = PasswordHasher()

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')

# JWT Configuration
JWT_SECRET = os.getenv('SECRET_KEY', 'change-me')
JWT_ALGORITHM = 'HS256'
JWT_EXPIRATION_HOURS = 24  # Token expires after 24 hours


def generate_token(user):
    """Generate JWT token for a user"""
    payload = {
        'user_id': user.id,
        'email': user.email,
        'username': user.username,
        'exp': datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS),
        'iat': datetime.utcnow()
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return token


def verify_token(token):
    """Verify JWT token and return user data"""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


@auth_bp.route('/register', methods=['POST'])
def register():
    """Register a new user"""
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    email = data.get('email', '').strip()
    username = data.get('username', '').strip()
    password = data.get('password', '')
    
    # Validation
    if not email or not password:
        return jsonify({'error': 'Email and password are required'}), 400
    
    if not username:
        username = email.split('@')[0]  # Use email prefix as default username
    
    # Check if user already exists
    existing_user = models.User.query.filter(
        (models.User.email == email) | (models.User.username == username)
    ).first()
    
    if existing_user:
        if existing_user.email == email:
            return jsonify({'error': 'Email already registered'}), 400
        else:
            return jsonify({'error': 'Username already taken'}), 400
    
    try:
        # Create new user
        hashed_password = ph.hash(password)
        new_user = models.User(
            email=email,
            username=username,
            password=hashed_password,
            active=True,
            confirmed_at=datetime.utcnow(),
            fs_uniquifier=f"{email}_{datetime.utcnow().timestamp()}"
        )
        
        db.session.add(new_user)
        db.session.commit()
        
        # Generate token
        token = generate_token(new_user)
        
        # Return user data
        user_data = {
            'id': new_user.id,
            'email': new_user.email,
            'username': new_user.username,
            'active': new_user.active,
            'is_admin': new_user.is_admin,
            'roles': [{'id': role.id, 'name': role.name} for role in new_user.roles]
        }
        
        return jsonify({
            'access_token': token,
            'user': user_data,
            'message': 'Registration successful'
        }), 201
        
    except Exception as e:
        db.session.rollback()
        print(f"Registration error: {e}")
        return jsonify({'error': 'Registration failed. Please try again.'}), 500


@auth_bp.route('/login', methods=['POST'])
def login():
    """Login user and return JWT token"""
    print("=" * 80)
    print("🔵 LOGIN FUNCTION CALLED!")
    print(f"Request path: {request.path}")
    print(f"Request method: {request.method}")
    print("=" * 80)
    
    data = request.get_json()
    
    if not data:
        print("❌ No data provided")
        return jsonify({'error': 'No data provided'}), 400
    
    email = data.get('email', '').strip()
    password = data.get('password', '')
    
    print(f"🔍 Login attempt - Email: {email}, Password length: {len(password)}")
    
    if not email or not password:
        print("❌ Email or password missing")
        return jsonify({'error': 'Email and password are required'}), 400
    
    # Find user by email
    user = models.User.query.filter_by(email=email).first()
    
    if not user:
        print(f"❌ User not found: {email}")
        return jsonify({'error': 'Invalid email or password'}), 401
    
    print(f"✓ User found: {user.email}, Active: {user.active}")
    
    # Verify password
    try:
        ph.verify(user.password, password)
        password_valid = True
    except (VerifyMismatchError, Exception) as e:
        password_valid = False
        print(f"🔐 Password verification exception: {e}")
    
    print(f"🔐 Password verification: {password_valid}")
    
    if not password_valid:
        print(f"❌ Password verification failed for {email}")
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
        'roles': [{'id': role.id, 'name': role.name} for role in user.roles]
    }
    
    return jsonify({
        'access_token': token,
        'user': user_data,
        'message': 'Login successful'
    }), 200


@auth_bp.route('/logout', methods=['POST'])
def logout():
    """Logout user (client-side token removal)"""
    # With JWT, logout is primarily handled client-side by removing the token
    # This endpoint exists for consistency and can be used for cleanup if needed
    return jsonify({'message': 'Logout successful'}), 200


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


# Load user from JWT token for each request - will be registered with app.before_request
def load_user_from_token():
    """Load user from JWT token for each request"""
    auth_header = request.headers.get('Authorization', '')
    if auth_header:
        print(f"[AUTH] Authorization header found: {auth_header[:30]}...")
    user = get_current_user()
    if user:
        g.current_user = user
        g.current_user_id = user.id
        print(f"[AUTH] User loaded: {user.id} - {user.email}")
    else:
        print(f"[AUTH] No user found in token")
