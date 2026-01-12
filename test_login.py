import os
import sys
from app import create_app, db
from models import User
from flask_security.utils import verify_password

# Set database URL
os.environ['DATABASE_URL'] = 'postgresql://insurance_user:insurance_pass@192.168.0.19:6332/insurance_db'

# Create Flask app
app = create_app()

with app.app_context():
    # Test credentials
    email = 'kmartel@all-risks.com'
    password = 'adminadmin'
    
    print(f"🔍 Testing login for: {email}")
    print(f"Password: {password}")
    print()
    
    # Find user by email
    user = User.query.filter_by(email=email).first()
    
    if not user:
        print("❌ User not found!")
        sys.exit(1)
    
    print(f"✓ User found:")
    print(f"  ID: {user.id}")
    print(f"  Email: {user.email}")
    print(f"  Username: {user.username}")
    print(f"  Active: {user.active}")
    print(f"  Password hash: {user.password[:80]}...")
    print()
    
    # Test password verification
    print("🔐 Testing password verification:")
    result = verify_password(password, user.password)
    print(f"verify_password('{password}', user.password) = {result}")
    print()
    
    if not result:
        print("❌ Password verification FAILED")
        print()
        print("🔍 Checking password field details:")
        print(f"  Type: {type(user.password)}")
        print(f"  Length: {len(user.password)}")
        print(f"  Starts with: {user.password[:20]}")
        sys.exit(1)
    
    if not user.active:
        print("❌ User is not active")
        sys.exit(1)
    
    print("✅ Login would succeed!")
    print()
    print("User data that would be returned:")
    print(f"  ID: {user.id}")
    print(f"  Email: {user.email}")
    print(f"  Username: {user.username}")
    print(f"  Active: {user.active}")
    print(f"  Is Admin: {user.is_admin}")
    print(f"  Roles: {[role.name for role in user.roles]}")
