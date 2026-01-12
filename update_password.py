#!/usr/bin/env python
"""
Update user password in production database
"""
import os
from app import create_app, db
import models

# User credentials
EMAIL = "kmartel@all-risks.com"
NEW_PASSWORD = "adminadmin"

def update_password():
    """Update user password"""
    print(f"🔐 Updating password for: {EMAIL}")
    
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
        
        print(f"✓ Found user: {user.username} (ID: {user.id})")
        
        # Update password using Argon2 via app.utils.password
        from app.utils.password import hash_password
        user.password = hash_password(NEW_PASSWORD)
        
        db.session.commit()
        
        print(f"✅ Password updated successfully!")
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
