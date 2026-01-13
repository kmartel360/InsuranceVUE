"""Simple auth test without unicode"""
import requests

BASE_URL = "http://localhost:5000"

print("Testing Global Auth Middleware")
print("=" * 60)

# Test 1: Unprotected endpoint should return 401
print("\n1. Testing /api/clients WITHOUT auth...")
r = requests.get(f"{BASE_URL}/api/clients")
print(f"   Status: {r.status_code} (Expected: 401)")
print(f"   PASS" if r.status_code == 401 else f"   FAIL - Got: {r.text[:100]}")

# Test 2: Login should work
print("\n2. Testing /auth/login...")
r = requests.post(f"{BASE_URL}/auth/login", 
                  json={"email": "admin@example.com", "password": "admin"})
print(f"   Status: {r.status_code}")
if r.status_code == 200:
    token = r.json().get('access_token')
    print(f"   Got token: {token[:20]}...")
    
    # Test 3: Protected endpoint WITH auth should work
    print("\n3. Testing /api/clients WITH auth...")
    r2 = requests.get(f"{BASE_URL}/api/clients", 
                      headers={"Authorization": f"Bearer {token}"})
    print(f"   Status: {r2.status_code} (Expected: 200)")
    print(f"   PASS" if r2.status_code == 200 else f"   FAIL")
else:
    print(f"   FAIL - Cannot login: {r.text}")

# Test 4: Invalid token should return 401
print("\n4. Testing /api/clients with INVALID token...")
r = requests.get(f"{BASE_URL}/api/clients",
                 headers={"Authorization": "Bearer invalid_token"})
print(f"   Status: {r.status_code} (Expected: 401)")
print(f"   PASS" if r.status_code == 401 else f"   FAIL")

print("\n" + "=" * 60)
print("Tests complete")
