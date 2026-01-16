"""Add category_type and requires_policy fields to document_categories

Revision ID: add_category_type_field
Revises: 
Create Date: 2026-01-16

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'add_category_type_field'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Add new columns
    op.add_column('document_categories', sa.Column('category_type', sa.String(50), nullable=False, server_default='client_document'))
    op.add_column('document_categories', sa.Column('requires_policy', sa.Boolean(), nullable=True, server_default='0'))
    
    # Create index on category_type
    op.create_index('ix_document_categories_category_type', 'document_categories', ['category_type'])
    
    # Update existing categories to proper types
    # Tax-related categories
    op.execute("""
        UPDATE document_categories 
        SET category_type = 'tax_document' 
        WHERE name IN ('TAX FORM', 'BANK STATEMENT', 'MILEAGE LOG', 'INVOICE', 'RECEIPT')
    """)
    
    # Policy-specific categories (require policy_id)
    op.execute("""
        UPDATE document_categories 
        SET requires_policy = 1
        WHERE name IN ('AUTOPLUS', 'MVR', 'LICENSE', 'OWNERSHIP', 'AUTO NB', 'HOME NB', 
                      'CANCELLATION', 'POLICY CHANGE', 'QUOTE', 'UNDERWRITING', 
                      'HOME NB CHECKLIST', 'AUTO NB CHECKLIST', 'CERTIFICATE', 'HOME BINDER')
    """)


def downgrade():
    # Remove index
    op.drop_index('ix_document_categories_category_type', 'document_categories')
    
    # Remove columns
    op.drop_column('document_categories', 'requires_policy')
    op.drop_column('document_categories', 'category_type')
