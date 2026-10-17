"""Drop the legacy `auto_coverage` table. The AutoCoverage model is fully
retired in favor of the new Auto Policy module (AutoPolicy/AutoVehicle/
AutoDriver). Of 17 existing rows, 14 had already been migrated on-demand to
an AutoPolicy via `convert_legacy_policy()`; the remaining 3 un-migrated
policies' legacy vehicle data is intentionally discarded per explicit user
authorization (small volume, no bulk migration needed). See
design_docs/auto_policy/AUTO_POLICY_DEAD_CODE_FINDINGS.md.

Revision ID: 20261016_005
Revises: 20261016_004
Create Date: 2026-10-16
"""
from alembic import op
import sqlalchemy as sa

revision = '20261016_005'
down_revision = '20261016_004'
branch_labels = None
depends_on = None


def upgrade():
    op.drop_table('auto_coverage')


def downgrade():
    op.create_table(
        'auto_coverage',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('policy_id', sa.Integer(), nullable=False),
        sa.Column('vehicles', sa.JSON(), nullable=True),
        sa.Column('coverages', sa.JSON(), nullable=True),
        sa.Column('endorsements', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.Date(), nullable=True),
        sa.Column('updated_at', sa.Date(), nullable=True),
        sa.ForeignKeyConstraint(['policy_id'], ['policy.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_auto_coverage_policy_id'), 'auto_coverage', ['policy_id'], unique=False)
