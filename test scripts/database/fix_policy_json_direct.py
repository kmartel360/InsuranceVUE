"""
Quick fix for invalid JSON in policy.events_json
"""
import sqlite3
import json

DB_PATH = 'instance/data.db'

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

print("=" * 60)
print("Fixing Invalid JSON in Policy.events_json")
print("=" * 60)

# Get all policies with events_json
cursor.execute("SELECT id, client_customer_code, policy_number, events_json FROM policy WHERE events_json IS NOT NULL")
policies = cursor.fetchall()

print(f"\nTotal policies with events_json: {len(policies)}")

invalid_count = 0
fixed_count = 0

for policy_id, customer_code, policy_number, events_json in policies:
    if events_json:
        try:
            # Try to parse JSON
            if isinstance(events_json, str):
                json.loads(events_json)
            elif isinstance(events_json, bytes):
                json.loads(events_json.decode('utf-8'))
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            invalid_count += 1
            print(f"\n✗ Policy {policy_id} (Customer: {customer_code}, Policy#: {policy_number})")
            print(f"  Invalid JSON: {str(events_json)[:100]}...")
            print(f"  Error: {e}")
            
            # Fix by setting to empty dict
            cursor.execute("UPDATE policy SET events_json = ? WHERE id = ?", ('{}', policy_id))
            fixed_count += 1
            print(f"  ✓ Fixed - set to empty dict")

if fixed_count > 0:
    conn.commit()
    print("\n" + "=" * 60)
    print(f"Fixed {fixed_count} policies with invalid JSON")
    print("=" * 60)
else:
    print("\n✓ No invalid JSON found")

conn.close()
