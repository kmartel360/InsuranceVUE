"""Add insurance_company_id to auto_policy

Revision ID: add_auto_policy_insurer_fk_001
Revises: add_change_log_financials_001
Create Date: 2026-08-15
"""
from alembic import op
import sqlalchemy as sa

revision = 'add_auto_policy_insurer_fk_001'
down_revision = 'add_change_log_financials_001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('auto_policy', sa.Column(
        'insurance_company_id', sa.Integer,
        sa.ForeignKey('insurance_company.id', ondelete='SET NULL'),
        nullable=True
    ))
    op.create_index('ix_auto_policy_insurance_company_id', 'auto_policy', ['insurance_company_id'])


def downgrade():
    op.drop_index('ix_auto_policy_insurance_company_id', 'auto_policy')
    op.drop_column('auto_policy', 'insurance_company_id')
