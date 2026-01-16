"""add system settings table

Revision ID: add_system_settings
Revises: add_document_system
Create Date: 2026-01-16 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from datetime import datetime


# revision identifiers, used by Alembic.
revision = 'add_system_settings'
down_revision = 'add_document_system'
branch_labels = None
depends_on = None


def upgrade():
    # Create system_settings table
    op.create_table(
        'system_settings',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('key', sa.String(length=128), nullable=False),
        sa.Column('value', sa.Text(), nullable=True),
        sa.Column('value_type', sa.String(length=32), nullable=False),
        sa.Column('category', sa.String(length=64), nullable=False),
        sa.Column('description', sa.String(length=512), nullable=True),
        sa.Column('is_editable', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('key')
    )
    
    # Create indexes
    op.create_index('ix_system_settings_key', 'system_settings', ['key'], unique=True)
    op.create_index('ix_system_settings_category', 'system_settings', ['category'], unique=False)
    
    # Seed default settings
    now = datetime.utcnow()
    
    # Documents Category
    op.execute(f"""
        INSERT INTO system_settings (key, value, value_type, category, description, is_editable, created_at, updated_at)
        VALUES 
        ('storage_base_path', 'docs', 'string', 'documents', 'Base directory for document storage', 1, '{now}', '{now}'),
        ('client_documents_folder', 'clientdocuments', 'string', 'documents', 'Folder name for all client documents including certificates', 1, '{now}', '{now}'),
        ('max_file_size_mb', '50', 'int', 'documents', 'Maximum file upload size in megabytes', 1, '{now}', '{now}'),
        ('template_base_path', 'docs', 'string', 'documents', 'Base directory for document templates', 1, '{now}', '{now}')
    """)
    
    # Certificates Category
    op.execute(f"""
        INSERT INTO system_settings (key, value, value_type, category, description, is_editable, created_at, updated_at)
        VALUES 
        ('commercial_certificate_category_name', 'COMMERCIAL CERTIFICATE', 'string', 'certificates', 'Category name for commercial certificates', 1, '{now}', '{now}'),
        ('auto_binder_category_name', 'AUTO BINDER', 'string', 'certificates', 'Category name for auto binders', 1, '{now}', '{now}'),
        ('home_binder_category_name', 'HOME BINDER', 'string', 'certificates', 'Category name for home binders', 1, '{now}', '{now}'),
        ('liability_slip_category_name', 'LIABILITY SLIP', 'string', 'certificates', 'Category name for liability slips', 1, '{now}', '{now}'),
        ('commercial_certificate_template', 'certifcateofliability.docx', 'string', 'certificates', 'Template filename for commercial certificates', 1, '{now}', '{now}'),
        ('auto_binder_template', 'auto_binder.docx', 'string', 'certificates', 'Template filename for auto binders', 1, '{now}', '{now}'),
        ('home_binder_template', 'home_binder.docx', 'string', 'certificates', 'Template filename for home binders', 1, '{now}', '{now}'),
        ('liability_slip_template', 'liability_slip.docx', 'string', 'certificates', 'Template filename for liability slips', 1, '{now}', '{now}'),
        ('enable_pdf_conversion', 'true', 'bool', 'certificates', 'Enable automatic PDF conversion for certificates', 1, '{now}', '{now}'),
        ('certificate_token_ttl_hours', '24', 'int', 'certificates', 'Certificate download token time-to-live in hours', 1, '{now}', '{now}'),
        ('auto_categorize_certificates', 'true', 'bool', 'certificates', 'Automatically assign category to generated certificates', 1, '{now}', '{now}')
    """)
    
    # System Category
    op.execute(f"""
        INSERT INTO system_settings (key, value, value_type, category, description, is_editable, created_at, updated_at)
        VALUES 
        ('admin_role_name', 'admin', 'string', 'system', 'Name of the administrator role', 0, '{now}', '{now}'),
        ('default_timezone', 'America/Vancouver', 'string', 'system', 'Default timezone for the application', 1, '{now}', '{now}'),
        ('date_format', '%Y-%m-%d', 'string', 'system', 'Default date format', 1, '{now}', '{now}'),
        ('datetime_format', '%Y-%m-%d %H:%M:%S', 'string', 'system', 'Default datetime format', 1, '{now}', '{now}'),
        ('company_name', 'Insurance Management System', 'string', 'system', 'Company name for display', 1, '{now}', '{now}'),
        ('support_email', 'support@example.com', 'string', 'system', 'Support contact email', 1, '{now}', '{now}'),
        ('default_language', 'en', 'string', 'system', 'Default language code', 1, '{now}', '{now}'),
        ('session_timeout_minutes', '1440', 'int', 'system', 'Session timeout in minutes (1440 = 24 hours)', 1, '{now}', '{now}')
    """)
    
    # Pagination Category
    op.execute(f"""
        INSERT INTO system_settings (key, value, value_type, category, description, is_editable, created_at, updated_at)
        VALUES 
        ('default_page_size', '50', 'int', 'pagination', 'Default number of items per page', 1, '{now}', '{now}'),
        ('max_page_size', '500', 'int', 'pagination', 'Maximum number of items per page', 1, '{now}', '{now}'),
        ('default_sort_order', 'asc', 'string', 'pagination', 'Default sort order (asc or desc)', 1, '{now}', '{now}'),
        ('enable_infinite_scroll', 'false', 'bool', 'pagination', 'Enable infinite scroll instead of pagination', 1, '{now}', '{now}')
    """)
    
    # Categories Category (for document categories)
    op.execute(f"""
        INSERT INTO system_settings (key, value, value_type, category, description, is_editable, created_at, updated_at)
        VALUES 
        ('default_category_type', 'client_document', 'string', 'categories', 'Default document category type', 1, '{now}', '{now}'),
        ('require_policy_for_client_docs', 'true', 'bool', 'categories', 'Require policy association for client documents', 1, '{now}', '{now}')
    """)


def downgrade():
    # Drop indexes
    op.drop_index('ix_system_settings_category', table_name='system_settings')
    op.drop_index('ix_system_settings_key', table_name='system_settings')
    
    # Drop table
    op.drop_table('system_settings')
