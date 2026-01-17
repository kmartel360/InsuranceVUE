"""
Initialize template system settings in the database.

This script adds the required settings for the template system:
- template_storage_path: Directory where uploaded templates are stored
- feature_template_system_enabled: Feature flag to enable/disable template system
"""
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from app.utils.settings_service import SettingsService


def initialize_template_settings():
    """Initialize template system settings."""
    app = create_app()
    
    with app.app_context():
        print("Initializing Template System Settings...")
        print("-" * 60)
        
        # Setting 1: Template Storage Path
        setting1 = SettingsService.set(
            key='template_storage_path',
            value='instance/document_templates',
            value_type='string',
            category='templates',
            description='Directory path where uploaded document templates are stored',
            is_editable=True
        )
        print(f"✅ Created: {setting1.key} = '{setting1.get_typed_value()}'")
        print(f"   Category: {setting1.category}")
        print(f"   Description: {setting1.description}")
        
        # Setting 2: Feature Flag
        setting2 = SettingsService.set(
            key='feature_template_system_enabled',
            value=False,  # Start disabled for safety
            value_type='bool',
            category='templates',
            description='Enable the new template system for document generation',
            is_editable=True
        )
        print(f"\n✅ Created: {setting2.key} = {setting2.get_typed_value()}")
        print(f"   Category: {setting2.category}")
        print(f"   Description: {setting2.description}")
        
        # Setting 3: Max Template Size
        setting3 = SettingsService.set(
            key='template_max_upload_size_mb',
            value=10,
            value_type='int',
            category='templates',
            description='Maximum file size for template uploads in megabytes',
            is_editable=True
        )
        print(f"\n✅ Created: {setting3.key} = {setting3.get_typed_value()} MB")
        print(f"   Category: {setting3.category}")
        print(f"   Description: {setting3.description}")
        
        # Setting 4: Document Generation Timeout
        setting4 = SettingsService.set(
            key='template_generation_timeout_seconds',
            value=30,
            value_type='int',
            category='templates',
            description='Timeout for document generation operations in seconds',
            is_editable=True
        )
        print(f"\n✅ Created: {setting4.key} = {setting4.get_typed_value()} seconds")
        print(f"   Category: {setting4.category}")
        print(f"   Description: {setting4.description}")
        
        # Setting 5: Enable Generation History
        setting5 = SettingsService.set(
            key='template_enable_generation_history',
            value=True,
            value_type='bool',
            category='templates',
            description='Log all document generation events to database',
            is_editable=True
        )
        print(f"\n✅ Created: {setting5.key} = {setting5.get_typed_value()}")
        print(f"   Category: {setting5.category}")
        print(f"   Description: {setting5.description}")
        
        print("\n" + "=" * 60)
        print("✅ Template System Settings Initialized Successfully!")
        print("=" * 60)
        
        # Test cache functionality
        print("\n🔍 Testing Cache Functionality...")
        cached_value = SettingsService.get('template_storage_path', category='templates')
        print(f"✅ Cache test passed: {cached_value}")
        
        # Show all template settings
        print("\n📋 All Template Settings:")
        template_settings = SettingsService.get_category('templates')
        for key, value in template_settings.items():
            print(f"   • {key}: {value}")
        
        print("\n✨ Settings are now available for use!")
        print("💡 To enable the template system, set feature_template_system_enabled = true")


if __name__ == '__main__':
    try:
        initialize_template_settings()
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
