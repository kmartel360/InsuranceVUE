"""Add addresses JSON column to account_members

Revision ID: account_members_002
Revises: account_members_001
Create Date: 2026-06-02
"""
from alembic import op
import sqlalchemy as sa

revision = 'account_members_002'
down_revision = 'account_members_001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'account_members',
        sa.Column('addresses', sa.JSON(), nullable=True, server_default='[]'),
    )


def downgrade():
    op.drop_column('account_members', 'addresses')
