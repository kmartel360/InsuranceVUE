#!/usr/bin/env python
"""
Verify user password and test login
"""
import os
from app import create_app, db
import models
from app.utils.password import verify_password

EMAIL = "kmartel@all-risks.com"

def verify_user():
    """Verify user exists and check password"""
    print(f"🔍 Checking user: {EMAIL}")
    
    # Set DATABASE_URL for production
    os.environ['DATABASE_URL'] = "postgresql://insurance_user:adminadmin@192.168.0.19:6332/insurance_db"
    
    # Create Flask app context
    app = create_app()
    
    with app.app_context():
        # Find user
        user = models.User.query.filter_by(email=EMAIL).first()
        
        if not user:
            print(f"❌ User not found: {EMAIL}")
            return False
        
        print(f"\n✓ User found:")
        print(f"  ID: {user.id}")
        print(f"  Email: {user.email}")
        print(f"  Username: {user.username}")
        print(f"  Active: {user.active}")
        print(f"  Password hash (first 50 chars): {user.password[:50] if user.password else 'None'}...")
        
        # Test password verification
        print(f"\n🔐 Testing password verification:")
        test_password = "adminadmin"
        
        is_valid = verify_password(test_password, user.password)
        
        if is_valid:
            print(f"✅ Password '{test_password}' is VALID")
        else:
            print(f"❌ Password '{test_password}' is INVALID")
            print(f"\n⚠️  The password hash may be corrupted or in wrong format")
            print(f"   Try running update_password.py again")
        
        return is_valid

if __name__ == '__main__':
    try:
        verify_user()
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
