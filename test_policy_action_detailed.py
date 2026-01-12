"""
Test policy action with detailed error output
"""
import requests
import json

BASE_URL = "http://192.168.0.19:5000"
TEST_USER = {"email": "kmartel@all-risks.com", "password": "adminadmin"}

# Login
print("Logging in...")
login_response = requests.post(f"{BASE_URL}/auth/login", json=TEST_USER)
token = login_response.json().get('access_token')
print(f"✓ Token received\n")

headers = {
    "Authorization": f"Bearer {token}",
    "Content-Type": "application/json",
    "X-Operator": "test-user"
}

# Get a policy
print("Getting test policy...")
policies_response = requests.get(f"{BASE_URL}/api/policies?limit=1", headers=headers)
policies = policies_response.json().get('data', [])
policy = policies[0]
policy_id = policy['id']
print(f"✓ Policy ID: {policy_id}")
print(f"  Policy Number: {policy['policy_number']}")
print(f"  Client: {policy['client_customer_code']}")
print()

# Perform action
print("Performing policy change action...")
action_data = {
    "action": "policy_change",
    "statement_month": "2026-02",  # Different month to avoid duplicates
    "premium": 25.00,
    "commission_rate": 0.15
}

print(f"Action data: {json.dumps(action_data, indent=2)}")
print()

response = requests.post(
    f"{BASE_URL}/api/policies/{policy_id}/actions",
    json=action_data,
    headers=headers
)

print(f"Status: {response.status_code}")
print(f"Response:")
print(json.dumps(response.json(), indent=2))
