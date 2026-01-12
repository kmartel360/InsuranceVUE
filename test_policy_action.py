"""
Test policy action with statement_month formatting
"""
import requests
import json

BASE_URL = "http://192.168.0.19:5000"
TEST_USER = {"email": "kmartel@all-risks.com", "password": "adminadmin"}

# Login
print("Logging in...")
login_response = requests.post(f"{BASE_URL}/auth/login", json=TEST_USER)
if login_response.status_code != 200:
    print(f"Login failed: {login_response.text}")
    exit(1)

token = login_response.json().get('access_token')
print(f"✓ Token received")

# Test policy action with statement_month
headers = {
    "Authorization": f"Bearer {token}",
    "Content-Type": "application/json",
    "X-Operator": "test-user"
}

# First, get a policy to test with
print("\nGetting a test policy...")
policies_response = requests.get(
    f"{BASE_URL}/api/policies?limit=1",
    headers=headers
)

if policies_response.status_code != 200:
    print(f"Failed to get policies: {policies_response.text}")
    exit(1)

policies = policies_response.json().get('data', [])
if not policies:
    print("No policies found")
    exit(1)

test_policy = policies[0]
policy_id = test_policy['id']
print(f"✓ Testing with policy ID: {policy_id}")

# Perform a policy change action
print(f"\nPerforming policy change action...")
action_data = {
    "action": "policy_change",
    "statement_month": "2026-01",  # Should be converted to YYYY-MM format
    "premium": 100.00,
    "commission_rate": 0.15
}

action_response = requests.post(
    f"{BASE_URL}/api/policies/{policy_id}/actions",
    json=action_data,
    headers=headers
)

print(f"Status: {action_response.status_code}")

if action_response.status_code == 200:
    print("✓ Policy action successful!")
    result = action_response.json()
    print(f"Response: {json.dumps(result, indent=2)}")
else:
    print(f"✗ Policy action failed:")
    print(action_response.text)
