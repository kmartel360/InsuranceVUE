"""
Script to mark expired policies as inactive.
Run this daily or on startup to keep policy statuses up to date.
"""
from datetime import date
from app import create_app
from app.extensions import db
import models

def update_expired_policies():
    """Mark all expired policies as inactive"""
    today = date.today()
    
    print(f"Checking for expired policies as of {today}...")
    
    # Find all active policies with expiry_date in the past
    expired_policies = models.Policy.query.filter(
        models.Policy.is_active == True,
        models.Policy.expiry_date < today
    ).all()
    
    if not expired_policies:
        print("No expired policies found.")
        return
    
    print(f"Found {len(expired_policies)} expired policies to mark as inactive:")
    
    for policy in expired_policies:
        print(f"  Policy {policy.policy_number} (Client {policy.client_customer_code}): "
              f"Expired on {policy.expiry_date}")
        policy.is_active = False
    
    try:
        db.session.commit()
        print(f"\n✓ Successfully marked {len(expired_policies)} policies as inactive.")
    except Exception as e:
        db.session.rollback()
        print(f"\n✗ Error updating policies: {e}")

if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        update_expired_policies()
