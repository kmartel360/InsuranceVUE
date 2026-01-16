"""Add document management system tables

Revision ID: add_document_system
Revises: f5df03c72667
Create Date: 2026-01-16

"""
from alembic import op
import sqlalchemy as sa
from datetime import date


# revision identifiers, used by Alembic.
revision = 'add_document_system'
down_revision = 'f5df03c72667'
branch_labels = None
depends_on = None


def upgrade():
    # Create document_categories table
    op.create_table('document_categories',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('sort_order', sa.Integer(), default=0),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('created_at', sa.Date(), nullable=False, default=date.today),
        sa.Column('updated_at', sa.Date(), nullable=False, default=date.today),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name', name='uq_document_category_name')
    )
    op.create_index(op.f('ix_document_categories_is_active'), 'document_categories', ['is_active'], unique=False)
    
    # Create documents table
    op.create_table('documents',
        sa.Column('id', sa.Integer(), nullable=False),
        
        # Client documents (insurance-related)
        sa.Column('client_customer_code', sa.String(6), nullable=True),
        sa.Column('policy_id', sa.Integer(), nullable=True),
        
        # Business/tax documents (agent's own receipts)
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('tax_category_id', sa.Integer(), nullable=True),
        sa.Column('expense_date', sa.Date(), nullable=True),
        sa.Column('expense_amount', sa.Numeric(10, 2), nullable=True),
        
        # Common fields
        sa.Column('document_category_id', sa.Integer(), nullable=False),
        sa.Column('document_type', sa.String(50), nullable=False, server_default='client'),
        sa.Column('filename', sa.String(255), nullable=False),
        sa.Column('stored_filename', sa.String(255), nullable=False),
        sa.Column('file_path', sa.Text(), nullable=False),
        sa.Column('file_size', sa.Integer(), nullable=True),
        sa.Column('mime_type', sa.String(100), nullable=True),
        sa.Column('uploaded_by', sa.String(128), nullable=True),
        sa.Column('uploaded_at', sa.Date(), nullable=False, default=date.today),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('metadata_json', sa.Text(), nullable=True),
        
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['client_customer_code'], ['client.customer_code'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['document_category_id'], ['document_categories.id']),
        sa.ForeignKeyConstraint(['policy_id'], ['policy.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['tax_category_id'], ['tax_category.id']),
        
        # Constraint: Must be either client doc OR business doc
        sa.CheckConstraint(
            "(document_type = 'client' AND client_customer_code IS NOT NULL) OR "
            "(document_type = 'business' AND user_id IS NOT NULL)",
            name='chk_document_type_consistency'
        )
    )
    
    # Indexes for performance
    op.create_index(op.f('ix_documents_client_customer_code'), 'documents', ['client_customer_code'], unique=False)
    op.create_index(op.f('ix_documents_policy_id'), 'documents', ['policy_id'], unique=False)
    op.create_index(op.f('ix_documents_user_id'), 'documents', ['user_id'], unique=False)
    op.create_index(op.f('ix_documents_tax_category_id'), 'documents', ['tax_category_id'], unique=False)
    op.create_index(op.f('ix_documents_expense_date'), 'documents', ['expense_date'], unique=False)
    op.create_index(op.f('ix_documents_document_type'), 'documents', ['document_type'], unique=False)
    op.create_index(op.f('ix_documents_uploaded_at'), 'documents', ['uploaded_at'], unique=False)
    
    # Seed document categories
    # CLIENT DOCUMENT CATEGORIES (insurance-related)
    categories_client = [
        {'name': 'MVR', 'description': 'Motor Vehicle Records', 'sort_order': 1},
        {'name': 'AUTOPLUS', 'description': 'AutoPlus Reports', 'sort_order': 2},
        {'name': 'LICENSE', 'description': 'Driver Licenses', 'sort_order': 3},
        {'name': 'OWNERSHIP', 'description': 'Vehicle Ownership Documents', 'sort_order': 4},
        {'name': 'AUTO NB', 'description': 'Auto New Business', 'sort_order': 5},
        {'name': 'HOME NB', 'description': 'Home New Business', 'sort_order': 6},
        {'name': 'CANCELLATION', 'description': 'Policy Cancellation Documents', 'sort_order': 7},
        {'name': 'POLICY CHANGE', 'description': 'Policy Change Requests', 'sort_order': 8},
        {'name': 'QUOTE', 'description': 'Insurance Quotes', 'sort_order': 9},
        {'name': 'UNDERWRITING', 'description': 'Underwriting Documents', 'sort_order': 10},
        {'name': 'HOME NB CHECKLIST', 'description': 'Home New Business Checklist', 'sort_order': 11},
        {'name': 'AUTO NB CHECKLIST', 'description': 'Auto New Business Checklist', 'sort_order': 12},
        {'name': 'CERTIFICATE', 'description': 'Generated Insurance Certificates', 'sort_order': 13},
    ]
    
    # BUSINESS/TAX DOCUMENT CATEGORIES (agent expenses)
    categories_business = [
        {'name': 'RECEIPT', 'description': 'Business Expense Receipt', 'sort_order': 14},
        {'name': 'INVOICE', 'description': 'Business Invoice', 'sort_order': 15},
        {'name': 'BANK STATEMENT', 'description': 'Bank Statement', 'sort_order': 16},
        {'name': 'TAX FORM', 'description': 'Tax Forms T4 T5 etc', 'sort_order': 17},
        {'name': 'MILEAGE LOG', 'description': 'Vehicle Mileage Log', 'sort_order': 18},
    ]
    
    all_categories = categories_client + categories_business
    
    # Insert categories using parameterized queries
    from sqlalchemy import table, column
    from sqlalchemy.sql import insert
    
    categories_table = table('document_categories',
        column('name'),
        column('description'),
        column('sort_order'),
        column('is_active'),
        column('created_at'),
        column('updated_at')
    )
    
    for cat in all_categories:
        op.execute(
            categories_table.insert().values(
                name=cat['name'],
                description=cat['description'],
                sort_order=cat['sort_order'],
                is_active=True,
                created_at=sa.func.date('now'),
                updated_at=sa.func.date('now')
            )
        )


def downgrade():
    op.drop_index(op.f('ix_documents_uploaded_at'), table_name='documents')
    op.drop_index(op.f('ix_documents_document_type'), table_name='documents')
    op.drop_index(op.f('ix_documents_expense_date'), table_name='documents')
    op.drop_index(op.f('ix_documents_tax_category_id'), table_name='documents')
    op.drop_index(op.f('ix_documents_user_id'), table_name='documents')
    op.drop_index(op.f('ix_documents_policy_id'), table_name='documents')
    op.drop_index(op.f('ix_documents_client_customer_code'), table_name='documents')
    op.drop_table('documents')
    
    op.drop_index(op.f('ix_document_categories_is_active'), table_name='document_categories')
    op.drop_table('document_categories')
