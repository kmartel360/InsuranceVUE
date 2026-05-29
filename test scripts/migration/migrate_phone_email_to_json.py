"""
Phone and Email JSON Migration Script

Migrates legacy single phone/email fields to new JSON array format.
- Copies data from client.phone -> client.phones JSON
- Copies data from client.email -> client.emails JSON
- Preserves existing data
- Safe to run multiple times (idempotent)

Run this script BEFORE dropping the legacy columns.
"""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from app import create_app
from app.extensions import db
import models
from sqlalchemy import text


def migrate_phone_email_to_json():
    """Migrate legacy phone/email fields to JSON format"""
    app = create_app()
    
    with app.app_context():
        print("=" * 80)
        print("PHONE/EMAIL JSON MIGRATION")
        print("=" * 80)
        
        # Get all clients
        clients = models.Client.query.all()
        total = len(clients)
        migrated_phones = 0
        migrated_emails = 0
        skipped_phones = 0
        skipped_emails = 0
        
        print(f"\nProcessing {total} clients...")
        
        for i, client in enumerate(clients, 1):
            if i % 100 == 0:
                print(f"  Progress: {i}/{total} clients processed...")
            
            modified = False
            
            # Migrate phone if exists and phones JSON is empty/None
            if client.phone and client.phone.strip():
                # Initialize phones array if None
                if client.phones is None:
                    client.phones = []
                
                # Check if already migrated (avoid duplicates)
                phone_exists = any(
                    p.get('number') == client.phone.strip() 
                    for p in client.phones
                )
                
                if not phone_exists:
                    client.phones.append({
                        'type': 'primary',
                        'number': client.phone.strip()
                    })
                    migrated_phones += 1
                    modified = True
                else:
                    skipped_phones += 1
            
            # Migrate email if exists and emails JSON is empty/None
            if client.email and client.email.strip():
                # Initialize emails array if None
                if client.emails is None:
                    client.emails = []
                
                # Check if already migrated (avoid duplicates)
                email_exists = any(
                    e.get('email') == client.email.strip().lower()
                    for e in client.emails
                )
                
                if not email_exists:
                    client.emails.append({
                        'type': 'primary',
                        'email': client.email.strip().lower()
                    })
                    migrated_emails += 1
                    modified = True
                else:
                    skipped_emails += 1
            
            # Commit in batches of 100
            if modified and i % 100 == 0:
                try:
                    db.session.commit()
                except Exception as e:
                    db.session.rollback()
                    print(f"\n  Error committing batch at client {i}: {e}")
                    return False
        
        # Final commit for remaining clients
        try:
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            print(f"\n  Error in final commit: {e}")
            return False
        
        print("\n" + "=" * 80)
        print("MIGRATION COMPLETE")
        print("=" * 80)
        print(f"\nTotal Clients: {total}")
        print(f"Phones Migrated: {migrated_phones}")
        print(f"Phones Skipped (already migrated): {skipped_phones}")
        print(f"Emails Migrated: {migrated_emails}")
        print(f"Emails Skipped (already migrated): {skipped_emails}")
        print("\n✓ Data migration successful!")
        print("\nNext Steps:")
        print("1. Update backend APIs to use phones/emails JSON fields")
        print("2. Update frontend components to use JSON fields")
        print("3. Create Alembic migration to drop legacy phone/email columns")
        print("4. Test thoroughly before deploying")
        
        return True


if __name__ == '__main__':
    success = migrate_phone_email_to_json()
    sys.exit(0 if success else 1)
