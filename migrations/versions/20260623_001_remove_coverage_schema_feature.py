"""remove dynamic coverage schema feature tables

Revision ID: 20260623_001
Revises: 20260616_002
Create Date: 2026-06-23 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '20260623_001'
down_revision = '20260616_002'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('policy_coverage', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_policy_coverage_policy_id'))
        batch_op.drop_index(batch_op.f('ix_policy_coverage_coverage_schema_id'))

    op.drop_table('policy_coverage')
    op.drop_table('coverage_schema')


def downgrade():
    op.create_table(
        'coverage_schema',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('slug', sa.String(length=100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('icon', sa.String(length=50), nullable=True),
        sa.Column('sections', sa.JSON(), nullable=False),
        sa.Column('layout_mode', sa.String(length=20), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('sort_order', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('slug'),
    )

    op.create_table(
        'policy_coverage',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('policy_id', sa.Integer(), nullable=False),
        sa.Column('coverage_schema_id', sa.Integer(), nullable=False),
        sa.Column('form_data', sa.JSON(), nullable=True),
        sa.Column('insurance_company_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['coverage_schema_id'], ['coverage_schema.id']),
        sa.ForeignKeyConstraint(['insurance_company_id'], ['insurance_company.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['policy_id'], ['policy.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('policy_id', 'coverage_schema_id', name='uq_policy_coverage_schema'),
    )

    with op.batch_alter_table('policy_coverage', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_policy_coverage_coverage_schema_id'), ['coverage_schema_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_policy_coverage_policy_id'), ['policy_id'], unique=False)
