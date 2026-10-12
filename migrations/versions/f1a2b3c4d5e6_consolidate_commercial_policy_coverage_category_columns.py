"""consolidate commercial_policy_coverage category columns into coverage_data

Revision ID: f1a2b3c4d5e6
Revises: 8a3c5f2e9d41
Create Date: 2026-10-12 09:26:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'f1a2b3c4d5e6'
down_revision = '8a3c5f2e9d41'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('commercial_policy_coverage', schema=None) as batch_op:
        batch_op.add_column(sa.Column('coverage_data', sa.JSON(), nullable=True))
        batch_op.drop_column('liability_data')
        batch_op.drop_column('automobile_liability_data')
        batch_op.drop_column('multi_peril_data')
        batch_op.drop_column('business_interruption_data')
        batch_op.drop_column('equipment_breakdown_data')
        batch_op.drop_column('crime_data')
        batch_op.drop_column('cyber_data')
        batch_op.drop_column('legal_data')
        batch_op.drop_column('additional_coverages')
        batch_op.drop_column('custom_coverages')
        batch_op.drop_column('business_information_data')
        batch_op.drop_column('operations_data')
        batch_op.drop_column('insurance_history_data')
        batch_op.drop_column('other_exposures_data')
        batch_op.drop_column('location_premises_data')
        batch_op.drop_column('additional_parties_data')
        batch_op.drop_column('declarations_data')
        batch_op.drop_column('specialty_sections_data')


def downgrade():
    with op.batch_alter_table('commercial_policy_coverage', schema=None) as batch_op:
        batch_op.add_column(sa.Column('specialty_sections_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('declarations_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('additional_parties_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('location_premises_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('other_exposures_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('insurance_history_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('operations_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('business_information_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('custom_coverages', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('additional_coverages', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('legal_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('cyber_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('crime_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('equipment_breakdown_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('business_interruption_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('multi_peril_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('automobile_liability_data', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('liability_data', sa.JSON(), nullable=True))
        batch_op.drop_column('coverage_data')
