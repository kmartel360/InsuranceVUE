"""Add purchase details and lienholder city/province to auto_vehicle.

Revision ID: auto_vehicle_purchase_fields_001
Revises: auto_ont_fields_001
"""
from alembic import op
import sqlalchemy as sa


revision = 'auto_vehicle_purchase_fields_001'
down_revision = 'auto_ont_fields_001'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('auto_vehicle') as batch_op:
        batch_op.add_column(sa.Column('purchase_date', sa.Date(), nullable=True))
        batch_op.add_column(sa.Column('purchase_condition', sa.String(length=10), nullable=True))
        batch_op.add_column(sa.Column('km_at_purchase', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('lienholder_city', sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column('lienholder_province', sa.String(length=50), nullable=True))


def downgrade():
    with op.batch_alter_table('auto_vehicle') as batch_op:
        batch_op.drop_column('lienholder_province')
        batch_op.drop_column('lienholder_city')
        batch_op.drop_column('km_at_purchase')
        batch_op.drop_column('purchase_condition')
        batch_op.drop_column('purchase_date')
