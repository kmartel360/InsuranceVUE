"""Add quoted_premium to auto_vehicle, drop per-coverage premium

Revision ID: add_vehicle_quoted_premium_001
Revises: add_auto_rating_columns_001
Create Date: 2026-08-14
"""
from alembic import op
import sqlalchemy as sa

revision = 'add_vehicle_quoted_premium_001'
down_revision = 'add_auto_rating_columns_001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('auto_vehicle',
        sa.Column('quoted_premium', sa.Numeric(12, 2), nullable=True))
    op.drop_column('auto_vehicle_coverage', 'premium')


def downgrade():
    op.drop_column('auto_vehicle', 'quoted_premium')
    op.add_column('auto_vehicle_coverage',
        sa.Column('premium', sa.Numeric(10, 2), nullable=True))
