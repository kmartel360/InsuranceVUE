#!/usr/bin/env python
"""
Reset password directly in production PostgreSQL database
"""
import os
os.environ['DATABASE_URL'] = 'postgresql://insurance_user:insurance_pass@192.168.0.19:6332/insurance_db'

from app import create_app
from app.utils.password import hash_password
from app.extensions import db
import models

EMAIL = "kmartel@all-risks.com"
NEW_PASSWORD = "adminadmin"

print(f"🔐 Resetting password for: {EMAIL}")
print(f"   Database: {os.environ['DATABASE_URL']}")
print()

app = create_app()

with app.app_context():
    try:
        # Find user
        user = models.User.query.filter_by(email=EMAIL).first()
        
        if not user:
            print(f"❌ User not found: {EMAIL}")
            exit(1)
        
        print(f"✓ Found user:")
        print(f"  ID: {user.id}")
        print(f"  Email: {user.email}")
        print(f"  Username: {user.username}")
        print(f"  Current password hash: {user.password[:80]}...")
        print()
        
        # Hash new password
        new_hash = hash_password(NEW_PASSWORD)
        print(f"🔑 New password hash: {new_hash[:80]}...")
        print()
        
        # Update password
        user.password = new_hash
        db.session.commit()
        
        print(f"✅ Password updated successfully in PostgreSQL!")
        print(f"   You can now login with:")
        print(f"   Email: {EMAIL}")
        print(f"   Password: {NEW_PASSWORD}")
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Error updating password: {e}")
        exit(1)
