"""
Automated Backend Authentication Audit
Scans all API endpoints and checks authentication implementation
"""
import os
import re
from pathlib import Path

class AuthAuditor:
    def __init__(self, api_dir="app/api"):
        self.api_dir = Path(api_dir)
        self.endpoints = []
        self.issues = []
        
    def scan_file(self, filepath):
        """Scan a Python file for route definitions and auth checks"""
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
            lines = content.split('\n')
        
        current_route = None
        has_auth_decorator = False
        has_require_auth = False
        
        for i, line in enumerate(lines, 1):
            # Check for route definition
            route_match = re.search(r"@api_bp\.route\(['\"]([^'\"]+)['\"].*methods=\[([^\]]+)\]", line)
            if route_match:
                if current_route:
                    # Save previous route
                    self.endpoints.append({
                        'file': filepath.name,
                        'route': current_route['path'],
                        'methods': current_route['methods'],
                        'line': current_route['line'],
                        'has_auth_decorator': has_auth_decorator,
                        'has_require_auth': has_require_auth
                    })
                
                current_route = {
                    'path': route_match.group(1),
                    'methods': route_match.group(2),
                    'line': i
                }
                has_auth_decorator = False
                has_require_auth = False
            
            # Check for auth decorator
            if '@authenticate' in line or '@auth' in line:
                has_auth_decorator = True
            
            # Check for require_auth() call within the next 15 lines after route decorator
            if current_route and i - current_route['line'] < 15:
                if 'require_auth()' in line or 'auth_error = require_auth()' in line:
                    has_require_auth = True
            
            # Check if we hit a new function definition (but not the one right after route)
            if line.startswith('def ') and current_route and i > current_route['line'] + 1:
                # Save the route we were tracking
                self.endpoints.append({
                    'file': filepath.name,
                    'route': current_route['path'],
                    'methods': current_route['methods'],
                    'line': current_route['line'],
                    'has_auth_decorator': has_auth_decorator,
                    'has_require_auth': has_require_auth
                })
                current_route = None
        
        # Save last route if exists
        if current_route:
            self.endpoints.append({
                'file': filepath.name,
                'route': current_route['path'],
                'methods': current_route['methods'],
                'line': current_route['line'],
                'has_auth_decorator': has_auth_decorator,
                'has_require_auth': has_require_auth
            })
    
    def scan_all_files(self):
        """Scan all API files"""
        for file in self.api_dir.glob('*.py'):
            if file.name != '__init__.py' and file.name != 'schemas.py':
                self.scan_file(file)
    
    def analyze_endpoints(self):
        """Analyze endpoints for authentication issues"""
        public_routes = ['/login', '/register', '/forgot-password', '/reset-password', '/health']
        
        for endpoint in self.endpoints:
            route = endpoint['route']
            is_public = any(pub in route for pub in public_routes)
            has_auth = endpoint['has_auth_decorator'] or endpoint['has_require_auth']
            
            # Check for issues
            if not is_public and not has_auth:
                self.issues.append({
                    'severity': 'CRITICAL',
                    'file': endpoint['file'],
                    'line': endpoint['line'],
                    'route': route,
                    'methods': endpoint['methods'],
                    'issue': 'Missing authentication - protected route without auth check'
                })
            elif is_public and has_auth:
                self.issues.append({
                    'severity': 'WARNING',
                    'file': endpoint['file'],
                    'line': endpoint['line'],
                    'route': route,
                    'methods': endpoint['methods'],
                    'issue': 'Public route has authentication (may be intentional)'
                })
    
    def print_report(self):
        """Print audit report"""
        print("=" * 80)
        print("BACKEND AUTHENTICATION AUDIT REPORT")
        print("=" * 80)
        
        print(f"\nTotal endpoints found: {len(self.endpoints)}")
        
        # Count by auth status
        with_auth = sum(1 for e in self.endpoints if e['has_auth_decorator'] or e['has_require_auth'])
        without_auth = len(self.endpoints) - with_auth
        
        print(f"  With authentication:    {with_auth}")
        print(f"  Without authentication: {without_auth}")
        
        # Group by file
        print("\n" + "=" * 80)
        print("ENDPOINTS BY FILE")
        print("=" * 80)
        
        files = sorted(set(e['file'] for e in self.endpoints))
        for file in files:
            file_endpoints = [e for e in self.endpoints if e['file'] == file]
            print(f"\n{file} ({len(file_endpoints)} endpoints)")
            for ep in file_endpoints:
                auth_status = "✓ AUTH" if (ep['has_auth_decorator'] or ep['has_require_auth']) else "✗ NO AUTH"
                print(f"  {auth_status:12} {ep['methods']:20} {ep['route']}")
        
        # Print issues
        if self.issues:
            print("\n" + "=" * 80)
            print("SECURITY ISSUES FOUND")
            print("=" * 80)
            
            critical = [i for i in self.issues if i['severity'] == 'CRITICAL']
            warnings = [i for i in self.issues if i['severity'] == 'WARNING']
            
            if critical:
                print(f"\n🔴 CRITICAL ({len(critical)} issues)")
                for issue in critical:
                    print(f"\n  File: {issue['file']}:{issue['line']}")
                    print(f"  Route: {issue['methods']} {issue['route']}")
                    print(f"  Issue: {issue['issue']}")
            
            if warnings:
                print(f"\n⚠️  WARNING ({len(warnings)} issues)")
                for issue in warnings:
                    print(f"\n  File: {issue['file']}:{issue['line']}")
                    print(f"  Route: {issue['methods']} {issue['route']}")
                    print(f"  Issue: {issue['issue']}")
        else:
            print("\n" + "=" * 80)
            print("✅ NO SECURITY ISSUES FOUND")
            print("=" * 80)
        
        print("\n" + "=" * 80)
        print("AUDIT COMPLETE")
        print("=" * 80)

def main():
    auditor = AuthAuditor()
    auditor.scan_all_files()
    auditor.analyze_endpoints()
    auditor.print_report()

if __name__ == "__main__":
    main()
