"""add is_test_auto_account to account

Revision ID: add_test_auto_flag_001
Revises: add_auto_policy_module_001
Create Date: 2026-08-13
"""
from alembic import op
import sqlalchemy as sa

revision = 'add_test_auto_flag_001'
down_revision = 'add_auto_policy_module_001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'account',
        sa.Column('is_test_auto_account', sa.Boolean(), nullable=False, server_default=sa.text('false')),
    )


def downgrade():
    op.drop_column('account', 'is_test_auto_account')
