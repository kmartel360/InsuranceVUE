"""Add policy_id to commercial_applications

Links CommercialApplication to Policy (1:1), mirroring HomePolicyDetail.policy_id,
so the commercial application wizard becomes the commercial quote-creation flow.

Revision ID: add_policy_id_to_commapp_001
Revises: drop_member_auto_profile_001
Create Date: 2026-10-02
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'add_policy_id_to_commapp_001'
down_revision = 'drop_member_auto_profile_001'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('commercial_applications', schema=None) as batch_op:
        batch_op.add_column(sa.Column('policy_id', sa.Integer(), nullable=True))
        batch_op.create_index(
            batch_op.f('ix_commercial_applications_policy_id'), ['policy_id'], unique=True
        )
        batch_op.create_foreign_key(
            'fk_commercial_applications_policy_id', 'policy', ['policy_id'], ['id'], ondelete='CASCADE'
        )


def downgrade():
    with op.batch_alter_table('commercial_applications', schema=None) as batch_op:
        batch_op.drop_constraint('fk_commercial_applications_policy_id', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_commercial_applications_policy_id'))
        batch_op.drop_column('policy_id')
