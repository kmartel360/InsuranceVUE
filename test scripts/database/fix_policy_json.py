"""
Find and fix invalid JSON in policy.events_json column
"""
from app import create_app
from app.extensions import db
from models import Policy
import json

app = create_app()

with app.app_context():
    print("=" * 60)
    print("Finding Invalid JSON in Policy.events_json")
    print("=" * 60)
    
    policies = Policy.query.all()
    print(f"\nTotal policies: {len(policies)}")
    
    invalid_count = 0
    fixed_count = 0
    
    for policy in policies:
        # Try to access events_json - SQLAlchemy will try to parse it
        try:
            # Access the raw column value
            result = db.session.execute(
                db.text("SELECT events_json FROM policy WHERE id = :id"),
                {"id": policy.id}
            ).fetchone()
            
            if result and result[0]:
                raw_json = result[0]
                
                # Try to parse it
                try:
                    if isinstance(raw_json, str):
                        json.loads(raw_json)
                except json.JSONDecodeError as e:
                    invalid_count += 1
                    print(f"\n✗ Policy {policy.id} (Customer: {policy.client_customer_code}, Policy#: {policy.policy_number})")
                    print(f"  Invalid JSON: {raw_json[:100]}...")
                    print(f"  Error: {e}")
                    
                    # Fix by setting to empty dict
                    db.session.execute(
                        db.text("UPDATE policy SET events_json = :json WHERE id = :id"),
                        {"json": json.dumps({}), "id": policy.id}
                    )
                    fixed_count += 1
                    print(f"  ✓ Fixed - set to empty dict")
                    
        except Exception as e:
            invalid_count += 1
            print(f"\n✗ Policy {policy.id} - Error accessing events_json: {e}")
            
            # Fix by setting to empty dict
            try:
                db.session.execute(
                    db.text("UPDATE policy SET events_json = :json WHERE id = :id"),
                    {"json": json.dumps({}), "id": policy.id}
                )
                fixed_count += 1
                print(f"  ✓ Fixed - set to empty dict")
            except Exception as fix_error:
                print(f"  ✗ Failed to fix: {fix_error}")
    
    if fixed_count > 0:
        db.session.commit()
        print("\n" + "=" * 60)
        print(f"Fixed {fixed_count} policies with invalid JSON")
        print("=" * 60)
    else:
        print("\n✓ No invalid JSON found")
