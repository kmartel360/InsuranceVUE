"""Add premium to auto_vehicle_coverage, class/star rating to auto_vehicle

Revision ID: add_auto_rating_columns_001
Revises: add_test_auto_flag_001
Create Date: 2026-08-14
"""
from alembic import op
import sqlalchemy as sa

revision = 'add_auto_rating_columns_001'
down_revision = 'add_test_auto_flag_001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('auto_vehicle_coverage',
        sa.Column('premium', sa.Numeric(10, 2), nullable=True))

    op.add_column('auto_vehicle',
        sa.Column('class_rating', sa.String(10), nullable=True))
    op.add_column('auto_vehicle',
        sa.Column('liability_star', sa.String(5), nullable=True))
    op.add_column('auto_vehicle',
        sa.Column('collision_star', sa.String(5), nullable=True))

    # Widen notes column from varchar(255) to text
    op.alter_column('auto_vehicle_coverage', 'notes',
        existing_type=sa.String(255),
        type_=sa.Text(),
        existing_nullable=True)


def downgrade():
    op.drop_column('auto_vehicle_coverage', 'premium')
    op.drop_column('auto_vehicle', 'class_rating')
    op.drop_column('auto_vehicle', 'liability_star')
    op.drop_column('auto_vehicle', 'collision_star')
    op.alter_column('auto_vehicle_coverage', 'notes',
        existing_type=sa.Text(),
        type_=sa.String(255),
        existing_nullable=True)
