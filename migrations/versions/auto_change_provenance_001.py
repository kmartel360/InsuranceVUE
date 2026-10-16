"""Add created_in/removed_in/superseded_in change-log provenance columns to
auto_vehicle, auto_driver, auto_vehicle_coverage (Stage 2 of
design_docs/auto_policy/AUTO_POLICY_VERSIONING_PLAN.md). NULL means "existed before this feature, or
still current" — no backfill needed.

Revision ID: auto_change_provenance_001
Revises: marketing_phase1_001
Create Date: 2026-10-01
"""
from alembic import op
import sqlalchemy as sa

revision = 'auto_change_provenance_001'
down_revision = 'marketing_phase1_001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('auto_vehicle', sa.Column(
        'created_in_change_log_id', sa.Integer,
        sa.ForeignKey('auto_change_log.id', ondelete='SET NULL'), nullable=True
    ))
    op.add_column('auto_vehicle', sa.Column(
        'removed_in_change_log_id', sa.Integer,
        sa.ForeignKey('auto_change_log.id', ondelete='SET NULL'), nullable=True
    ))
    op.create_index('ix_auto_vehicle_created_in_change_log_id', 'auto_vehicle', ['created_in_change_log_id'])
    op.create_index('ix_auto_vehicle_removed_in_change_log_id', 'auto_vehicle', ['removed_in_change_log_id'])

    op.add_column('auto_driver', sa.Column(
        'created_in_change_log_id', sa.Integer,
        sa.ForeignKey('auto_change_log.id', ondelete='SET NULL'), nullable=True
    ))
    op.add_column('auto_driver', sa.Column(
        'removed_in_change_log_id', sa.Integer,
        sa.ForeignKey('auto_change_log.id', ondelete='SET NULL'), nullable=True
    ))
    op.create_index('ix_auto_driver_created_in_change_log_id', 'auto_driver', ['created_in_change_log_id'])
    op.create_index('ix_auto_driver_removed_in_change_log_id', 'auto_driver', ['removed_in_change_log_id'])

    op.add_column('auto_vehicle_coverage', sa.Column(
        'created_in_change_log_id', sa.Integer,
        sa.ForeignKey('auto_change_log.id', ondelete='SET NULL'), nullable=True
    ))
    op.add_column('auto_vehicle_coverage', sa.Column(
        'superseded_in_change_log_id', sa.Integer,
        sa.ForeignKey('auto_change_log.id', ondelete='SET NULL'), nullable=True
    ))
    op.create_index('ix_auto_vehicle_coverage_created_in_change_log_id', 'auto_vehicle_coverage', ['created_in_change_log_id'])
    op.create_index('ix_auto_vehicle_coverage_superseded_in_change_log_id', 'auto_vehicle_coverage', ['superseded_in_change_log_id'])

    # Multiple historical rows per (vehicle, code) are now allowed — only one may be "current".
    op.drop_constraint('uq_auto_vehicle_coverage', 'auto_vehicle_coverage', type_='unique')
    op.create_index(
        'uq_auto_vehicle_coverage_current',
        'auto_vehicle_coverage',
        ['auto_vehicle_id', 'coverage_code'],
        unique=True,
        postgresql_where=sa.text('superseded_in_change_log_id IS NULL'),
    )


def downgrade():
    op.drop_index('uq_auto_vehicle_coverage_current', table_name='auto_vehicle_coverage')
    op.create_unique_constraint('uq_auto_vehicle_coverage', 'auto_vehicle_coverage', ['auto_vehicle_id', 'coverage_code'])

    op.drop_index('ix_auto_vehicle_coverage_superseded_in_change_log_id', table_name='auto_vehicle_coverage')
    op.drop_index('ix_auto_vehicle_coverage_created_in_change_log_id', table_name='auto_vehicle_coverage')
    op.drop_column('auto_vehicle_coverage', 'superseded_in_change_log_id')
    op.drop_column('auto_vehicle_coverage', 'created_in_change_log_id')

    op.drop_index('ix_auto_driver_removed_in_change_log_id', table_name='auto_driver')
    op.drop_index('ix_auto_driver_created_in_change_log_id', table_name='auto_driver')
    op.drop_column('auto_driver', 'removed_in_change_log_id')
    op.drop_column('auto_driver', 'created_in_change_log_id')

    op.drop_index('ix_auto_vehicle_removed_in_change_log_id', table_name='auto_vehicle')
    op.drop_index('ix_auto_vehicle_created_in_change_log_id', table_name='auto_vehicle')
    op.drop_column('auto_vehicle', 'removed_in_change_log_id')
    op.drop_column('auto_vehicle', 'created_in_change_log_id')
