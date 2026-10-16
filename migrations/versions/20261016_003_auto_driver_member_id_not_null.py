"""Make auto_driver.member_id required and drop the old linked_member_id stub,
completing design_docs/members/MEMBER_DRIVER_UNIFICATION_PLAN.md.

Run this only after 20261016_002 has backfilled member_id for every row
(verify with: SELECT count(*) FROM auto_driver WHERE member_id IS NULL).

Revision ID: 20261016_003
Revises: 20261016_002
Create Date: 2026-10-16
"""
from alembic import op
import sqlalchemy as sa

revision = '20261016_003'
down_revision = '20261016_002'
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column('auto_driver', 'member_id', existing_type=sa.Integer, nullable=False)
    op.drop_column('auto_driver', 'linked_member_id')


def downgrade():
    op.add_column('auto_driver', sa.Column('linked_member_id', sa.Integer, nullable=True))
    op.alter_column('auto_driver', 'member_id', existing_type=sa.Integer, nullable=True)
