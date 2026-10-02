"""Drop legacy member_auto_profiles and policy_drivers tables.

The person-level driving-record concept (MemberAutoProfile/PolicyDriver) is
fully superseded by the new Auto module's AutoDriver model, which already
carries every field these tables had plus policy-term versioning and a
linked_member_id stub for cross-policy identity linking. At the time of this
migration there were 6 orphaned member_auto_profiles rows (no policy_drivers
pointed at them) and 0 policy_drivers rows, so nothing of value is lost.

Revision ID: drop_member_auto_profile_001
Revises: c48fd484f68c
Create Date: 2026-10-02
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'drop_member_auto_profile_001'
down_revision = 'c48fd484f68c'
branch_labels = None
depends_on = None


def upgrade():
    op.drop_table('policy_drivers')
    op.drop_table('member_auto_profiles')


def downgrade():
    op.create_table(
        'member_auto_profiles',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('member_id', sa.Integer(), sa.ForeignKey('account_members.id', ondelete='CASCADE'), nullable=False, unique=True, index=True),
        sa.Column('license_number', sa.String(20)),
        sa.Column('license_province', sa.String(5), server_default='ON'),
        sa.Column('license_class', sa.String(10)),
        sa.Column('g1_date', sa.Date()),
        sa.Column('g2_date', sa.Date()),
        sa.Column('g_date', sa.Date()),
        sa.Column('drivers_training', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('drivers_training_date', sa.Date()),
        sa.Column('gender', sa.String(16)),
        sa.Column('marital_status', sa.String(20)),
        sa.Column('occupation', sa.String(128)),
        sa.Column('retired', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('continuously_insured_since', sa.Date()),
        sa.Column('current_carrier', sa.String(128)),
        sa.Column('current_company_since', sa.Date()),
        sa.Column('claims', sa.JSON()),
        sa.Column('convictions', sa.JSON()),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )
    op.create_table(
        'policy_drivers',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('policy_id', sa.Integer(), sa.ForeignKey('policy.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('member_id', sa.Integer(), sa.ForeignKey('account_members.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('role', sa.String(20), nullable=False, server_default='principal'),
        sa.Column('principal_vehicle_id', sa.String(32)),
        sa.UniqueConstraint('policy_id', 'member_id', name='uq_policy_driver'),
    )
