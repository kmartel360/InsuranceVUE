"""Add premium_change, premium_type, premium_notes to auto_change_log

Revision ID: add_change_log_financials_001
Revises: add_vehicle_quoted_premium_001
Create Date: 2026-08-14
"""
from alembic import op
import sqlalchemy as sa

revision = 'add_change_log_financials_001'
down_revision = 'add_vehicle_quoted_premium_001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('auto_change_log', sa.Column('premium_change', sa.Numeric(10, 2), nullable=True))
    op.add_column('auto_change_log', sa.Column('premium_type', sa.String(20), nullable=True))
    op.add_column('auto_change_log', sa.Column('premium_notes', sa.Text, nullable=True))


def downgrade():
    op.drop_column('auto_change_log', 'premium_notes')
    op.drop_column('auto_change_log', 'premium_type')
    op.drop_column('auto_change_log', 'premium_change')
