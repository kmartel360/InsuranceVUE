"""Add coverage_template_id to policy_type (LineOfBusiness)

Lets an admin explicitly assign a specific CoverageTemplate to a LOB (e.g.
"Fleet" -> a custom-built template), instead of relying only on the coarse
coverage_type ('auto'/'commercial') flag or the fragile
CoverageTemplate.category name-match fallback.

Revision ID: add_lob_coverage_template_id
Revises: 5b53cd4bea71
Create Date: 2026-10-12
"""
from alembic import op
import sqlalchemy as sa

revision = 'add_lob_coverage_template_id'
down_revision = '5b53cd4bea71'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('policy_type', sa.Column('coverage_template_id', sa.Integer(), nullable=True))
    op.create_foreign_key(
        'fk_policy_type_coverage_template_id',
        'policy_type', 'coverage_templates',
        ['coverage_template_id'], ['id'],
        ondelete='SET NULL',
    )


def downgrade():
    op.drop_constraint('fk_policy_type_coverage_template_id', 'policy_type', type_='foreignkey')
    op.drop_column('policy_type', 'coverage_template_id')
