"""
Automated Frontend Authentication Audit
Scans Vue router configuration and checks route protection
"""
import os
import re
import json
from pathlib import Path

class FrontendAuthAuditor:
    def __init__(self, frontend_dir="frontend-new/src"):
        self.frontend_dir = Path(frontend_dir)
        self.routes = []
        self.issues = []
        
    def scan_router_files(self):
        """Scan router configuration files"""
        router_dir = self.frontend_dir / "plugins" / "router"
        
        if router_dir.exists():
            for file in router_dir.glob("*.js"):
                self.scan_router_file(file)
        
        # Also check src/router
        alt_router_dir = self.frontend_dir / "router"
        if alt_router_dir.exists():
            for file in alt_router_dir.glob("*.js"):
                self.scan_router_file(file)
    
    def scan_router_file(self, filepath):
        """Scan a router configuration file"""
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Find route definitions
        # Look for objects with path and component properties
        route_pattern = r"\{[^}]*path:\s*['\"]([^'\"]+)['\"][^}]*\}"
        
        for match in re.finditer(route_pattern, content):
            route_obj = match.group(0)
            path_match = re.search(r"path:\s*['\"]([^'\"]+)['\"]", route_obj)
            
            if path_match:
                path = path_match.group(1)
                
                # Check for requiresAuth
                requires_auth = 'requiresAuth' in route_obj or 'meta' in route_obj and 'requiresAuth: true' in route_obj
                
                # Check for component name
                component_match = re.search(r"component:\s*([A-Za-z0-9_]+)", route_obj)
                component = component_match.group(1) if component_match else "Unknown"
                
                self.routes.append({
                    'file': filepath.name,
                    'path': path,
                    'component': component,
                    'requires_auth': requires_auth,
                    'raw': route_obj[:100]  # First 100 chars for reference
                })
    
    def scan_views_for_api_calls(self):
        """Scan view files for API calls to check auth header usage"""
        views_dir = self.frontend_dir / "views"
        api_calls = []
        
        if views_dir.exists():
            for file in views_dir.rglob("*.vue"):
                with open(file, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Find axios calls
                axios_patterns = [
                    r"axios\.(get|post|put|delete|patch)\s*\(['\"]([^'\"]+)",
                    r"this\.\$axios\.(get|post|put|delete|patch)\s*\(['\"]([^'\"]+)"
                ]
                
                for pattern in axios_patterns:
                    for match in re.finditer(pattern, content):
                        method = match.group(1)
                        url = match.group(2)
                        
                        # Check if using API service or raw axios
                        using_service = 'Api' in content or 'import' in content and 'services' in content
                        
                        api_calls.append({
                            'file': file.name,
                            'method': method.upper(),
                            'url': url,
                            'using_service': using_service
                        })
        
        return api_calls
    
    def analyze_routes(self):
        """Analyze routes for authentication issues"""
        public_routes = ['/', '/login', '/register', '/forgot-password', '/reset-password', '/about']
        
        for route in self.routes:
            path = route['path']
            is_public = path in public_routes or path.startswith('/public')
            requires_auth = route['requires_auth']
            
            # Check for issues
            if not is_public and not requires_auth:
                self.issues.append({
                    'severity': 'CRITICAL',
                    'file': route['file'],
                    'path': path,
                    'component': route['component'],
                    'issue': 'Protected route missing requiresAuth flag'
                })
            elif is_public and requires_auth:
                self.issues.append({
                    'severity': 'INFO',
                    'file': route['file'],
                    'path': path,
                    'component': route['component'],
                    'issue': 'Public route has requiresAuth (may be intentional)'
                })
    
    def check_auth_provider(self):
        """Check if AuthProvider or navigation guard is implemented"""
        router_files = list((self.frontend_dir / "plugins" / "router").glob("*.js"))
        alt_router_files = list((self.frontend_dir / "router").glob("*.js")) if (self.frontend_dir / "router").exists() else []
        
        has_auth_guard = False
        for file in router_files + alt_router_files:
            with open(file, 'r', encoding='utf-8') as f:
                content = f.read()
                if 'beforeEach' in content or 'beforeEnter' in content:
                    has_auth_guard = True
                    break
        
        return has_auth_guard
    
    def print_report(self):
        """Print audit report"""
        print("=" * 80)
        print("FRONTEND AUTHENTICATION AUDIT REPORT")
        print("=" * 80)
        
        print(f"\nTotal routes found: {len(self.routes)}")
        
        # Count by auth status
        with_auth = sum(1 for r in self.routes if r['requires_auth'])
        without_auth = len(self.routes) - with_auth
        
        print(f"  With requiresAuth:    {with_auth}")
        print(f"  Without requiresAuth: {without_auth}")
        
        # Check auth guard
        has_guard = self.check_auth_provider()
        print(f"\nNavigation guard (beforeEach): {'✓ FOUND' if has_guard else '✗ NOT FOUND'}")
        
        # Print all routes
        print("\n" + "=" * 80)
        print("ALL ROUTES")
        print("=" * 80)
        
        for route in sorted(self.routes, key=lambda r: r['path']):
            auth_status = "✓ PROTECTED" if route['requires_auth'] else "✗ PUBLIC"
            print(f"{auth_status:15} {route['path']:30} ({route['component']})")
        
        # Scan API calls
        print("\n" + "=" * 80)
        print("API CALLS IN VIEWS")
        print("=" * 80)
        
        api_calls = self.scan_views_for_api_calls()
        if api_calls:
            raw_axios = [c for c in api_calls if not c['using_service']]
            with_service = [c for c in api_calls if c['using_service']]
            
            print(f"\nTotal API calls found: {len(api_calls)}")
            print(f"  Using API service:  {len(with_service)}")
            print(f"  Raw axios calls:    {len(raw_axios)}")
            
            if raw_axios:
                print("\n⚠️  Files with raw axios calls:")
                for call in raw_axios[:10]:  # Show first 10
                    print(f"  {call['file']:30} {call['method']:6} {call['url']}")
                if len(raw_axios) > 10:
                    print(f"  ... and {len(raw_axios) - 10} more")
        
        # Print issues
        if self.issues:
            print("\n" + "=" * 80)
            print("SECURITY ISSUES FOUND")
            print("=" * 80)
            
            critical = [i for i in self.issues if i['severity'] == 'CRITICAL']
            info = [i for i in self.issues if i['severity'] == 'INFO']
            
            if critical:
                print(f"\n🔴 CRITICAL ({len(critical)} issues)")
                for issue in critical:
                    print(f"\n  Path: {issue['path']}")
                    print(f"  File: {issue['file']}")
                    print(f"  Component: {issue['component']}")
                    print(f"  Issue: {issue['issue']}")
            
            if info:
                print(f"\nℹ️  INFO ({len(info)} items)")
                for issue in info:
                    print(f"  {issue['path']} - {issue['issue']}")
        else:
            print("\n" + "=" * 80)
            print("✅ NO CRITICAL ISSUES FOUND")
            print("=" * 80)
        
        print("\n" + "=" * 80)
        print("AUDIT COMPLETE")
        print("=" * 80)

def main():
    auditor = FrontendAuthAuditor()
    auditor.scan_router_files()
    auditor.analyze_routes()
    auditor.print_report()

if __name__ == "__main__":
    main()
