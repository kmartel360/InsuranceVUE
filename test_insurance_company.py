"""Test insurance company endpoints"""
import requests
import json

BASE_URL = "http://localhost:5000"

print("Testing Insurance Company Endpoints")
print("=" * 60)

# Step 1: Login to get token
print("\n1. Logging in...")
r = requests.post(f"{BASE_URL}/auth/login",
                  json={"email": "test@test.com", "password": "testpass123"})
if r.status_code != 200:
    print(f"   FAIL - Cannot login: {r.status_code}")
    print(f"   Response: {r.text}")
    exit(1)

token = r.json().get('access_token')
print(f"   Logged in successfully")
headers = {"Authorization": f"Bearer {token}"}

# Step 2: Get all insurance companies
print("\n2. Getting all insurance companies...")
r = requests.get(f"{BASE_URL}/api/insurance-companies", headers=headers)
print(f"   Status: {r.status_code}")
if r.status_code == 200:
    companies = r.json()
    print(f"   Found {len(companies)} companies")
else:
    print(f"   FAIL - {r.text}")

# Step 3: Create a new insurance company
print("\n3. Creating new insurance company...")
new_company = {
    "name": "Test Insurance Co.",
    "address1": "123 Test St",
    "city": "Test City",
    "province": "ON",
    "postal_code": "A1B2C3",
    "phone": "555-1234",
    "emails": ["test@insurance.com"]
}

r = requests.post(f"{BASE_URL}/api/insurance-companies",
                  json=new_company,
                  headers=headers)
print(f"   Status: {r.status_code}")
if r.status_code == 201:
    created = r.json()
    company_id = created.get('id')
    print(f"   Created company ID: {company_id}")
    print(f"   Name: {created.get('name')}")
    
    # Step 4: Update the company
    print("\n4. Updating insurance company...")
    update_data = {
        "name": "Test Insurance Co. (Updated)",
        "city": "New Test City"
    }
    r = requests.put(f"{BASE_URL}/api/insurance-companies/{company_id}",
                     json=update_data,
                     headers=headers)
    print(f"   Status: {r.status_code}")
    if r.status_code == 200:
        updated = r.json()
        print(f"   Updated name: {updated.get('name')}")
        print(f"   Updated city: {updated.get('city')}")
    else:
        print(f"   FAIL - {r.text}")
    
    # Step 5: Delete the company
    print("\n5. Deleting insurance company...")
    r = requests.delete(f"{BASE_URL}/api/insurance-companies/{company_id}",
                       headers=headers)
    print(f"   Status: {r.status_code}")
    if r.status_code == 200:
        print(f"   Deleted successfully")
    else:
        print(f"   FAIL - {r.text}")
else:
    print(f"   FAIL - {r.text[:200]}")

# Step 6: Test without auth
print("\n6. Testing without auth (should fail)...")
r = requests.post(f"{BASE_URL}/api/insurance-companies",
                  json=new_company)
print(f"   Status: {r.status_code}")
if r.status_code == 401:
    print(f"   PASS - Auth required as expected")
else:
    print(f"   FAIL - Expected 401, got {r.status_code}")

print("\n" + "=" * 60)
print("Insurance company tests complete!")
