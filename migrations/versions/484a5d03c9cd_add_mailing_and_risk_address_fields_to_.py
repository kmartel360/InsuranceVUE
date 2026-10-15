"""add mailing and risk address fields to policy

Revision ID: 484a5d03c9cd
Revises: drop_legacy_commapp_001
Create Date: 2026-10-15 14:47:25.324247

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '484a5d03c9cd'
down_revision = 'drop_legacy_commapp_001'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('policy', schema=None) as batch_op:
        batch_op.add_column(sa.Column('mailing_same_as_account', sa.Boolean(), server_default='true', nullable=False))
        batch_op.add_column(sa.Column('mailing_address1', sa.String(length=256), nullable=True))
        batch_op.add_column(sa.Column('mailing_address2', sa.String(length=256), nullable=True))
        batch_op.add_column(sa.Column('mailing_city', sa.String(length=128), nullable=True))
        batch_op.add_column(sa.Column('mailing_province', sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column('mailing_postal_code', sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column('risk_same_as_mailing', sa.Boolean(), server_default='true', nullable=False))
        batch_op.add_column(sa.Column('risk_address1', sa.String(length=256), nullable=True))
        batch_op.add_column(sa.Column('risk_address2', sa.String(length=256), nullable=True))
        batch_op.add_column(sa.Column('risk_city', sa.String(length=128), nullable=True))
        batch_op.add_column(sa.Column('risk_province', sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column('risk_postal_code', sa.String(length=32), nullable=True))


def downgrade():
    with op.batch_alter_table('policy', schema=None) as batch_op:
        batch_op.drop_column('risk_postal_code')
        batch_op.drop_column('risk_province')
        batch_op.drop_column('risk_city')
        batch_op.drop_column('risk_address2')
        batch_op.drop_column('risk_address1')
        batch_op.drop_column('risk_same_as_mailing')
        batch_op.drop_column('mailing_postal_code')
        batch_op.drop_column('mailing_province')
        batch_op.drop_column('mailing_city')
        batch_op.drop_column('mailing_address2')
        batch_op.drop_column('mailing_address1')
        batch_op.drop_column('mailing_same_as_account')
