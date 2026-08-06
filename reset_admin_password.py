"""
Quick script to reset admin password
"""
import getpass
import sys

from app import create_app, db
from app.utils.password import hash_password
from models import User

def reset_admin_password():
    app = create_app()

    email = sys.argv[1] if len(sys.argv) > 1 else input("Admin email: ").strip()
    new_password = getpass.getpass("New password: ")

    with app.app_context():
        admin = User.query.filter_by(email=email).first()

        if not admin:
            print(f"❌ User not found: {email}")
            users = User.query.all()
            if users:
                print(f"\nFound {len(users)} user(s):")
                for user in users:
                    print(f"  - {user.email} (ID: {user.id})")
            else:
                print("No users found in the database!")
            return

        admin.password = hash_password(new_password)
        db.session.commit()

        print(f"✅ Password updated for {admin.email}")

if __name__ == '__main__':
    reset_admin_password()
