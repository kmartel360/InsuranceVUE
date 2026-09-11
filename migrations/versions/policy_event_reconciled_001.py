"""Add reconciled/reconciled_at/reconciled_by to policy_event

Revision ID: policy_event_reconciled_001
Revises: auto_vehicle_purchase_fields_001
Create Date: 2026-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'policy_event_reconciled_001'
down_revision = 'auto_vehicle_purchase_fields_001'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('policy_event', schema=None) as batch_op:
        batch_op.add_column(sa.Column('reconciled', sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column('reconciled_at', sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column('reconciled_by', sa.String(length=256), nullable=True))


def downgrade():
    with op.batch_alter_table('policy_event', schema=None) as batch_op:
        batch_op.drop_column('reconciled_by')
        batch_op.drop_column('reconciled_at')
        batch_op.drop_column('reconciled')
