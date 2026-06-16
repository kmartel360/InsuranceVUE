"""Drop flat identity columns from client table

These columns (first_name, last_name, first_name_2, last_name_2, company_name)
have been superseded by AccountMember records.  Phase 2 analysis confirmed all
243 clients already have corresponding AccountMember records, so no data is lost.

Revision ID: 20260616_001
Revises: d9f48bc6e744
Create Date: 2026-06-16
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect as sa_inspect

revision = '20260616_001'
down_revision = 'd9f48bc6e744'
branch_labels = None
depends_on = None

_COLUMNS = [
    ('first_name',   sa.String(64)),
    ('last_name',    sa.String(64)),
    ('first_name_2', sa.String(64)),
    ('last_name_2',  sa.String(64)),
    ('company_name', sa.String(128)),
]


def _existing_columns():
    """Return the set of column names that actually exist in the client table."""
    bind = op.get_bind()
    inspector = sa_inspect(bind)
    return {col['name'] for col in inspector.get_columns('client')}


def upgrade():
    existing = _existing_columns()
    for col_name, _ in _COLUMNS:
        if col_name in existing:
            op.drop_column('client', col_name)


def downgrade():
    # Re-add columns as nullable (data is gone; restore structure only)
    existing = _existing_columns()
    for col_name, col_type in reversed(_COLUMNS):
        if col_name not in existing:
            op.add_column('client', sa.Column(col_name, col_type, nullable=True))
