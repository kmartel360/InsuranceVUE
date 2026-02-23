"""Add coverage_type to policy_type (LineOfBusiness)

Allows each LOB to declare which coverage form applies:
  'auto'       -> show Auto Coverage tab
  'commercial' -> show Commercial Coverage tab
  NULL         -> no coverage form (home, life, etc.)

Revision ID: add_lob_coverage_type
Revises: nullable_commission_structure_id
Create Date: 2026-02-23
"""
from alembic import op
import sqlalchemy as sa

revision = 'add_lob_coverage_type'
down_revision = 'nullable_commission_structure_id'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('policy_type', sa.Column('coverage_type', sa.String(20), nullable=True))


def downgrade():
    op.drop_column('policy_type', 'coverage_type')
