"""
Comprehensive API Test Suite
Tests all endpoints with proper authentication and data validation
"""
import requests
import json
import sys
from datetime import datetime
from decimal import Decimal

BASE_URL = "http://192.168.0.19:5000"
TEST_USER = {"email": "kmartel@all-risks.com", "password": "adminadmin"}

class Colors:
    GREEN = "\033[92m"
    RED = "\033[91m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    RESET = "\033[0m"

class APITester:
    def __init__(self):
        self.token = None
        self.headers = {}
        self.results = []
        self.test_data = {}
        
    def print_result(self, endpoint, method, success, status_code=None, message=""):
        """Print test result"""
        status = f"{Colors.GREEN}✓{Colors.RESET}" if success else f"{Colors.RED}✗{Colors.RESET}"
        status_str = f"[{status_code}]" if status_code else ""
        print(f"{status} {method:6} {endpoint:50} {status_str} {message}")
        self.results.append(success)
        
    def print_section(self, title):
        """Print section header"""
        print(f"\n{Colors.BLUE}{'=' * 80}{Colors.RESET}")
        print(f"{Colors.BLUE}{title}{Colors.RESET}")
        print(f"{Colors.BLUE}{'=' * 80}{Colors.RESET}")
        
    def login(self):
        """Authenticate and get token"""
        self.print_section("Authentication")
        try:
            response = requests.post(
                f"{BASE_URL}/auth/login",
                json=TEST_USER,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 200:
                data = response.json()
                self.token = data.get('access_token')
                self.headers = {
                    "Authorization": f"Bearer {self.token}",
                    "Content-Type": "application/json",
                    "X-Operator": "api-test-suite"
                }
                self.print_result("/auth/login", "POST", True, 200, f"Token: {self.token[:30]}...")
                return True
            else:
                self.print_result("/auth/login", "POST", False, response.status_code, response.text[:100])
                return False
        except Exception as e:
            self.print_result("/auth/login", "POST", False, message=str(e))
            return False
    
    def test_dashboard_endpoints(self):
        """Test dashboard endpoints"""
        self.print_section("Dashboard Endpoints")
        
        # Dashboard stats
        try:
            response = requests.get(
                f"{BASE_URL}/api/dashboard/stats?month=2026-01",
                headers=self.headers
            )
            success = response.status_code == 200
            msg = f"Premium: ${response.json().get('totalpremium', 0):,.2f}" if success else response.text[:100]
            self.print_result("/api/dashboard/stats", "GET", success, response.status_code, msg)
        except Exception as e:
            self.print_result("/api/dashboard/stats", "GET", False, message=str(e))
    
    def test_client_endpoints(self):
        """Test client endpoints"""
        self.print_section("Client Endpoints")
        
        # List clients
        try:
            response = requests.get(
                f"{BASE_URL}/api/clients?limit=10",
                headers=self.headers
            )
            success = response.status_code == 200
            if success:
                data = response.json()
                total = data.get('total', 0)
                self.test_data['clients'] = data.get('data', [])
                msg = f"Total: {total}"
            else:
                msg = response.text[:100]
            self.print_result("/api/clients", "GET", success, response.status_code, msg)
        except Exception as e:
            self.print_result("/api/clients", "GET", False, message=str(e))
        
        # Get single client (if we have one)
        if self.test_data.get('clients'):
            client = self.test_data['clients'][0]
            customer_code = client.get('customer_code')
            try:
                response = requests.get(
                    f"{BASE_URL}/api/clients/{customer_code}",
                    headers=self.headers
                )
                success = response.status_code == 200
                msg = f"Code: {customer_code}" if success else response.text[:100]
                self.print_result(f"/api/clients/{customer_code}", "GET", success, response.status_code, msg)
                
                if success:
                    self.test_data['test_client'] = response.json()
            except Exception as e:
                self.print_result(f"/api/clients/{customer_code}", "GET", False, message=str(e))
        
        # Create client (test validation)
        try:
            new_client = {
                "customer_code": "TEST01",
                "first_name": "Test",
                "last_name": "Client",
                "email": "test@example.com"
            }
            response = requests.post(
                f"{BASE_URL}/api/clients",
                json=new_client,
                headers=self.headers
            )
            # Expect either 201 (created) or 400 (already exists)
            success = response.status_code in [201, 400, 409]
            msg = "Created" if response.status_code == 201 else response.json().get('error', '')[:50]
            self.print_result("/api/clients", "POST", success, response.status_code, msg)
            
            if response.status_code == 201:
                self.test_data['created_client'] = response.json()
        except Exception as e:
            self.print_result("/api/clients", "POST", False, message=str(e))
    
    def test_policy_endpoints(self):
        """Test policy endpoints"""
        self.print_section("Policy Endpoints")
        
        # List policies
        try:
            response = requests.get(
                f"{BASE_URL}/api/policies?limit=10",
                headers=self.headers
            )
            success = response.status_code == 200
            if success:
                data = response.json()
                total = data.get('total', 0)
                self.test_data['policies'] = data.get('data', [])
                msg = f"Total: {total}"
            else:
                msg = response.text[:100]
            self.print_result("/api/policies", "GET", success, response.status_code, msg)
        except Exception as e:
            self.print_result("/api/policies", "GET", False, message=str(e))
        
        # Get single policy
        if self.test_data.get('policies'):
            policy = self.test_data['policies'][0]
            policy_id = policy.get('id')
            try:
                response = requests.get(
                    f"{BASE_URL}/api/policies/{policy_id}",
                    headers=self.headers
                )
                success = response.status_code == 200
                msg = f"ID: {policy_id}" if success else response.text[:100]
                self.print_result(f"/api/policies/{policy_id}", "GET", success, response.status_code, msg)
                
                if success:
                    self.test_data['test_policy'] = response.json()
            except Exception as e:
                self.print_result(f"/api/policies/{policy_id}", "GET", False, message=str(e))
        
        # Test policy action (if we have a policy)
        if self.test_data.get('test_policy'):
            policy_id = self.test_data['test_policy']['id']
            try:
                action_data = {
                    "action": "policy_change",
                    "statement_month": "2026-01",
                    "premium": 50.00,
                    "commission_rate": 0.15
                }
                response = requests.post(
                    f"{BASE_URL}/api/policies/{policy_id}/actions",
                    json=action_data,
                    headers=self.headers
                )
                success = response.status_code == 200
                msg = "Action applied" if success else response.text[:100]
                self.print_result(f"/api/policies/{policy_id}/actions", "POST", success, response.status_code, msg)
            except Exception as e:
                self.print_result(f"/api/policies/{policy_id}/actions", "POST", False, message=str(e))
    
    def test_insurance_company_endpoints(self):
        """Test insurance company endpoints"""
        self.print_section("Insurance Company Endpoints")
        
        # List companies
        try:
            response = requests.get(
                f"{BASE_URL}/api/insurance-companies",
                headers=self.headers
            )
            success = response.status_code == 200
            if success:
                data = response.json()
                self.test_data['companies'] = data if isinstance(data, list) else []
                msg = f"Count: {len(self.test_data['companies'])}"
            else:
                msg = response.text[:100]
            self.print_result("/api/insurance-companies", "GET", success, response.status_code, msg)
        except Exception as e:
            self.print_result("/api/insurance-companies", "GET", False, message=str(e))
        
        # Create company (test validation)
        try:
            new_company = {
                "name": "Test Insurance Co",
                "code": "TEST"
            }
            response = requests.post(
                f"{BASE_URL}/api/insurance-companies",
                json=new_company,
                headers=self.headers
            )
            # Expect 201 (created) or 400 (validation error) or 409 (already exists)
            success = response.status_code in [201, 400, 409]
            if response.status_code == 201:
                msg = "Created"
                self.test_data['created_company'] = response.json()
            else:
                try:
                    error_data = response.json()
                    msg = error_data.get('error', error_data.get('message', str(error_data)))[:50]
                except:
                    msg = response.text[:100]
            self.print_result("/api/insurance-companies", "POST", success, response.status_code, msg)
        except Exception as e:
            self.print_result("/api/insurance-companies", "POST", False, message=str(e))
    
    def test_budget_endpoints(self):
        """Test budget endpoints"""
        self.print_section("Budget Endpoints")
        
        # List budgets
        try:
            response = requests.get(
                f"{BASE_URL}/api/budgets",
                headers=self.headers
            )
            success = response.status_code == 200
            if success:
                data = response.json()
                self.test_data['budgets'] = data if isinstance(data, list) else []
                msg = f"Count: {len(self.test_data['budgets'])}"
            else:
                msg = response.text[:100]
            self.print_result("/api/budgets", "GET", success, response.status_code, msg)
        except Exception as e:
            self.print_result("/api/budgets", "GET", False, message=str(e))
        
        # Create budget
        try:
            new_budget = {
                "category": "Test Category",
                "description": "API Test",
                "year": 2026,
                "initial_amount": 1000.00,
                "is_deductible": True
            }
            response = requests.post(
                f"{BASE_URL}/api/budgets",
                json=new_budget,
                headers=self.headers
            )
            success = response.status_code in [201, 400]
            msg = "Created" if response.status_code == 201 else response.json().get('error', '')[:50]
            self.print_result("/api/budgets", "POST", success, response.status_code, msg)
            
            if response.status_code == 201:
                self.test_data['created_budget'] = response.json()
        except Exception as e:
            self.print_result("/api/budgets", "POST", False, message=str(e))
    
    def test_analytics_endpoints(self):
        """Test analytics endpoints"""
        self.print_section("Analytics Endpoints")
        
        # Book of business
        try:
            response = requests.get(
                f"{BASE_URL}/api/analytics/book-of-business?year=2026",
                headers=self.headers
            )
            success = response.status_code == 200
            if success:
                data = response.json()
                summary = data.get('summary', {})
                msg = f"Premium: ${summary.get('total_premium', 0):,.2f}"
            else:
                msg = response.text[:100]
            self.print_result("/api/analytics/book-of-business", "GET", success, response.status_code, msg)
        except Exception as e:
            self.print_result("/api/analytics/book-of-business", "GET", False, message=str(e))
        
        # Earnings
        try:
            response = requests.get(
                f"{BASE_URL}/api/analytics/earnings?fiscal_year=2026",
                headers=self.headers
            )
            success = response.status_code == 200
            msg = "Data received" if success else response.text[:100]
            self.print_result("/api/analytics/earnings", "GET", success, response.status_code, msg)
        except Exception as e:
            self.print_result("/api/analytics/earnings", "GET", False, message=str(e))
    
    def test_contact_endpoints(self):
        """Test contact endpoints"""
        self.print_section("Contact Endpoints")
        
        # List contacts
        try:
            response = requests.get(
                f"{BASE_URL}/api/contacts?limit=10",
                headers=self.headers
            )
            success = response.status_code == 200
            if success:
                data = response.json()
                total = data.get('total', 0)
                msg = f"Total: {total}"
            else:
                msg = response.text[:100]
            self.print_result("/api/contacts", "GET", success, response.status_code, msg)
        except Exception as e:
            self.print_result("/api/contacts", "GET", False, message=str(e))
    
    def test_todo_endpoints(self):
        """Test todo endpoints"""
        self.print_section("Todo Endpoints")
        
        # List todos
        try:
            response = requests.get(
                f"{BASE_URL}/api/todos?limit=10",
                headers=self.headers
            )
            success = response.status_code == 200
            if success:
                data = response.json()
                total = data.get('total', 0)
                msg = f"Total: {total}"
            else:
                msg = response.text[:100]
            self.print_result("/api/todos", "GET", success, response.status_code, msg)
        except Exception as e:
            self.print_result("/api/todos", "GET", False, message=str(e))
    
    def test_policy_type_endpoints(self):
        """Test policy type endpoints"""
        self.print_section("Policy Type Endpoints")
        
        # List policy types
        try:
            response = requests.get(
                f"{BASE_URL}/api/policy-types",
                headers=self.headers
            )
            success = response.status_code == 200
            if success:
                data = response.json()
                count = len(data) if isinstance(data, list) else 0
                msg = f"Count: {count}"
            else:
                msg = response.text[:100]
            self.print_result("/api/policy-types", "GET", success, response.status_code, msg)
        except Exception as e:
            self.print_result("/api/policy-types", "GET", False, message=str(e))
    
    def test_user_endpoints(self):
        """Test user endpoints"""
        self.print_section("User Endpoints")
        
        # Get current user
        try:
            response = requests.get(
                f"{BASE_URL}/api/users/me",
                headers=self.headers
            )
            success = response.status_code == 200
            if success:
                data = response.json()
                msg = f"User: {data.get('email', 'unknown')}"
            else:
                msg = response.text[:100]
            self.print_result("/api/users/me", "GET", success, response.status_code, msg)
        except Exception as e:
            self.print_result("/api/users/me", "GET", False, message=str(e))
    
    def cleanup(self):
        """Clean up test data"""
        self.print_section("Cleanup")
        
        # Delete created budget
        if self.test_data.get('created_budget'):
            budget_id = self.test_data['created_budget'].get('id')
            try:
                response = requests.delete(
                    f"{BASE_URL}/api/budgets/{budget_id}",
                    headers=self.headers
                )
                success = response.status_code in [200, 204, 404]
                msg = "Deleted" if success else response.text[:50]
                self.print_result(f"/api/budgets/{budget_id}", "DELETE", success, response.status_code, msg)
            except Exception as e:
                self.print_result(f"/api/budgets/{budget_id}", "DELETE", False, message=str(e))
        
        # Delete created company
        if self.test_data.get('created_company'):
            company_id = self.test_data['created_company'].get('id')
            try:
                response = requests.delete(
                    f"{BASE_URL}/api/insurance-companies/{company_id}",
                    headers=self.headers
                )
                success = response.status_code in [200, 204, 404]
                msg = "Deleted" if success else response.text[:50]
                self.print_result(f"/api/insurance-companies/{company_id}", "DELETE", success, response.status_code, msg)
            except Exception as e:
                self.print_result(f"/api/insurance-companies/{company_id}", "DELETE", False, message=str(e))
        
        # Delete created client
        if self.test_data.get('created_client'):
            customer_code = self.test_data['created_client'].get('customer_code')
            try:
                response = requests.delete(
                    f"{BASE_URL}/api/clients/{customer_code}",
                    headers=self.headers
                )
                success = response.status_code in [200, 204, 404]
                msg = "Deleted" if success else response.text[:50]
                self.print_result(f"/api/clients/{customer_code}", "DELETE", success, response.status_code, msg)
            except Exception as e:
                self.print_result(f"/api/clients/{customer_code}", "DELETE", False, message=str(e))
    
    def print_summary(self):
        """Print test summary"""
        self.print_section("Test Summary")
        passed = sum(self.results)
        total = len(self.results)
        percentage = (passed / total * 100) if total > 0 else 0
        
        color = Colors.GREEN if percentage == 100 else Colors.YELLOW if percentage >= 80 else Colors.RED
        print(f"\n{color}Results: {passed}/{total} tests passed ({percentage:.1f}%){Colors.RESET}\n")
        
        return percentage == 100
    
    def run_all_tests(self):
        """Run all tests"""
        print(f"{Colors.BLUE}{'=' * 80}{Colors.RESET}")
        print(f"{Colors.BLUE}Comprehensive API Test Suite{Colors.RESET}")
        print(f"{Colors.BLUE}Testing against: {BASE_URL}{Colors.RESET}")
        print(f"{Colors.BLUE}{'=' * 80}{Colors.RESET}")
        
        # Authenticate
        if not self.login():
            print(f"\n{Colors.RED}❌ Authentication failed. Cannot proceed.{Colors.RESET}")
            return False
        
        # Run all test groups
        self.test_dashboard_endpoints()
        self.test_client_endpoints()
        self.test_policy_endpoints()
        self.test_insurance_company_endpoints()
        self.test_budget_endpoints()
        self.test_analytics_endpoints()
        self.test_contact_endpoints()
        self.test_todo_endpoints()
        self.test_policy_type_endpoints()
        self.test_user_endpoints()
        
        # Cleanup
        self.cleanup()
        
        # Summary
        return self.print_summary()

def main():
    tester = APITester()
    success = tester.run_all_tests()
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
