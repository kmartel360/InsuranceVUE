"""Merge policy schema improvements with token_blacklist branch.

Revision ID: 20260224_002
Revises: 20260224_001, add_token_blacklist
Create Date: 2026-02-24
"""
from alembic import op

revision = '20260224_002'
down_revision = ('20260224_001', 'add_token_blacklist')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
