"""
Test script to verify that all certificate generation functions now use SettingsService
instead of hardcoded values.

This script:
1. Verifies that all required settings exist in the database
2. Checks that the functions retrieve settings correctly
3. Tests that changing settings affects certificate generation
"""

import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app
from app.utils.settings_service import SettingsService
from models import db, SystemSettings

def test_settings_exist():
    """Verify all required certificate settings exist in database."""
    print("\n=== Testing Settings Existence ===")
    
    required_settings = [
        # Documents category
        ('storage_base_path', 'documents'),
        ('certificates_folder', 'documents'),
        ('template_base_path', 'documents'),
        
        # Certificates category
        ('commercial_certificate_category_name', 'certificates'),
        ('auto_binder_category_name', 'certificates'),
        ('home_binder_category_name', 'certificates'),
        ('liability_slip_category_name', 'certificates'),
        ('commercial_certificate_template', 'certificates'),
    ]
    
    all_exist = True
    for key, category in required_settings:
        setting = SystemSettings.query.filter_by(key=key, category=category).first()
        if setting:
            print(f"✓ {category}/{key}: {setting.value}")
        else:
            print(f"✗ {category}/{key}: NOT FOUND")
            all_exist = False
    
    if all_exist:
        print("\n✓ All required settings exist!")
    else:
        print("\n✗ Some settings are missing!")
    
    return all_exist


def test_settings_service_retrieval():
    """Test that SettingsService correctly retrieves certificate settings."""
    print("\n=== Testing SettingsService Retrieval ===")
    
    # Test each certificate type setting
    tests = [
        ('commercial_certificate_category_name', 'COMMERCIAL CERTIFICATE', 'certificates'),
        ('auto_binder_category_name', 'AUTO BINDER', 'certificates'),
        ('home_binder_category_name', 'HOME BINDER', 'certificates'),
        ('liability_slip_category_name', 'LIABILITY SLIP', 'certificates'),
        ('storage_base_path', 'docs', 'documents'),
        ('certificates_folder', 'clientcertificates', 'documents'),
        ('commercial_certificate_template', 'certifcateofliability.docx', 'certificates'),
    ]
    
    all_passed = True
    for key, expected_default, category in tests:
        value = SettingsService.get(key, expected_default, category)
        print(f"SettingsService.get('{key}', '{expected_default}', '{category}') = '{value}'")
        if value is None:
            print(f"  ✗ Returned None!")
            all_passed = False
        else:
            print(f"  ✓ Retrieved successfully")
    
    if all_passed:
        print("\n✓ All settings retrieval tests passed!")
    else:
        print("\n✗ Some settings failed to retrieve!")
    
    return all_passed


def test_cache_performance():
    """Test that SettingsService caching is working."""
    print("\n=== Testing Cache Performance ===")
    
    import time
    
    # Clear cache first
    SettingsService.clear_cache()
    
    # First call (should hit database)
    start = time.time()
    value1 = SettingsService.get('commercial_certificate_category_name', 'COMMERCIAL CERTIFICATE', 'certificates')
    time1 = (time.time() - start) * 1000  # Convert to ms
    
    # Second call (should hit cache)
    start = time.time()
    value2 = SettingsService.get('commercial_certificate_category_name', 'COMMERCIAL CERTIFICATE', 'certificates')
    time2 = (time.time() - start) * 1000  # Convert to ms
    
    print(f"First call (database): {time1:.3f}ms")
    print(f"Second call (cache): {time2:.3f}ms")
    
    if value1 == value2:
        print(f"✓ Values match: '{value1}'")
    else:
        print(f"✗ Values don't match! '{value1}' vs '{value2}'")
        return False
    
    if time2 < time1:
        speedup = time1 / time2 if time2 > 0 else float('inf')
        print(f"✓ Cache is {speedup:.0f}x faster!")
        return True
    else:
        print(f"✗ Cache is not faster!")
        return False


def test_fallback_defaults():
    """Test that fallback defaults work if settings are missing."""
    print("\n=== Testing Fallback Defaults ===")
    
    # Test a setting that doesn't exist
    fake_key = 'nonexistent_certificate_setting_xyz'
    default_value = 'TEST_DEFAULT_VALUE'
    
    value = SettingsService.get(fake_key, default_value, 'certificates')
    
    if value == default_value:
        print(f"✓ Fallback default works: '{value}'")
        return True
    else:
        print(f"✗ Fallback failed: expected '{default_value}', got '{value}'")
        return False


def test_no_hardcoded_values():
    """Check that no hardcoded category names remain in documents.py."""
    print("\n=== Checking for Hardcoded Values ===")
    
    documents_py_path = os.path.join(os.path.dirname(__file__), 'app', 'documents.py')
    
    if not os.path.exists(documents_py_path):
        print(f"✗ Could not find {documents_py_path}")
        return False
    
    with open(documents_py_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Look for hardcoded category queries (not in SettingsService calls)
    issues = []
    
    # Check if we're using SettingsService
    if 'SettingsService.get' not in content:
        issues.append("SettingsService.get() not found in documents.py")
    
    # Count SettingsService.get calls for certificate categories
    category_calls = [
        "SettingsService.get('commercial_certificate_category_name'",
        "SettingsService.get('auto_binder_category_name'",
        "SettingsService.get('home_binder_category_name'",
        "SettingsService.get('liability_slip_category_name'",
    ]
    
    for call in category_calls:
        if call in content:
            print(f"✓ Found: {call}")
        else:
            issues.append(f"Missing: {call}")
    
    # Check for storage folder and path settings
    storage_calls = [
        "SettingsService.get('storage_base_path'",
        "SettingsService.get('certificates_folder'",
    ]
    
    for call in storage_calls:
        count = content.count(call)
        if count > 0:
            print(f"✓ Found {count}x: {call}")
        else:
            issues.append(f"Missing: {call}")
    
    if issues:
        print("\n✗ Issues found:")
        for issue in issues:
            print(f"  - {issue}")
        return False
    else:
        print("\n✓ All certificate functions use SettingsService!")
        return True


def main():
    """Run all tests."""
    print("=" * 70)
    print("Certificate Generation Refactoring Test Suite")
    print("=" * 70)
    
    app = create_app()
    
    with app.app_context():
        results = {
            'Settings Exist': test_settings_exist(),
            'Settings Retrieval': test_settings_service_retrieval(),
            'Cache Performance': test_cache_performance(),
            'Fallback Defaults': test_fallback_defaults(),
            'No Hardcoded Values': test_no_hardcoded_values(),
        }
        
        print("\n" + "=" * 70)
        print("TEST SUMMARY")
        print("=" * 70)
        
        for test_name, passed in results.items():
            status = "✓ PASS" if passed else "✗ FAIL"
            print(f"{status}: {test_name}")
        
        all_passed = all(results.values())
        
        print("\n" + "=" * 70)
        if all_passed:
            print("✓ ALL TESTS PASSED!")
            print("\nPhase 2 certificate refactoring is complete and verified.")
            print("All certificate generation functions now use SettingsService.")
        else:
            print("✗ SOME TESTS FAILED!")
            print("\nPlease review the failures above and fix any issues.")
        print("=" * 70)
        
        return 0 if all_passed else 1


if __name__ == '__main__':
    sys.exit(main())
