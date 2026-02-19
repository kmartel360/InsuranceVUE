"""Add organizational structure tables

Revision ID: org_structure_001
Revises: aa23428e9bde
Create Date: 2026-02-17 10:00:00

Creates:
- brokerages: Top-level organization
- branches: Office/location entities
- user_branch_access: Users can access multiple branches
- branch_performance_targets: Target tracking
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'org_structure_001'
down_revision = 'aa23428e9bde'
branch_labels = None
depends_on = None


def upgrade():
    # ==========================================================================
    # CREATE BROKERAGES TABLE
    # ==========================================================================
    op.create_table('brokerages',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('legal_name', sa.String(length=255), nullable=True),
        sa.Column('tax_id', sa.String(length=50), nullable=True),
        sa.Column('address_line1', sa.String(length=255), nullable=True),
        sa.Column('address_line2', sa.String(length=255), nullable=True),
        sa.Column('city', sa.String(length=100), nullable=True),
        sa.Column('province', sa.String(length=2), nullable=True),
        sa.Column('postal_code', sa.String(length=10), nullable=True),
        sa.Column('country', sa.String(length=2), nullable=False, server_default='CA'),
        sa.Column('phone', sa.String(length=20), nullable=True),
        sa.Column('email', sa.String(length=255), nullable=True),
        sa.Column('website', sa.String(length=255), nullable=True),
        sa.Column('logo_url', sa.String(length=500), nullable=True),
        sa.Column('primary_color', sa.String(length=7), nullable=True),
        sa.Column('default_commission_structure_id', sa.Integer(), nullable=True),
        sa.Column('settings', sa.JSON(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_brokerages_name', 'brokerages', ['name'])
    op.create_index('ix_brokerages_is_active', 'brokerages', ['is_active'])
    
    # ==========================================================================
    # CREATE BRANCHES TABLE
    # ==========================================================================
    op.create_table('branches',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('brokerage_id', sa.Integer(), nullable=False),
        sa.Column('office_code', sa.String(length=20), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('address1', sa.String(length=255), nullable=True),
        sa.Column('address2', sa.String(length=255), nullable=True),
        sa.Column('city', sa.String(length=100), nullable=True),
        sa.Column('province', sa.String(length=2), nullable=True),
        sa.Column('postal_code', sa.String(length=10), nullable=True),
        sa.Column('phone', sa.String(length=20), nullable=True),
        sa.Column('email', sa.String(length=255), nullable=True),
        sa.Column('manager_user_id', sa.Integer(), nullable=True),
        sa.Column('commission_structure_id', sa.Integer(), nullable=True),
        sa.Column('branch_type', sa.String(length=20), nullable=False, server_default='standard'),
        sa.Column('parent_branch_id', sa.Integer(), nullable=True),
        sa.Column('cost_center_code', sa.String(length=50), nullable=True),
        sa.Column('region', sa.String(length=100), nullable=True),
        sa.Column('separate_accounting', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('bank_account', sa.String(length=100), nullable=True),
        sa.Column('operating_hours', sa.JSON(), nullable=True),
        sa.Column('target_monthly_revenue', sa.Numeric(12, 2), nullable=True),
        sa.Column('target_monthly_policies', sa.Integer(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.Date(), nullable=False),
        sa.Column('updated_at', sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['brokerage_id'], ['brokerages.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['parent_branch_id'], ['branches.id'], ondelete='SET NULL')
    )
    op.create_index('ix_branches_brokerage', 'branches', ['brokerage_id'])
    op.create_index('ix_branches_office_code', 'branches', ['office_code'], unique=True)
    op.create_index('ix_branches_is_active', 'branches', ['is_active'])
    
    # ==========================================================================
    # CREATE USER_BRANCH_ACCESS TABLE
    # ==========================================================================
    op.create_table('user_branch_access',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('branch_id', sa.Integer(), nullable=False),
        sa.Column('access_level', sa.String(length=20), nullable=False, server_default='read'),
        sa.Column('can_manage', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('is_primary', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('granted_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('granted_by', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['granted_by'], ['users.id'], ondelete='SET NULL'),
        sa.UniqueConstraint('user_id', 'branch_id', name='uq_user_branch')
    )
    op.create_index('ix_user_branch_access_user', 'user_branch_access', ['user_id'])
    op.create_index('ix_user_branch_access_branch', 'user_branch_access', ['branch_id'])
    
    # ==========================================================================
    # CREATE BRANCH_PERFORMANCE_TARGETS TABLE
    # ==========================================================================
    op.create_table('branch_performance_targets',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('branch_id', sa.Integer(), nullable=False),
        sa.Column('target_month', sa.Date(), nullable=False),
        sa.Column('target_revenue', sa.Numeric(12, 2), nullable=True),
        sa.Column('target_policies', sa.Integer(), nullable=True),
        sa.Column('target_new_clients', sa.Integer(), nullable=True),
        sa.Column('actual_revenue', sa.Numeric(12, 2), nullable=True),
        sa.Column('actual_policies', sa.Integer(), nullable=True),
        sa.Column('actual_new_clients', sa.Integer(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='CASCADE'),
        sa.UniqueConstraint('branch_id', 'target_month', name='uq_branch_month')
    )
    op.create_index('ix_branch_performance_targets_branch_month', 'branch_performance_targets', ['branch_id', 'target_month'])


def downgrade():
    # Drop tables in reverse order
    op.drop_table('branch_performance_targets')
    op.drop_table('user_branch_access')
    op.drop_table('branches')
    op.drop_table('brokerages')
