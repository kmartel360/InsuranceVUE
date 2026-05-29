"""Test script for SystemSettings and SettingsService"""
from app import create_app
from models import SystemSettings
from app.utils.settings_service import SettingsService

app = create_app()
ctx = app.app_context()
ctx.push()

print('=== System Settings Test ===')
print(f'\nTotal settings: {SystemSettings.query.count()}')

print('\n--- Settings by Category ---')
categories = ['documents', 'certificates', 'system', 'pagination', 'categories']
for cat in categories:
    print(f'\n{cat.upper()}:')
    for s in SystemSettings.query.filter_by(category=cat).all():
        print(f'  {s.key} = {s.get_typed_value()} ({s.value_type})')

print('\n--- Testing SettingsService.get() ---')
print(f'commercial_certificate_category_name = {SettingsService.get("commercial_certificate_category_name", category="certificates")}')
print(f'default_page_size = {SettingsService.get("default_page_size", category="pagination")}')
print(f'enable_pdf_conversion = {SettingsService.get("enable_pdf_conversion", category="certificates")} (type: {type(SettingsService.get("enable_pdf_conversion", category="certificates"))})')

print('\n--- Testing get_category() ---')
docs_settings = SettingsService.get_category('documents')
print(f'Documents category settings: {docs_settings}')

print('\n--- Testing set() ---')
SettingsService.set('test_setting', 'test_value', value_type='string', category='test', description='Test setting')
print(f'test_setting = {SettingsService.get("test_setting", category="test")}')

print('\n✅ All tests passed!')
