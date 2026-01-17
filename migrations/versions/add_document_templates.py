"""Add document template system tables

Revision ID: add_document_templates
Revises: add_system_settings, add_category_type_field
Create Date: 2026-01-16

"""
from alembic import op
import sqlalchemy as sa
from datetime import datetime


# revision identifiers, used by Alembic.
revision = 'add_document_templates'
down_revision = ('add_system_settings', 'add_category_type_field')
branch_labels = None
depends_on = None


def upgrade():
    # Create document_templates table
    op.create_table('document_templates',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('category', sa.String(100), nullable=True),
        
        # Storage
        sa.Column('template_filename', sa.String(255), nullable=False),
        sa.Column('template_path', sa.Text(), nullable=False),
        sa.Column('file_size', sa.Integer(), nullable=True),
        sa.Column('uploaded_at', sa.DateTime(), nullable=False),
        sa.Column('uploaded_by', sa.String(128), nullable=True),
        
        # Configuration
        sa.Column('field_mappings', sa.Text(), nullable=False),  # JSON
        sa.Column('custom_fields', sa.Text(), nullable=True),    # JSON
        
        # Settings
        sa.Column('is_active', sa.Boolean(), default=True, nullable=False),
        sa.Column('requires_policy', sa.Boolean(), default=False, nullable=False),
        sa.Column('default_filename_pattern', sa.String(255), nullable=True),
        
        # Metadata
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('version', sa.Integer(), default=1, nullable=False),
        
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name', name='uq_document_template_name')
    )
    op.create_index(op.f('ix_document_templates_is_active'), 'document_templates', ['is_active'], unique=False)
    op.create_index(op.f('ix_document_templates_category'), 'document_templates', ['category'], unique=False)
    
    # Create document_generation_log table
    op.create_table('document_generation_log',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('template_id', sa.Integer(), nullable=False),
        sa.Column('document_id', sa.Integer(), nullable=True),
        sa.Column('client_customer_code', sa.String(6), nullable=True),
        sa.Column('policy_id', sa.Integer(), nullable=True),
        sa.Column('generated_by', sa.String(128), nullable=True),
        sa.Column('generated_at', sa.DateTime(), nullable=False),
        sa.Column('field_values_snapshot', sa.Text(), nullable=True),  # JSON
        sa.Column('success', sa.Boolean(), nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['template_id'], ['document_templates.id'], name='fk_generation_log_template'),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id'], name='fk_generation_log_document', ondelete='SET NULL')
    )
    op.create_index(op.f('ix_document_generation_log_template_id'), 'document_generation_log', ['template_id'], unique=False)
    op.create_index(op.f('ix_document_generation_log_generated_at'), 'document_generation_log', ['generated_at'], unique=False)
    
    # Add template_id to documents table
    op.add_column('documents', sa.Column('template_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_documents_template', 'documents', 'document_templates', ['template_id'], ['id'], ondelete='SET NULL')
    op.create_index(op.f('ix_documents_template_id'), 'documents', ['template_id'], unique=False)


def downgrade():
    # Remove template_id from documents table
    op.drop_index(op.f('ix_documents_template_id'), table_name='documents')
    op.drop_constraint('fk_documents_template', 'documents', type_='foreignkey')
    op.drop_column('documents', 'template_id')
    
    # Drop document_generation_log table
    op.drop_index(op.f('ix_document_generation_log_generated_at'), table_name='document_generation_log')
    op.drop_index(op.f('ix_document_generation_log_template_id'), table_name='document_generation_log')
    op.drop_table('document_generation_log')
    
    # Drop document_templates table
    op.drop_index(op.f('ix_document_templates_category'), table_name='document_templates')
    op.drop_index(op.f('ix_document_templates_is_active'), table_name='document_templates')
    op.drop_table('document_templates')
