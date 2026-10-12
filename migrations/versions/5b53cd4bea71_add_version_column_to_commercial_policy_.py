"""add version column to commercial_policy_coverage

Revision ID: 5b53cd4bea71
Revises: f1a2b3c4d5e6
Create Date: 2026-10-12 15:01:07.306337

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '5b53cd4bea71'
down_revision = 'f1a2b3c4d5e6'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('commercial_policy_coverage', schema=None) as batch_op:
        batch_op.add_column(sa.Column('_version', sa.Integer(), nullable=False, server_default='1'))


def downgrade():
    with op.batch_alter_table('commercial_policy_coverage', schema=None) as batch_op:
        batch_op.drop_column('_version')

        batch_op.create_index(batch_op.f('ix_commapp_application_types_is_active'), ['is_active'], unique=False)
        batch_op.create_index(batch_op.f('ix_commapp_application_types_code'), ['code'], unique=True)
        batch_op.create_index(batch_op.f('ix_commapp_application_types_category'), ['category'], unique=False)

    with op.batch_alter_table('commercial_policy_coverage', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_commercial_policy_coverage_policy_id'))
        batch_op.create_index(batch_op.f('ix_commercial_policy_coverage_policy_id'), ['policy_id'], unique=False)
        batch_op.create_unique_constraint(batch_op.f('commercial_policy_coverage_policy_id_key'), ['policy_id'], postgresql_nulls_not_distinct=False)
        batch_op.drop_column('_version')

    op.create_table('sessions',
    sa.Column('id', sa.INTEGER(), autoincrement=True, nullable=False),
    sa.Column('session_id', sa.VARCHAR(length=255), autoincrement=False, nullable=True),
    sa.Column('data', postgresql.BYTEA(), autoincrement=False, nullable=True),
    sa.Column('expiry', postgresql.TIMESTAMP(), autoincrement=False, nullable=True),
    sa.PrimaryKeyConstraint('id', name=op.f('sessions_pkey')),
    sa.UniqueConstraint('session_id', name=op.f('sessions_session_id_key'), postgresql_include=[], postgresql_nulls_not_distinct=False)
    )
    # ### end Alembic commands ###
