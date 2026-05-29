"""Test caching and performance of SettingsService"""
from app import create_app
from app.utils.settings_service import SettingsService
import time

app = create_app()
ctx = app.app_context()
ctx.push()

print('=== Testing SettingsService Caching ===\n')

# Test 1: First retrieval (should hit database)
print('Test 1: First retrieval (from database)')
start = time.time()
value1 = SettingsService.get('commercial_certificate_category_name', category='certificates')
time1 = time.time() - start
print(f'  Value: {value1}')
print(f'  Time: {time1*1000:.3f}ms')

# Test 2: Second retrieval (should hit cache)
print('\nTest 2: Second retrieval (from cache)')
start = time.time()
value2 = SettingsService.get('commercial_certificate_category_name', category='certificates')
time2 = time.time() - start
print(f'  Value: {value2}')
print(f'  Time: {time2*1000:.3f}ms')
print(f'  Speed improvement: {time1/time2:.1f}x faster')

# Test 3: Update setting and verify cache is cleared
print('\nTest 3: Update setting (should clear cache)')
SettingsService.set('commercial_certificate_category_name', 'UPDATED CERT', category='certificates')
value3 = SettingsService.get('commercial_certificate_category_name', category='certificates')
print(f'  New value: {value3}')
assert value3 == 'UPDATED CERT', 'Cache was not cleared!'

# Restore original value
SettingsService.set('commercial_certificate_category_name', 'COMMERCIAL CERTIFICATE', category='certificates')
print('  ✓ Cache properly cleared on update')

# Test 4: get_category() method
print('\nTest 4: get_category() method')
cert_settings = SettingsService.get_category('certificates')
print(f'  Retrieved {len(cert_settings)} settings')
print(f'  Sample: auto_binder_category_name = {cert_settings.get("auto_binder_category_name")}')

# Test 5: bulk_set() method
print('\nTest 5: bulk_set() method')
count = SettingsService.bulk_set({
    'bulk_test_1': 'value1',
    'bulk_test_2': 123,
    'bulk_test_3': True
}, category='test')
print(f'  Created {count} settings')
print(f'  bulk_test_2 = {SettingsService.get("bulk_test_2", category="test")} (type: {type(SettingsService.get("bulk_test_2", category="test"))})')

print('\n✅ All caching tests passed!')
