"""add_performance_indexes

Revision ID: 552b1c8168da
Revises: 4857d4721447
Create Date: 2026-01-31 18:12:46.968479

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '552b1c8168da'
down_revision = '4857d4721447'
branch_labels = None
depends_on = None


def upgrade():
    # Foreign key indexes
    op.create_index('idx_policy_client_customer_code', 'policy', ['client_customer_code'])
    op.create_index('idx_policy_event_client_customer_code', 'policy_event', ['client_customer_code'])
    op.create_index('idx_policy_event_policy_id', 'policy_event', ['policy_id'])
    op.create_index('idx_todo_items_client_customer_code', 'todo_items', ['client_customer_code'])
    op.create_index('idx_vehicle_expense_user_id', 'vehicle_expense', ['user_id'])
    op.create_index('idx_policy_line_of_business_id', 'policy', ['line_of_business_id'])
    
    # Date range query indexes
    op.create_index('idx_policy_expiry_date', 'policy', ['expiry_date'])
    op.create_index('idx_policy_start_date', 'policy', ['start_date'])
    op.create_index('idx_policy_event_created_at', 'policy_event', ['created_at'])
    op.create_index('idx_todo_items_created_at', 'todo_items', ['created_at'])
    op.create_index('idx_referral_created_at', 'referral', ['created_at'])
    
    # Status and type filter indexes
    op.create_index('idx_policy_is_active', 'policy', ['is_active'])
    op.create_index('idx_todo_items_completed', 'todo_items', ['completed'])
    op.create_index('idx_referral_status', 'referral', ['status'])
    op.create_index('idx_client_customer_type', 'client', ['customer_type'])
    
    # Composite indexes for common query patterns
    op.create_index('idx_policy_client_active', 'policy', ['client_customer_code', 'is_active'])
    op.create_index('idx_policy_expiry_active', 'policy', ['expiry_date', 'is_active'])


def downgrade():
    # Drop all indexes in reverse order
    op.drop_index('idx_policy_expiry_active', 'policy')
    op.drop_index('idx_policy_client_active', 'policy')
    op.drop_index('idx_client_customer_type', 'client')
    op.drop_index('idx_referral_status', 'referral')
    op.drop_index('idx_todo_items_completed', 'todo_items')
    op.drop_index('idx_policy_is_active', 'policy')
    op.drop_index('idx_referral_created_at', 'referral')
    op.drop_index('idx_todo_items_created_at', 'todo_items')
    op.drop_index('idx_policy_event_created_at', 'policy_event')
    op.drop_index('idx_policy_start_date', 'policy')
    op.drop_index('idx_policy_expiry_date', 'policy')
    op.drop_index('idx_policy_line_of_business_id', 'policy')
    op.drop_index('idx_vehicle_expense_user_id', 'vehicle_expense')
    op.drop_index('idx_todo_items_client_customer_code', 'todo_items')
    op.drop_index('idx_policy_event_policy_id', 'policy_event')
    op.drop_index('idx_policy_event_client_customer_code', 'policy_event')
    op.drop_index('idx_policy_client_customer_code', 'policy')
