"""Add custom_coverages to commercial_coverage

Revision ID: b31ed67c4a6d
Revises: cb816bb0528b
Create Date: 2026-01-08 14:55:02.061872

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b31ed67c4a6d'
down_revision = 'cb816bb0528b'
branch_labels = None
depends_on = None


def upgrade():
    # Add custom_coverages column to commercial_coverage table
    with op.batch_alter_table('commercial_coverage', schema=None) as batch_op:
        batch_op.add_column(sa.Column('custom_coverages', sa.JSON(), nullable=True))


def downgrade():
    # Remove custom_coverages column from commercial_coverage table
    with op.batch_alter_table('commercial_coverage', schema=None) as batch_op:
        batch_op.drop_column('custom_coverages')
