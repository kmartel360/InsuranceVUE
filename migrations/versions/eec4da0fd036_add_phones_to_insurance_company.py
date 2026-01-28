"""add_phones_to_insurance_company

Revision ID: eec4da0fd036
Revises: 803a541a4769
Create Date: 2026-01-28 14:26:17.462139

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'eec4da0fd036'
down_revision = '803a541a4769'
branch_labels = None
depends_on = None


def upgrade():
    # Add phones column to insurance_company table
    op.add_column('insurance_company', sa.Column('phones', sa.JSON(), nullable=True))


def downgrade():
    # Remove phones column
    op.drop_column('insurance_company', 'phones')
