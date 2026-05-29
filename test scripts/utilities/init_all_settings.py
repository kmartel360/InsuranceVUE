"""
Initialize all system settings
Restores all required system settings for the application
"""
from app import create_app
from app.extensions import db
from models import SystemSettings
from datetime import datetime

app = create_app()

def create_setting(key, value, value_type, category, description):
    """Create or update a system setting"""
    setting = SystemSettings.query.filter_by(key=key).first()
    
    if setting:
        print(f"  ✓ Already exists: {key}")
        return setting
    
    setting = SystemSettings(
        key=key,
        value=str(value),
        value_type=value_type,
        category=category,
        description=description,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )
    
    db.session.add(setting)
    print(f"  ✓ Created: {key} = {value}")
    return setting

with app.app_context():
    print("=" * 60)
    print("Initializing System Settings")
    print("=" * 60)
    
    # Template System Settings
    print("\n[Template System]")
    create_setting(
        key='template_storage_path',
        value='instance/document_templates',
        value_type='string',
        category='templates',
        description='Base directory for storing document templates'
    )
    
    create_setting(
        key='feature_template_system_enabled',
        value='False',
        value_type='boolean',
        category='templates',
        description='Enable/disable the document template system'
    )
    
    create_setting(
        key='template_max_upload_size_mb',
        value='10',
        value_type='integer',
        category='templates',
        description='Maximum template file size in MB'
    )
    
    create_setting(
        key='template_generation_timeout_seconds',
        value='30',
        value_type='integer',
        category='templates',
        description='Timeout for document generation in seconds'
    )
    
    create_setting(
        key='template_enable_generation_history',
        value='True',
        value_type='boolean',
        category='templates',
        description='Enable logging of document generation history'
    )
    
    # Document System Settings
    print("\n[Document System]")
    create_setting(
        key='document_storage_path',
        value='instance/documents',
        value_type='string',
        category='documents',
        description='Base directory for storing uploaded documents'
    )
    
    create_setting(
        key='document_max_upload_size_mb',
        value='50',
        value_type='integer',
        category='documents',
        description='Maximum document upload size in MB'
    )
    
    create_setting(
        key='document_allowed_extensions',
        value='pdf,doc,docx,xls,xlsx,png,jpg,jpeg',
        value_type='string',
        category='documents',
        description='Allowed file extensions for document uploads'
    )
    
    # Application Settings
    print("\n[Application]")
    create_setting(
        key='app_name',
        value='Insurance Client Management',
        value_type='string',
        category='application',
        description='Application name'
    )
    
    create_setting(
        key='app_version',
        value='1.0.0',
        value_type='string',
        category='application',
        description='Application version'
    )
    
    create_setting(
        key='session_timeout_minutes',
        value='60',
        value_type='integer',
        category='application',
        description='User session timeout in minutes'
    )
    
    create_setting(
        key='enable_audit_logging',
        value='True',
        value_type='boolean',
        category='application',
        description='Enable audit logging for all operations'
    )
    
    # Email Settings
    print("\n[Email]")
    create_setting(
        key='email_enabled',
        value='False',
        value_type='boolean',
        category='email',
        description='Enable email notifications'
    )
    
    create_setting(
        key='email_from_address',
        value='noreply@insurance.com',
        value_type='string',
        category='email',
        description='Default from email address'
    )
    
    create_setting(
        key='email_from_name',
        value='Insurance Client Management',
        value_type='string',
        category='email',
        description='Default from name'
    )
    
    # Security Settings
    print("\n[Security]")
    create_setting(
        key='password_min_length',
        value='8',
        value_type='integer',
        category='security',
        description='Minimum password length'
    )
    
    create_setting(
        key='password_require_uppercase',
        value='True',
        value_type='boolean',
        category='security',
        description='Require uppercase letters in passwords'
    )
    
    create_setting(
        key='password_require_numbers',
        value='True',
        value_type='boolean',
        category='security',
        description='Require numbers in passwords'
    )
    
    create_setting(
        key='password_require_special',
        value='False',
        value_type='boolean',
        category='security',
        description='Require special characters in passwords'
    )
    
    create_setting(
        key='max_login_attempts',
        value='5',
        value_type='integer',
        category='security',
        description='Maximum failed login attempts before lockout'
    )
    
    create_setting(
        key='account_lockout_minutes',
        value='15',
        value_type='integer',
        category='security',
        description='Account lockout duration in minutes'
    )
    
    # Commit all changes
    try:
        db.session.commit()
        print("\n" + "=" * 60)
        print("SUCCESS!")
        print("=" * 60)
        
        # Verify
        total_settings = SystemSettings.query.count()
        print(f"\nTotal system settings: {total_settings}")
        
        # Test cache
        from app.services.settings_service import SettingsService
        settings_service = SettingsService()
        template_path = settings_service.get('template_storage_path')
        print(f"\n✓ Cache test passed: template_storage_path = '{template_path}'")
        
    except Exception as e:
        db.session.rollback()
        print(f"\n✗ Error: {e}")
