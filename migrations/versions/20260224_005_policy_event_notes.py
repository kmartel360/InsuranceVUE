"""add notes column to policy_event for non-renewal and lapse reasons

Revision ID: 20260224_005
Revises: 20260224_004
Create Date: 2026-02-24

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '20260224_005'
down_revision = '20260224_004'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('policy_event', sa.Column('notes', sa.Text(), nullable=True))


def downgrade():
    op.drop_column('policy_event', 'notes')
