"""Add allow_chargeback to user_commission_agreements

Revision ID: add_allow_chargeback_001
Revises: add_change_log_financials_001
Create Date: 2026-08-29
"""
from alembic import op
import sqlalchemy as sa

revision = 'add_allow_chargeback_001'
down_revision = 'add_change_log_financials_001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'user_commission_agreements',
        sa.Column('allow_chargeback', sa.Boolean(), nullable=False, server_default='true'),
    )


def downgrade():
    op.drop_column('user_commission_agreements', 'allow_chargeback')
