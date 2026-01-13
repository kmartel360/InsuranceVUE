"""
Test script to verify global authentication middleware
Tests both authenticated and unauthenticated API access
"""
import requests
import json
import sys

# Force UTF-8 encoding for console output
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

BASE_URL = "http://localhost:5000"

def test_public_endpoints():
    """Test that public endpoints work without auth"""
    print("=" * 80)
    print("TEST 1: Public Endpoints (Should work without auth)")
    print("=" * 80)
    
    # Test login endpoint
    response = requests.post(
        f"{BASE_URL}/auth/login",
        json={"email": "test@example.com", "password": "test"},
        headers={"Content-Type": "application/json"}
    )
    print(f"\n1. POST /auth/login")
    print(f"   Status: {response.status_code}")
    print(f"   Expected: 401 or 404 (user doesn't exist)")
    print(f"   [X] PASS" if response.status_code in [401, 404] else f"   [X] FAIL")
    
    # Test register endpoint
    response = requests.post(
        f"{BASE_URL}/auth/register",
        json={"email": "new@example.com", "password": "newpass"},
        headers={"Content-Type": "application/json"}
    )
    print(f"\n2. POST /auth/register")
    print(f"   Status: {response.status_code}")
    print(f"   Expected: 200 or 400 (user exists)")
    print(f"   [X] PASS" if response.status_code in [200, 400] else f"   [X] FAIL")


def test_protected_endpoints_without_auth():
    """Test that protected API endpoints require auth"""
    print("\n" + "=" * 80)
    print("TEST 2: Protected Endpoints WITHOUT Auth (Should return 401)")
    print("=" * 80)
    
    endpoints = [
        ("GET", "/api/clients"),
        ("GET", "/api/policies"),
        ("GET", "/api/dashboard/stats"),
        ("GET", "/api/analytics/book-of-business"),
        ("GET", "/api/budgets"),
        ("GET", "/api/insurance-companies"),
        ("GET", "/api/contacts"),
        ("GET", "/api/todos"),
        ("GET", "/api/users/me"),
    ]
    
    passed = 0
    failed = 0
    
    for method, endpoint in endpoints:
        response = requests.request(method, f"{BASE_URL}{endpoint}")
        status = response.status_code
        
        if status == 401:
            result = "[X] PASS"
            passed += 1
        else:
            result = "[X] FAIL"
            failed += 1
        
        print(f"\n{result} {method} {endpoint}")
        print(f"   Status: {status} (Expected: 401)")
        if status != 401:
            print(f"   Response: {response.text[:100]}")
    
    print(f"\n{'=' * 80}")
    print(f"Results: {passed} passed, {failed} failed out of {len(endpoints)} tests")
    print(f"{'=' * 80}")


def test_protected_endpoints_with_auth():
    """Test that protected API endpoints work with valid auth"""
    print("\n" + "=" * 80)
    print("TEST 3: Protected Endpoints WITH Auth (Should return 200 or data)")
    print("=" * 80)
    
    # First, login to get a token
    login_response = requests.post(
        f"{BASE_URL}/auth/login",
        json={"email": "admin@example.com", "password": "admin"},
        headers={"Content-Type": "application/json"}
    )
    
    if login_response.status_code != 200:
        print("\n[X] FAILED to login - cannot test authenticated endpoints")
        print(f"   Status: {login_response.status_code}")
        print(f"   Response: {login_response.text[:200]}")
        return
    
    token = login_response.json().get('access_token')
    if not token:
        print("\n[X] FAILED to get token from login response")
        return
    
    print(f"\n[X] Successfully logged in and obtained token")
    print(f"   Token: {token[:20]}...{token[-10:]}")
    
    # Test protected endpoints with auth
    headers = {"Authorization": f"Bearer {token}"}
    
    endpoints = [
        ("GET", "/api/clients"),
        ("GET", "/api/policies"),
        ("GET", "/api/dashboard/stats"),
        ("GET", "/api/budgets"),
        ("GET", "/api/insurance-companies"),
        ("GET", "/api/contacts"),
        ("GET", "/api/todos"),
        ("GET", "/api/users/me"),
    ]
    
    passed = 0
    failed = 0
    
    for method, endpoint in endpoints:
        response = requests.request(method, f"{BASE_URL}{endpoint}", headers=headers)
        status = response.status_code
        
        if status == 200:
            result = "[X] PASS"
            passed += 1
        else:
            result = "[X] FAIL"
            failed += 1
        
        print(f"\n{result} {method} {endpoint}")
        print(f"   Status: {status} (Expected: 200)")
        if status != 200:
            print(f"   Response: {response.text[:100]}")
    
    print(f"\n{'=' * 80}")
    print(f"Results: {passed} passed, {failed} failed out of {len(endpoints)} tests")
    print(f"{'=' * 80}")


def test_invalid_token():
    """Test that invalid tokens are rejected"""
    print("\n" + "=" * 80)
    print("TEST 4: Invalid Token (Should return 401)")
    print("=" * 80)
    
    headers = {"Authorization": "Bearer invalid_token_12345"}
    
    response = requests.get(f"{BASE_URL}/api/clients", headers=headers)
    
    print(f"\nGET /api/clients with invalid token")
    print(f"   Status: {response.status_code}")
    print(f"   Expected: 401")
    print(f"   [X] PASS" if response.status_code == 401 else f"   [X] FAIL")
    
    if response.status_code == 401:
        print(f"   Response: {response.json()}")


if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("GLOBAL AUTHENTICATION MIDDLEWARE TEST SUITE")
    print("=" * 80)
    print(f"Testing against: {BASE_URL}")
    print()
    
    try:
        # Test 1: Public endpoints should work without auth
        test_public_endpoints()
        
        # Test 2: Protected endpoints should require auth
        test_protected_endpoints_without_auth()
        
        # Test 3: Protected endpoints should work with valid auth
        test_protected_endpoints_with_auth()
        
        # Test 4: Invalid tokens should be rejected
        test_invalid_token()
        
        print("\n" + "=" * 80)
        print("ALL TESTS COMPLETE")
        print("=" * 80)
        
    except requests.exceptions.ConnectionError:
        print(f"\n[X] ERROR: Cannot connect to {BASE_URL}")
        print("   Make sure the backend server is running")
    except Exception as e:
        print(f"\n[X] ERROR: {e}")
        import traceback
        traceback.print_exc()
