#!/usr/bin/env python
"""
Update user password in production database
"""
import os

# Set DATABASE_URL BEFORE importing app to ensure connection to production PostgreSQL
os.environ['DATABASE_URL'] = "postgresql://insurance_user:adminadmin@192.168.0.19:6332/insurance_db"

from app import create_app, db
import models

# User credentials
EMAIL = "kmartel@all-risks.com"
NEW_PASSWORD = "adminadmin"

def update_password():
    """Update user password"""
    print(f"🔐 Updating password for: {EMAIL}")
    print(f"   Database: {os.environ['DATABASE_URL']}")
    print()
    
    # Create Flask app context
    app = create_app()
    
    with app.app_context():
        # Find user
        user = models.User.query.filter_by(email=EMAIL).first()
        
        if not user:
            print(f"❌ User not found: {EMAIL}")
            return False
        
        print(f"✓ Found user: {user.username} (ID: {user.id})")
        print(f"  Current password hash: {user.password[:80]}...")
        print()
        
        # Update password using Argon2 via app.utils.password
        from app.utils.password import hash_password
        new_hash = hash_password(NEW_PASSWORD)
        user.password = new_hash
        
        print(f"🔑 New password hash: {new_hash[:80]}...")
        print()
        
        db.session.commit()
        
        print(f"✅ Password updated successfully in PostgreSQL!")
        print(f"   Email: {EMAIL}")
        print(f"   Password: {NEW_PASSWORD}")
        
        return True

if __name__ == '__main__':
    try:
        update_password()
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
