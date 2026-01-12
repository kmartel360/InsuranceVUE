"""
Test contact endpoints to identify errors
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

# Test POST /api/contacts
print("Testing POST /api/contacts...")
new_contact = {
    "name": "Test Contact",
    "address1": "123 Test St",
    "city": "Toronto",
    "province": "ON",
    "postal_code": "M1M 1M1"
}

print(f"Data: {json.dumps(new_contact, indent=2)}")
response = requests.post(f"{BASE_URL}/api/contacts", json=new_contact, headers=headers)
print(f"Status: {response.status_code}")
print(f"Response: {response.text}")
print()

# If created, try to GET it
if response.status_code == 201:
    contact_id = response.json().get('id')
    print(f"Testing GET /api/contacts/{contact_id}...")
    response = requests.get(f"{BASE_URL}/api/contacts/{contact_id}", headers=headers)
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text}")
    print()
    
    # Try to update it
    print(f"Testing PUT /api/contacts/{contact_id}...")
    update_data = {
        "name": "Updated Contact Name",
        "city": "Ottawa"
    }
    response = requests.put(f"{BASE_URL}/api/contacts/{contact_id}", json=update_data, headers=headers)
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text}")
    print()
    
    # Delete it
    print(f"Testing DELETE /api/contacts/{contact_id}...")
    response = requests.delete(f"{BASE_URL}/api/contacts/{contact_id}", headers=headers)
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text}")
