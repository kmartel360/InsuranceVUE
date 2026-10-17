"""Drop Account.is_test_auto_account — fully orphaned (write-only toggle, never
read by any auto-coverage/auto-policy logic). See
design_docs/accounts/ACCOUNTS_MODULE_AUDIT.md finding #4.

Revision ID: 20261016_004
Revises: 20261016_003
Create Date: 2026-10-16
"""
from alembic import op
import sqlalchemy as sa

revision = '20261016_004'
down_revision = '20261016_003'
branch_labels = None
depends_on = None


def upgrade():
    op.drop_column('account', 'is_test_auto_account')


def downgrade():
    op.add_column(
        'account',
        sa.Column('is_test_auto_account', sa.Boolean(), nullable=False, server_default=sa.text('false')),
    )
