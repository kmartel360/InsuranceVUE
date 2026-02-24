"""Add term_type to policy

Revision ID: 20260224_003
Revises: 20260224_002
Create Date: 2026-02-24

Adds an explicit term_type column ('NBS' or 'RWL') to the policy table.
This replaces the boolean is_renewal derivation and enables clean
grouping in earnings, book-of-business, and dashboard reporting.
"""
from alembic import op
import sqlalchemy as sa

revision = '20260224_003'
down_revision = '20260224_002'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('policy', sa.Column('term_type', sa.String(10), nullable=True))

    # Backfill from is_renewal: True → 'RWL', False / NULL → 'NBS'
    op.execute("""
        UPDATE policy
        SET term_type = CASE WHEN is_renewal = TRUE THEN 'RWL' ELSE 'NBS' END
    """)


def downgrade():
    op.drop_column('policy', 'term_type')
