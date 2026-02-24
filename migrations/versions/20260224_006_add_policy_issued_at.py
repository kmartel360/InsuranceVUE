"""add issued_at column to policy for quote vs issued tracking

Revision ID: 20260224_006
Revises: 20260224_005
Create Date: 2026-02-24

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '20260224_006'
down_revision = '20260224_005'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('policy', sa.Column('issued_at', sa.DateTime(), nullable=True))
    # Backfill all existing policies as issued (using created_at as issue timestamp)
    # created_at is a Date column so we cast it to timestamp
    op.execute("UPDATE policy SET issued_at = created_at::timestamp WHERE issued_at IS NULL")


def downgrade():
    op.drop_column('policy', 'issued_at')
