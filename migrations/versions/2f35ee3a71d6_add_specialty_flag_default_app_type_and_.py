"""add specialty flag, default app type, and specialty tab columns

Revision ID: 2f35ee3a71d6
Revises: 4e7e11292692
Create Date: 2026-10-12 07:51:25.456289

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '2f35ee3a71d6'
down_revision = '4e7e11292692'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('commapp_application_types', schema=None) as batch_op:
        batch_op.add_column(sa.Column('is_default', sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.create_index(batch_op.f('ix_commapp_application_types_is_default'), ['is_default'], unique=False)

    with op.batch_alter_table('commapp_wizard_steps', schema=None) as batch_op:
        batch_op.add_column(sa.Column('is_specialty', sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.create_index(batch_op.f('ix_commapp_wizard_steps_is_specialty'), ['is_specialty'], unique=False)

    with op.batch_alter_table('commercial_policy_coverage', schema=None) as batch_op:
        batch_op.add_column(sa.Column('application_type_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('attached_specialty_steps', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('specialty_sections_data', sa.JSON(), nullable=True))
        batch_op.create_foreign_key(
            'fk_commercial_policy_coverage_application_type_id',
            'commapp_application_types', ['application_type_id'], ['id'], ondelete='SET NULL'
        )


def downgrade():
    with op.batch_alter_table('commercial_policy_coverage', schema=None) as batch_op:
        batch_op.drop_constraint('fk_commercial_policy_coverage_application_type_id', type_='foreignkey')
        batch_op.drop_column('specialty_sections_data')
        batch_op.drop_column('attached_specialty_steps')
        batch_op.drop_column('application_type_id')

    with op.batch_alter_table('commapp_wizard_steps', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_commapp_wizard_steps_is_specialty'))
        batch_op.drop_column('is_specialty')

    with op.batch_alter_table('commapp_application_types', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_commapp_application_types_is_default'))
        batch_op.drop_column('is_default')
