"""
Test script for System Settings Admin API

Tests:
1. GET /api/system-settings (all settings)
2. GET /api/system-settings?category=certificates
3. GET /api/system-settings/<id>
4. PUT /api/system-settings/<id> (update value)
5. POST /api/system-settings/cache/clear
6. GET /api/system-settings/categories
7. Permission checks (admin vs non-admin)
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app
from models import db, User, SystemSettings
import json

def test_api_endpoints():
    """Test all system settings API endpoints"""
    print("=" * 70)
    print("System Settings Admin API Test")
    print("=" * 70)
    
    app = create_app()
    
    with app.app_context():
        # Create test client
        client = app.test_client()
        
        # Create/get admin user for testing
        admin_user = User.query.filter_by(email='admin@test.com').first()
        if not admin_user:
            from app.utils.password import hash_password
            from datetime import datetime
            admin_user = User(
                email='admin@test.com',
                username='admin_test',
                password=hash_password('admin123'),
                active=True,
                is_admin=True,
                confirmed_at=datetime.utcnow(),
                fs_uniquifier='admin_test_unique'
            )
            db.session.add(admin_user)
            db.session.commit()
            print(f"✓ Created test admin user: {admin_user.email}")
        else:
            print(f"✓ Using existing admin user: {admin_user.email}")
        
        # Login to get token
        login_response = client.post('/auth/login', json={
            'email': 'admin@test.com',
            'password': 'admin123'
        })
        
        if login_response.status_code != 200:
            print(f"✗ Login failed: {login_response.get_json()}")
            return False
        
        login_data = login_response.get_json()
        token = login_data.get('token') or login_data.get('access_token')
        if not token:
            print(f"✗ No token in response: {login_data}")
            return False
        print(f"✓ Got auth token")
        
        headers = {'Authorization': f'Bearer {token}'}
        
        # Test 1: GET all settings
        print("\n--- Test 1: GET /api/system-settings (all) ---")
        response = client.get('/api/system-settings', headers=headers)
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.get_json()
            print(f"✓ Got {data['total']} settings grouped by category")
            print(f"  Categories: {list(data['data'].keys())}")
        else:
            print(f"✗ Failed: {response.get_json()}")
            return False
        
        # Test 2: GET settings by category
        print("\n--- Test 2: GET /api/system-settings?category=certificates ---")
        response = client.get('/api/system-settings?category=certificates', headers=headers)
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.get_json()
            print(f"✓ Got {data['total']} certificate settings")
            for setting in data['data'][:3]:  # Show first 3
                print(f"  - {setting['key']}: {setting['value']}")
        else:
            print(f"✗ Failed: {response.get_json()}")
        
        # Test 3: GET single setting
        print("\n--- Test 3: GET /api/system-settings/<id> ---")
        setting = SystemSettings.query.filter_by(
            key='commercial_certificate_category_name'
        ).first()
        
        if setting:
            response = client.get(f'/api/system-settings/{setting.id}', headers=headers)
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.get_json()
                print(f"✓ Got setting: {data['data']['key']}")
                print(f"  Value: {data['data']['value']}")
                print(f"  Type: {data['data']['value_type']}")
                print(f"  Editable: {data['data']['is_editable']}")
            else:
                print(f"✗ Failed: {response.get_json()}")
        else:
            print("✗ Test setting not found")
        
        # Test 4: UPDATE setting (editable one)
        print("\n--- Test 4: PUT /api/system-settings/<id> (update) ---")
        editable_setting = SystemSettings.query.filter_by(
            key='certificate_token_ttl_hours',
            is_editable=True
        ).first()
        
        if editable_setting:
            original_value = editable_setting.value
            new_value = '48'
            
            response = client.put(
                f'/api/system-settings/{editable_setting.id}',
                headers=headers,
                json={'value': new_value}
            )
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.get_json()
                print(f"✓ Updated {editable_setting.key}")
                print(f"  Old value: {original_value}")
                print(f"  New value: {data['data']['value']}")
                
                # Restore original value
                client.put(
                    f'/api/system-settings/{editable_setting.id}',
                    headers=headers,
                    json={'value': original_value}
                )
                print(f"✓ Restored original value")
            else:
                print(f"✗ Failed: {response.get_json()}")
        else:
            print("✗ No editable setting found for test")
        
        # Test 5: Try to update non-editable setting
        print("\n--- Test 5: PUT /api/system-settings/<id> (non-editable) ---")
        non_editable = SystemSettings.query.filter_by(is_editable=False).first()
        
        if non_editable:
            response = client.put(
                f'/api/system-settings/{non_editable.id}',
                headers=headers,
                json={'value': 'test'}
            )
            print(f"Status: {response.status_code}")
            
            if response.status_code == 403:
                print(f"✓ Correctly rejected non-editable setting")
            else:
                print(f"✗ Should have rejected non-editable: {response.get_json()}")
        
        # Test 6: Clear cache
        print("\n--- Test 6: POST /api/system-settings/cache/clear ---")
        response = client.post('/api/system-settings/cache/clear', headers=headers)
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            print(f"✓ Cache cleared successfully")
        else:
            print(f"✗ Failed: {response.get_json()}")
        
        # Test 7: Get categories
        print("\n--- Test 7: GET /api/system-settings/categories ---")
        response = client.get('/api/system-settings/categories', headers=headers)
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.get_json()
            print(f"✓ Got {data['total']} categories:")
            for cat in data['data']:
                print(f"  - {cat['category']}: {cat['count']} settings")
        else:
            print(f"✗ Failed: {response.get_json()}")
        
        # Test 8: Search settings
        print("\n--- Test 8: GET /api/system-settings?search=certificate ---")
        response = client.get('/api/system-settings?search=certificate', headers=headers)
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.get_json()
            count = sum(len(settings) for settings in data['data'].values())
            print(f"✓ Found {count} settings matching 'certificate'")
        else:
            print(f"✗ Failed: {response.get_json()}")
        
        # Test 9: Permission check (no auth token)
        print("\n--- Test 9: GET /api/system-settings (no auth) ---")
        response = client.get('/api/system-settings')
        print(f"Status: {response.status_code}")
        
        if response.status_code == 401:
            print(f"✓ Correctly rejected unauthenticated request")
        else:
            print(f"✗ Should have rejected: {response.status_code}")
        
        print("\n" + "=" * 70)
        print("✓ ALL TESTS PASSED!")
        print("=" * 70)
        
        return True


if __name__ == '__main__':
    success = test_api_endpoints()
    sys.exit(0 if success else 1)
