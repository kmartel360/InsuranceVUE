"""Modify existing tables for organizational structure

Revision ID: modify_existing_001
Revises: commission_001
Create Date: 2026-02-17 11:00:00

Modifies:
- users: Add brokerage/branch fields, employment info, permissions
- policy: Add branch tracking
- policy_event: Link to commission calculations
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'modify_existing_001'
down_revision = 'commission_001'
branch_labels = None
depends_on = None


def upgrade():
    # ==========================================================================
    # MODIFY USERS TABLE
    # ==========================================================================
    with op.batch_alter_table('users', schema=None) as batch_op:
        # Organizational structure
        batch_op.add_column(sa.Column('brokerage_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('branch_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('user_level', sa.String(length=20), nullable=True, 
                                       comment='agent, branch_manager, regional_manager, corporate'))
        batch_op.add_column(sa.Column('department', sa.String(length=100), nullable=True))
        
        # Employment information
        batch_op.add_column(sa.Column('employment_type', sa.String(length=20), nullable=True,
                                       comment='full_time, part_time, contractor, commission_only'))
        batch_op.add_column(sa.Column('hire_date', sa.Date(), nullable=True))
        batch_op.add_column(sa.Column('termination_date', sa.Date(), nullable=True))
        batch_op.add_column(sa.Column('employee_number', sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column('reports_to_user_id', sa.Integer(), nullable=True))
        
        # Licensing
        batch_op.add_column(sa.Column('license_number', sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column('license_expiry', sa.Date(), nullable=True))
        batch_op.add_column(sa.Column('license_province', sa.String(length=2), nullable=True))
        
        # Compensation
        batch_op.add_column(sa.Column('base_salary', sa.Numeric(12, 2), nullable=True))
        batch_op.add_column(sa.Column('default_commission_structure_id', sa.Integer(), nullable=True))
        
        # Permissions
        batch_op.add_column(sa.Column('can_manage_branches', sa.Boolean(), nullable=False, server_default='0'))
        batch_op.add_column(sa.Column('can_view_all_clients', sa.Boolean(), nullable=False, server_default='0'))
        batch_op.add_column(sa.Column('accessible_branch_ids', sa.JSON(), nullable=True,
                                       comment='Array of branch IDs user can access'))
        
        # Performance targets
        batch_op.add_column(sa.Column('monthly_target_policies', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('monthly_target_revenue', sa.Numeric(12, 2), nullable=True))
        
        # Create foreign keys
        batch_op.create_foreign_key('fk_users_brokerage', 'brokerages', ['brokerage_id'], ['id'], ondelete='SET NULL')
        batch_op.create_foreign_key('fk_users_branch', 'branches', ['branch_id'], ['id'], ondelete='SET NULL')
        batch_op.create_foreign_key('fk_users_reports_to', 'users', ['reports_to_user_id'], ['id'], ondelete='SET NULL')
        batch_op.create_foreign_key('fk_users_commission_structure', 'commission_structures', 
                                    ['default_commission_structure_id'], ['id'], ondelete='SET NULL')
    
    # Create indexes for performance
    op.create_index('ix_users_brokerage', 'users', ['brokerage_id'])
    op.create_index('ix_users_branch', 'users', ['branch_id'])
    op.create_index('ix_users_branch_level', 'users', ['branch_id', 'user_level'])
    
    # ==========================================================================
    # MODIFY POLICY TABLE
    # ==========================================================================
    with op.batch_alter_table('policy', schema=None) as batch_op:
        batch_op.add_column(sa.Column('branch_id', sa.Integer(), nullable=True,
                                       comment='Branch where policy was written'))
        batch_op.add_column(sa.Column('writing_user_id', sa.Integer(), nullable=True,
                                       comment='User who created the policy'))
        batch_op.add_column(sa.Column('servicing_user_id', sa.Integer(), nullable=True,
                                       comment='User currently servicing the policy'))
        
        batch_op.create_foreign_key('fk_policy_branch', 'branches', ['branch_id'], ['id'], ondelete='SET NULL')
        batch_op.create_foreign_key('fk_policy_writing_user', 'users', ['writing_user_id'], ['id'], ondelete='SET NULL')
        batch_op.create_foreign_key('fk_policy_servicing_user', 'users', ['servicing_user_id'], ['id'], ondelete='SET NULL')
    
    op.create_index('ix_policy_branch', 'policy', ['branch_id'])
    op.create_index('ix_policy_branch_date', 'policy', ['branch_id', 'start_date'])
    
    # ==========================================================================
    # MODIFY POLICY_EVENT TABLE
    # ==========================================================================
    with op.batch_alter_table('policy_event', schema=None) as batch_op:
        batch_op.add_column(sa.Column('commission_calculation_id', sa.Integer(), nullable=True,
                                       comment='Link to detailed commission calculation'))
        batch_op.add_column(sa.Column('processed_by_user_id', sa.Integer(), nullable=True,
                                       comment='User who processed this transaction'))
        
        batch_op.create_foreign_key('fk_policy_event_commission_calc', 'commission_calculations', 
                                    ['commission_calculation_id'], ['id'], ondelete='SET NULL')
        batch_op.create_foreign_key('fk_policy_event_processed_by', 'users', 
                                    ['processed_by_user_id'], ['id'], ondelete='SET NULL')
    
    op.create_index('ix_policy_event_commission_calc', 'policy_event', ['commission_calculation_id'])


def downgrade():
    # ==========================================================================
    # REVERT POLICY_EVENT TABLE
    # ==========================================================================
    with op.batch_alter_table('policy_event', schema=None) as batch_op:
        batch_op.drop_constraint('fk_policy_event_commission_calc', type_='foreignkey')
        batch_op.drop_constraint('fk_policy_event_processed_by', type_='foreignkey')
        batch_op.drop_column('commission_calculation_id')
        batch_op.drop_column('processed_by_user_id')
    
    # ==========================================================================
    # REVERT POLICY TABLE
    # ==========================================================================
    with op.batch_alter_table('policy', schema=None) as batch_op:
        batch_op.drop_constraint('fk_policy_branch', type_='foreignkey')
        batch_op.drop_constraint('fk_policy_writing_user', type_='foreignkey')
        batch_op.drop_constraint('fk_policy_servicing_user', type_='foreignkey')
        batch_op.drop_column('branch_id')
        batch_op.drop_column('writing_user_id')
        batch_op.drop_column('servicing_user_id')
    
    # ==========================================================================
    # REVERT USERS TABLE
    # ==========================================================================
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_constraint('fk_users_brokerage', type_='foreignkey')
        batch_op.drop_constraint('fk_users_branch', type_='foreignkey')
        batch_op.drop_constraint('fk_users_reports_to', type_='foreignkey')
        batch_op.drop_constraint('fk_users_commission_structure', type_='foreignkey')
        
        batch_op.drop_column('brokerage_id')
        batch_op.drop_column('branch_id')
        batch_op.drop_column('user_level')
        batch_op.drop_column('department')
        batch_op.drop_column('employment_type')
        batch_op.drop_column('hire_date')
        batch_op.drop_column('termination_date')
        batch_op.drop_column('employee_number')
        batch_op.drop_column('reports_to_user_id')
        batch_op.drop_column('license_number')
        batch_op.drop_column('license_expiry')
        batch_op.drop_column('license_province')
        batch_op.drop_column('base_salary')
        batch_op.drop_column('default_commission_structure_id')
        batch_op.drop_column('can_manage_branches')
        batch_op.drop_column('can_view_all_clients')
        batch_op.drop_column('accessible_branch_ids')
        batch_op.drop_column('monthly_target_policies')
        batch_op.drop_column('monthly_target_revenue')
