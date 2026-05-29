"""
Script to drop all data from client, policy, and policy_event tables.
WARNING: This will permanently delete all data from these tables!
"""
from app import create_app
from app.extensions import db
import models

def drop_all_data():
    """Drop all data from client, policy, and policy_event tables"""
    print("=" * 60)
    print("WARNING: This will delete ALL data from:")
    print("  - policy_event")
    print("  - policy")
    print("  - client")
    print("=" * 60)
    
    confirmation = input("\nType 'DELETE ALL' to confirm: ")
    
    if confirmation != "DELETE ALL":
        print("Operation cancelled.")
        return
    
    print("\nDeleting data...")
    
    try:
        # Delete in order to respect foreign key constraints
        # 1. Delete policy events first
        event_count = models.PolicyEvent.query.delete()
        print(f"  Deleted {event_count} policy events")
        
        # 2. Delete policies
        policy_count = models.Policy.query.delete()
        print(f"  Deleted {policy_count} policies")
        
        # 3. Delete clients
        client_count = models.Client.query.delete()
        print(f"  Deleted {client_count} clients")
        
        # Commit the changes
        db.session.commit()
        
        print("\n" + "=" * 60)
        print("Data deletion completed successfully!")
        print("=" * 60)
        
    except Exception as e:
        db.session.rollback()
        print(f"\nERROR: {e}")
        print("Data deletion failed. Database rolled back.")

if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        drop_all_data()
