"""
Quick script to reset admin password
"""
from app import create_app, db
from app.utils.password import hash_password
from models import User

def reset_admin_password():
    app = create_app()
    
    with app.app_context():
        # Find the admin user
        admin = User.query.filter_by(email='kmartel@all-risks.com').first()
        
        if not admin:
            print("❌ Admin user not found with email: kmartel@all-risks.com")
            print("\nLooking for any users in the database...")
            users = User.query.all()
            if users:
                print(f"\nFound {len(users)} user(s):")
                for user in users:
                    print(f"  - {user.email} (ID: {user.id})")
            else:
                print("No users found in the database!")
            return
        
        # Update password to 'adminadmin'
        new_password = 'adminadmin'
        admin.password = hash_password(new_password)
        
        db.session.commit()
        
        print("✅ Password updated successfully!")
        print(f"\nUser: {admin.email}")
        print(f"New Password: {new_password}")
        print("\nYou can now log in with these credentials.")

if __name__ == '__main__':
    reset_admin_password()
