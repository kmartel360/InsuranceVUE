"""Add Ontario auto vehicle and driver fields

Revision ID: auto_vehicle_driver_ontario_fields_001
Revises: backfill_auto_policy_links_001
Create Date: 2026-08-31

"""
from alembic import op
import sqlalchemy as sa

revision = 'auto_ont_fields_001'
down_revision = 'backfill_auto_policy_links_001'
branch_labels = None
depends_on = None


def upgrade():
    # ── auto_vehicle new columns ──────────────────────────────────────────────
    with op.batch_alter_table('auto_vehicle') as batch_op:
        batch_op.add_column(sa.Column('km_one_way',    sa.Integer(),           nullable=True))
        batch_op.add_column(sa.Column('ownership',     sa.String(20),          nullable=True))  # owned|leased|financed
        batch_op.add_column(sa.Column('is_commercial', sa.Boolean(),           nullable=False, server_default='false'))
        batch_op.add_column(sa.Column('use_class',     sa.Integer(),           nullable=True))   # 35|36|44
        batch_op.add_column(sa.Column('pleasure_pct',  sa.Numeric(5, 2),      nullable=True))
        batch_op.add_column(sa.Column('business_pct',  sa.Numeric(5, 2),      nullable=True))
        batch_op.add_column(sa.Column('normal_radius', sa.Integer(),           nullable=True))
        batch_op.add_column(sa.Column('max_radius',    sa.Integer(),           nullable=True))
        batch_op.add_column(sa.Column('gvw',           sa.Integer(),           nullable=True))

    # ── auto_driver new columns ───────────────────────────────────────────────
    with op.batch_alter_table('auto_driver') as batch_op:
        batch_op.add_column(sa.Column('convictions',                sa.JSON(),          nullable=True))
        batch_op.add_column(sa.Column('claims',                     sa.JSON(),          nullable=True))
        batch_op.add_column(sa.Column('lapses',                     sa.JSON(),          nullable=True))
        batch_op.add_column(sa.Column('occupation',                 sa.String(100),     nullable=True))
        batch_op.add_column(sa.Column('relationship',               sa.String(50),      nullable=True))
        batch_op.add_column(sa.Column('retired',                    sa.Boolean(),       nullable=False, server_default='false'))
        batch_op.add_column(sa.Column('continuously_insured_since', sa.Date(),          nullable=True))
        batch_op.add_column(sa.Column('current_company_since',      sa.Date(),          nullable=True))
        batch_op.add_column(sa.Column('current_carrier',            sa.String(255),     nullable=True))


def downgrade():
    with op.batch_alter_table('auto_vehicle') as batch_op:
        for col in ('km_one_way', 'ownership', 'is_commercial', 'use_class',
                    'pleasure_pct', 'business_pct', 'normal_radius', 'max_radius', 'gvw'):
            batch_op.drop_column(col)

    with op.batch_alter_table('auto_driver') as batch_op:
        for col in ('convictions', 'claims', 'lapses', 'occupation', 'relationship',
                    'retired', 'continuously_insured_since', 'current_company_since', 'current_carrier'):
            batch_op.drop_column(col)
