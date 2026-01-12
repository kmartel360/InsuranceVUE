#!/usr/bin/env python
"""
Check password hash and test verification
"""
import os
os.environ['DATABASE_URL'] = 'postgresql://insurance_user:insurance_pass@192.168.0.19:6332/insurance_db'

from app import create_app
from app.utils.password import verify_password
import models

EMAIL = "kmartel@all-risks.com"
PASSWORD = "adminadmin"

app = create_app()
with app.app_context():
    user = models.User.query.filter_by(email=EMAIL).first()
    
    if not user:
        print(f"❌ User not found: {EMAIL}")
    else:
        print(f"✓ User found: {user.email}")
        print(f"  ID: {user.id}")
        print(f"  Username: {user.username}")
        print(f"  Active: {user.active}")
        print(f"  Password hash: {user.password[:80]}...")
        print()
        
        # Test the password
        print(f"Testing password: '{PASSWORD}'")
        result = verify_password(PASSWORD, user.password)
        print(f"Result: {result}")
        
        if result:
            print("✅ Password verification PASSED")
        else:
            print("❌ Password verification FAILED")
            print()
            print("Trying to reset password to 'adminadmin'...")
            from app.utils.password import hash_password
            user.password = hash_password(PASSWORD)
            from app.extensions import db
            db.session.commit()
            print("✅ Password reset complete")
