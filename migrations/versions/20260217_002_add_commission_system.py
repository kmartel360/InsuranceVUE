"""Add commission system tables

Revision ID: commission_001
Revises: org_structure_001
Create Date: 2026-02-17 10:30:00

Creates:
- commission_structures: Three-way split definitions
- commission_calculations: Audit trail of all calculations
- commission_company_agreements: Insurance company-specific rates
- commission_overrides: Manual adjustments
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'commission_001'
down_revision = 'org_structure_001'
branch_labels = None
depends_on = None


def upgrade():
    # ==========================================================================
    # CREATE COMMISSION_STRUCTURES TABLE
    # ==========================================================================
    op.create_table('commission_structures',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('brokerage_percentage', sa.Numeric(5, 2), nullable=False),
        sa.Column('branch_percentage', sa.Numeric(5, 2), nullable=False),
        sa.Column('user_percentage', sa.Numeric(5, 2), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('is_default', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('transaction_types', sa.String(length=100), nullable=True),  # CSV: NBS,RWL,etc
        sa.Column('user_id', sa.Integer(), nullable=True),  # User-specific override
        sa.Column('branch_id', sa.Integer(), nullable=True),  # Branch-specific override
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('effective_date', sa.Date(), nullable=True),
        sa.Column('end_date', sa.Date(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('created_by', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL'),
        # Check constraint: percentages must sum to 100
        sa.CheckConstraint(
            'brokerage_percentage + branch_percentage + user_percentage = 100.00',
            name='ck_commission_structure_total_100'
        )
    )
    op.create_index('ix_commission_structures_code', 'commission_structures', ['code'], unique=True)
    op.create_index('ix_commission_structures_active', 'commission_structures', ['is_active', 'effective_date'])
    op.create_index('ix_commission_structures_user', 'commission_structures', ['user_id'])
    op.create_index('ix_commission_structures_branch', 'commission_structures', ['branch_id'])
    
    # ==========================================================================
    # CREATE COMMISSION_CALCULATIONS TABLE
    # ==========================================================================
    op.create_table('commission_calculations',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('policy_event_id', sa.Integer(), nullable=True),
        sa.Column('policy_id', sa.Integer(), nullable=False),
        sa.Column('commission_structure_id', sa.Integer(), nullable=False),
        sa.Column('premium', sa.Numeric(12, 2), nullable=False),
        sa.Column('commission_rate', sa.Numeric(5, 4), nullable=False),
        sa.Column('total_commission', sa.Numeric(12, 2), nullable=False),
        sa.Column('brokerage_amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('branch_amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('user_amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('override_reason', sa.Text(), nullable=True),
        sa.Column('calculated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('calculated_by', sa.Integer(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['policy_event_id'], ['policy_event.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['policy_id'], ['policy.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['commission_structure_id'], ['commission_structures.id']),
        sa.ForeignKeyConstraint(['calculated_by'], ['users.id'], ondelete='SET NULL')
    )
    op.create_index('ix_commission_calculations_policy_event', 'commission_calculations', ['policy_event_id'])
    op.create_index('ix_commission_calculations_policy', 'commission_calculations', ['policy_id'])
    op.create_index('ix_commission_calculations_date', 'commission_calculations', ['calculated_at'])
    
    # ==========================================================================
    # CREATE COMMISSION_COMPANY_AGREEMENTS TABLE
    # ==========================================================================
    op.create_table('commission_company_agreements',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('insurance_company_id', sa.Integer(), nullable=False),
        sa.Column('policy_type_id', sa.Integer(), nullable=False),
        sa.Column('transaction_types', sa.String(length=100), nullable=False),  # CSV
        sa.Column('commission_rate', sa.Numeric(5, 4), nullable=False),
        sa.Column('criteria', sa.JSON(), nullable=True),  # Advanced matching rules
        sa.Column('commission_structure_id', sa.Integer(), nullable=True),  # Optional default structure
        sa.Column('effective_date', sa.Date(), nullable=False),
        sa.Column('end_date', sa.Date(), nullable=True),
        sa.Column('priority', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('created_by', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['insurance_company_id'], ['insurance_company.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['policy_type_id'], ['policy_type.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['commission_structure_id'], ['commission_structures.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL')
    )
    op.create_index('ix_commission_company_agreements_lookup', 
                    'commission_company_agreements', 
                    ['insurance_company_id', 'policy_type_id', 'effective_date'])
    op.create_index('ix_commission_company_agreements_dates', 
                    'commission_company_agreements', 
                    ['effective_date', 'end_date'])
    
    # ==========================================================================
    # CREATE COMMISSION_OVERRIDES TABLE
    # ==========================================================================
    op.create_table('commission_overrides',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('commission_calculation_id', sa.Integer(), nullable=False),
        sa.Column('original_total', sa.Numeric(12, 2), nullable=False),
        sa.Column('override_total', sa.Numeric(12, 2), nullable=False),
        sa.Column('override_brokerage', sa.Numeric(12, 2), nullable=True),
        sa.Column('override_branch', sa.Numeric(12, 2), nullable=True),
        sa.Column('override_user', sa.Numeric(12, 2), nullable=True),
        sa.Column('reason', sa.Text(), nullable=False),
        sa.Column('approved_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('created_by', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['commission_calculation_id'], ['commission_calculations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['approved_by'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='CASCADE')
    )
    op.create_index('ix_commission_overrides_calculation', 'commission_overrides', ['commission_calculation_id'])
    
    # Add foreign key from brokerages to commission_structures (circular reference)
    op.create_foreign_key(
        'fk_brokerages_default_commission_structure',
        'brokerages', 'commission_structures',
        ['default_commission_structure_id'], ['id'],
        ondelete='SET NULL'
    )
    
    # Add foreign key from branches to commission_structures
    op.create_foreign_key(
        'fk_branches_commission_structure',
        'branches', 'commission_structures',
        ['commission_structure_id'], ['id'],
        ondelete='SET NULL'
    )


def downgrade():
    # Drop foreign keys first
    op.drop_constraint('fk_branches_commission_structure', 'branches', type_='foreignkey')
    op.drop_constraint('fk_brokerages_default_commission_structure', 'brokerages', type_='foreignkey')
    
    # Drop tables in reverse order
    op.drop_table('commission_overrides')
    op.drop_table('commission_company_agreements')
    op.drop_table('commission_calculations')
    op.drop_table('commission_structures')
