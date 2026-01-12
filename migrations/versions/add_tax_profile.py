"""Add tax_profile table

Revision ID: add_tax_profile
Revises: b31ed67c4a6d
Create Date: 2026-01-11

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'add_tax_profile'
down_revision = 'b31ed67c4a6d'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('tax_profile',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('year', sa.Integer(), nullable=False),
        sa.Column('marital_status', sa.String(32), nullable=True),
        sa.Column('spouse_income', sa.Numeric(12, 2), nullable=True),
        sa.Column('number_of_children', sa.Integer(), default=0),
        sa.Column('children_under_7', sa.Integer(), default=0),
        sa.Column('vehicle_business_percent', sa.Numeric(5, 2), nullable=True),
        sa.Column('home_office_business_percent', sa.Numeric(5, 2), nullable=True),
        sa.Column('rrsp_contributions', sa.Numeric(12, 2), nullable=True),
        sa.Column('childcare_expenses', sa.Numeric(12, 2), nullable=True),
        sa.Column('medical_expenses', sa.Numeric(12, 2), nullable=True),
        sa.Column('tuition_fees', sa.Numeric(12, 2), nullable=True),
        sa.Column('other_income', sa.Numeric(12, 2), nullable=True),
        sa.Column('tax_installments_paid', sa.Numeric(12, 2), nullable=True),
        sa.Column('created_at', sa.Date(), nullable=True),
        sa.Column('updated_at', sa.Date(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.UniqueConstraint('user_id', 'year', name='uq_tax_profile_user_year')
    )
    op.create_index(op.f('ix_tax_profile_user_id'), 'tax_profile', ['user_id'], unique=False)
    op.create_index(op.f('ix_tax_profile_year'), 'tax_profile', ['year'], unique=False)


def downgrade():
    op.drop_index(op.f('ix_tax_profile_year'), table_name='tax_profile')
    op.drop_index(op.f('ix_tax_profile_user_id'), table_name='tax_profile')
    op.drop_table('tax_profile')
