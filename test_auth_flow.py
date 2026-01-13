"""Create test user and verify auth works end-to-end"""
import requests

BASE_URL = "http://localhost:5000"

print("Creating test user and testing auth flow")
print("=" * 60)

# Step 1: Register a new user
print("\n1. Registering new user...")
r = requests.post(f"{BASE_URL}/auth/register",
                  json={"email": "test@test.com", "username": "testuser", "password": "testpass123"})
print(f"   Status: {r.status_code}")
if r.status_code == 200:
    print(f"   User created successfully")
    token = r.json().get('access_token')
    print(f"   Got token: {token[:30]}...")
elif r.status_code == 400:
    print(f"   User already exists - will try to login instead")
    # Try logging in
    r = requests.post(f"{BASE_URL}/auth/login",
                      json={"email": "test@test.com", "password": "testpass123"})
    if r.status_code == 200:
        token = r.json().get('access_token')
        print(f"   Logged in successfully")
        print(f"   Got token: {token[:30]}...")
    else:
        print(f"   FAIL - Cannot login: {r.text[:200]}")
        token = None
else:
    print(f"   FAIL - {r.text[:200]}")
    token = None

if token:
    # Step 2: Test protected endpoints WITH auth
    print("\n2. Testing protected endpoints WITH valid token...")
    
    endpoints = [
        "/api/clients",
        "/api/policies", 
        "/api/dashboard/stats",
        "/api/budgets",
        "/api/insurance-companies",
        "/api/contacts",
        "/api/todos"
    ]
    
    for endpoint in endpoints:
        r = requests.get(f"{BASE_URL}{endpoint}",
                        headers={"Authorization": f"Bearer {token}"})
        status = "PASS" if r.status_code == 200 else "FAIL"
        print(f"   {status} {endpoint} -> {r.status_code}")
    
    # Step 3: Test POST/PUT/DELETE with auth
    print("\n3. Testing write operations WITH auth...")
    
    # Try creating a contact
    r = requests.post(f"{BASE_URL}/api/contacts",
                     json={"name": "Test Contact", "city": "Test City"},
                     headers={"Authorization": f"Bearer {token}"})
    print(f"   POST /api/contacts -> {r.status_code} (Expected: 200 or 201)")
    
    print("\n4. Testing endpoints WITHOUT auth (should all fail)...")
    
    for endpoint in ["/api/clients", "/api/policies", "/api/contacts"]:
        r = requests.get(f"{BASE_URL}{endpoint}")
        status = "PASS" if r.status_code == 401 else f"FAIL ({r.status_code})"
        print(f"   {status} {endpoint} without token")

print("\n" + "=" * 60)
print("Auth flow test complete!")
