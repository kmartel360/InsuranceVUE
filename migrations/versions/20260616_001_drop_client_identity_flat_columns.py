"""Drop flat identity columns from client table

These columns (first_name, last_name, first_name_2, last_name_2, company_name)
have been superseded by AccountMember records.  Phase 2 analysis confirmed all
243 clients already have corresponding AccountMember records, so no data is lost.

Revision ID: 20260616_001
Revises: account_members_004
Create Date: 2026-06-16
"""
from alembic import op
import sqlalchemy as sa

revision = '20260616_001'
down_revision = 'account_members_004'
branch_labels = None
depends_on = None

_COLUMNS = [
    ('first_name',   sa.String(64)),
    ('last_name',    sa.String(64)),
    ('first_name_2', sa.String(64)),
    ('last_name_2',  sa.String(64)),
    ('company_name', sa.String(128)),
]


def upgrade():
    for col_name, _ in _COLUMNS:
        op.drop_column('client', col_name)


def downgrade():
    # Re-add columns as nullable (data is gone; restore structure only)
    for col_name, col_type in reversed(_COLUMNS):
        op.add_column('client', sa.Column(col_name, col_type, nullable=True))
