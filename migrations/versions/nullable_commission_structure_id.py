"""Make commission_calculations.commission_structure_id nullable

Allows CommissionCalculation rows that were computed via the newer
BrokerageBranchAgreement + UserCommissionAgreement tables (which have no
corresponding CommissionStructure row) to be stored without violating the
NOT NULL constraint.

Revision ID: nullable_commission_structure_id
Revises: add_lob_business_segment
Create Date: 2026-02-23
"""
from alembic import op
import sqlalchemy as sa

revision = 'nullable_commission_structure_id'
down_revision = 'add_lob_business_segment'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('commission_calculations') as batch_op:
        batch_op.alter_column(
            'commission_structure_id',
            existing_type=sa.Integer(),
            nullable=True,
        )


def downgrade():
    with op.batch_alter_table('commission_calculations') as batch_op:
        batch_op.alter_column(
            'commission_structure_id',
            existing_type=sa.Integer(),
            nullable=False,
        )
