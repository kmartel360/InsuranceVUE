"""add non-coverage tab JSON columns to commercial_policy_coverage

Revision ID: 4e7e11292692
Revises: ef4f4593a9dd
Create Date: 2026-10-10 17:40:57.779555

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '4e7e11292692'
down_revision = 'ef4f4593a9dd'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('commercial_policy_coverage', schema=None) as batch_op:
        batch_op.add_column(sa.Column('business_information_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('operations_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('insurance_history_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('other_exposures_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('location_premises_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('additional_parties_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('declarations_data', sa.JSON(), nullable=True))


def downgrade():
    with op.batch_alter_table('commercial_policy_coverage', schema=None) as batch_op:
        batch_op.drop_column('declarations_data')
        batch_op.drop_column('additional_parties_data')
        batch_op.drop_column('location_premises_data')
        batch_op.drop_column('other_exposures_data')
        batch_op.drop_column('insurance_history_data')
        batch_op.drop_column('operations_data')
        batch_op.drop_column('business_information_data')
