"""
Pre-deployment verification tests
Tests all critical endpoints locally before deploying to production
"""
import requests
import json
import sys

BASE_URL = "http://192.168.0.19:5000"
TEST_USER = {
    "email": "kmartel@all-risks.com",
    "password": "adminadmin"
}

def print_result(name, success, message=""):
    status = "✓" if success else "✗"
    color = "\033[92m" if success else "\033[91m"
    reset = "\033[0m"
    print(f"{color}{status}{reset} {name}")
    if message:
        print(f"  {message}")

def test_login():
    """Test authentication"""
    try:
        response = requests.post(
            f"{BASE_URL}/auth/login",
            json=TEST_USER,
            headers={"Content-Type": "application/json"}
        )
        if response.status_code == 200:
            data = response.json()
            token = data.get('access_token')
            if token:
                print_result("Login", True, f"Token: {token[:30]}...")
                return token
            else:
                print_result("Login", False, "No token in response")
                return None
        else:
            print_result("Login", False, f"Status {response.status_code}: {response.text[:100]}")
            return None
    except Exception as e:
        print_result("Login", False, str(e))
        return None

def test_dashboard_stats(token):
    """Test dashboard stats endpoint"""
    try:
        response = requests.get(
            f"{BASE_URL}/api/dashboard/stats?month=2026-01",
            headers={
                "Authorization": f"Bearer {token}",
                "X-Operator": "test-user"
            }
        )
        if response.status_code == 200:
            data = response.json()
            print_result("Dashboard Stats", True, f"Total Premium: ${data.get('totalpremium', 0):,.2f}")
            return True
        else:
            print_result("Dashboard Stats", False, f"Status {response.status_code}: {response.text[:200]}")
            return False
    except Exception as e:
        print_result("Dashboard Stats", False, str(e))
        return False

def test_budgets(token):
    """Test budgets endpoint"""
    try:
        response = requests.get(
            f"{BASE_URL}/api/budgets",
            headers={
                "Authorization": f"Bearer {token}",
                "X-Operator": "test-user"
            }
        )
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, list):
                print_result("Budgets", True, f"Found {len(data)} budget items")
                return True
            else:
                print_result("Budgets", False, f"Expected list, got {type(data)}")
                return False
        else:
            print_result("Budgets", False, f"Status {response.status_code}: {response.text[:200]}")
            return False
    except Exception as e:
        print_result("Budgets", False, str(e))
        return False

def test_clients(token):
    """Test clients endpoint"""
    try:
        response = requests.get(
            f"{BASE_URL}/api/clients?limit=10",
            headers={
                "Authorization": f"Bearer {token}",
                "X-Operator": "test-user"
            }
        )
        if response.status_code == 200:
            data = response.json()
            total = data.get('total', 0)
            print_result("Clients", True, f"Total clients: {total}")
            return True
        else:
            print_result("Clients", False, f"Status {response.status_code}: {response.text[:200]}")
            return False
    except Exception as e:
        print_result("Clients", False, str(e))
        return False

def test_analytics_book_of_business(token):
    """Test analytics book-of-business endpoint"""
    try:
        response = requests.get(
            f"{BASE_URL}/api/analytics/book-of-business?year=2026",
            headers={
                "Authorization": f"Bearer {token}",
                "X-Operator": "test-user"
            }
        )
        if response.status_code == 200:
            data = response.json()
            summary = data.get('summary', {})
            print_result("Analytics - Book of Business", True, 
                        f"Total Premium: ${summary.get('total_premium', 0):,.2f}")
            return True
        else:
            print_result("Analytics - Book of Business", False, 
                        f"Status {response.status_code}: {response.text[:200]}")
            return False
    except Exception as e:
        print_result("Analytics - Book of Business", False, str(e))
        return False

def test_cors_preflight():
    """Test CORS preflight request"""
    try:
        response = requests.options(
            f"{BASE_URL}/api/clients",
            headers={
                "Origin": "https://insurance.kmartel.com",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "Authorization,Content-Type,X-Operator"
            }
        )
        
        allow_origin = response.headers.get('Access-Control-Allow-Origin')
        allow_methods = response.headers.get('Access-Control-Allow-Methods')
        allow_headers = response.headers.get('Access-Control-Allow-Headers')
        
        if allow_origin and 'insurance.kmartel.com' in allow_origin:
            print_result("CORS Preflight", True, 
                        f"Origin: {allow_origin}, Methods: {allow_methods}")
            return True
        else:
            print_result("CORS Preflight", False, 
                        f"Missing CORS headers. Origin: {allow_origin}")
            return False
    except Exception as e:
        print_result("CORS Preflight", False, str(e))
        return False

def main():
    print("=" * 60)
    print("Pre-Deployment Verification Tests")
    print(f"Testing against: {BASE_URL}")
    print("=" * 60)
    print()
    
    results = []
    
    # Test authentication first
    token = test_login()
    results.append(token is not None)
    print()
    
    if not token:
        print("\n❌ Cannot proceed without authentication token")
        sys.exit(1)
    
    # Test all endpoints
    results.append(test_dashboard_stats(token))
    print()
    
    results.append(test_budgets(token))
    print()
    
    results.append(test_clients(token))
    print()
    
    results.append(test_analytics_book_of_business(token))
    print()
    
    results.append(test_cors_preflight())
    print()
    
    # Summary
    print("=" * 60)
    passed = sum(results)
    total = len(results)
    print(f"Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("✓ All tests passed! Ready for deployment")
        sys.exit(0)
    else:
        print("✗ Some tests failed. Fix issues before deploying.")
        sys.exit(1)

if __name__ == "__main__":
    main()
