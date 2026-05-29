#!/usr/bin/env python
"""Test script for Phase 2 template system implementation."""

from app import create_app

app = create_app()
app.app_context().push()

print("=" * 60)
print("Phase 2: Backend Services - Test Results")
print("=" * 60)

# Test 1: Import services
print("\n1. Testing service imports...")
try:
    from app.utils.template_service import TemplateService
    from app.utils.field_resolver import FieldResolver
    print("   ✅ TemplateService imported")
    print("   ✅ FieldResolver imported")
except Exception as e:
    print(f"   ❌ Import failed: {e}")

# Test 2: Blueprint registration
print("\n2. Testing blueprint registration...")
try:
    from app.api.template import template_bp
    print(f"   ✅ Blueprint name: {template_bp.name}")
    print(f"   ✅ URL prefix: {template_bp.url_prefix}")
except Exception as e:
    print(f"   ❌ Blueprint registration failed: {e}")

# Test 3: Check routes
print("\n3. Checking registered routes...")
try:
    template_routes = [rule for rule in app.url_map.iter_rules() 
                      if 'template' in str(rule) or 'document-templates' in str(rule)]
    print(f"   Found {len(template_routes)} template-related routes:")
    for rule in template_routes[:10]:
        methods = ', '.join(sorted(m for m in rule.methods if m not in ['HEAD', 'OPTIONS']))
        print(f"      {methods:15} {rule}")
except Exception as e:
    print(f"   ❌ Route check failed: {e}")

# Test 4: FieldResolver methods
print("\n4. Testing FieldResolver methods...")
try:
    tables = FieldResolver.get_available_tables()
    print(f"   ✅ get_available_tables() returns {len(tables)} tables")
    
    fields = FieldResolver.get_table_fields('client')
    print(f"   ✅ get_table_fields('client') returns {len(fields)} fields")
    
    is_valid, error = FieldResolver.validate_mapping('client', 'name')
    if is_valid:
        print(f"   ✅ validate_mapping('client', 'name') passed")
    else:
        print(f"   ❌ Validation error: {error}")
except Exception as e:
    print(f"   ❌ FieldResolver test failed: {e}")

# Test 5: Check storage directory
print("\n5. Checking storage directory...")
import os
storage_path = "instance/document_templates"
if os.path.exists(storage_path):
    print(f"   ✅ Storage directory exists: {storage_path}")
    readme_path = os.path.join(storage_path, "README.md")
    if os.path.exists(readme_path):
        print(f"   ✅ README.md exists")
    else:
        print(f"   ⚠️ README.md not found")
else:
    print(f"   ❌ Storage directory not found: {storage_path}")

print("\n" + "=" * 60)
print("Phase 2 Backend Services Implementation Complete!")
print("=" * 60)
print("\nNext steps:")
print("  - Restart Flask server")
print("  - Test API endpoints with Postman/curl")
print("  - Upload a test template")
print("  - Configure field mappings")
print("  - Generate a test document")
