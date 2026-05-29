"""
Check and display all system settings in the database
"""
from app import create_app
from app.extensions import db
from models import SystemSettings

app = create_app()

with app.app_context():
    settings = SystemSettings.query.all()
    
    print("=" * 60)
    print(f"System Settings in Database: {len(settings)}")
    print("=" * 60)
    
    if not settings:
        print("\n✗ No system settings found!")
        print("\nExpected settings:")
        print("  - template_storage_path")
        print("  - feature_template_system_enabled")
        print("  - template_max_upload_size_mb")
        print("  - template_generation_timeout_seconds")
        print("  - template_enable_generation_history")
    else:
        print()
        for setting in settings:
            print(f"Key: {setting.key}")
            print(f"  Value: {setting.value}")
            print(f"  Type: {setting.value_type}")
            print(f"  Category: {setting.category}")
            print(f"  Description: {setting.description}")
            print()
