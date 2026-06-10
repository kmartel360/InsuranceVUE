"""add google_dob to google_contact table

Revision ID: 7c4b1e92fa3d
Revises: 453e9783de9f
Create Date: 2026-06-10
"""
from alembic import op
import sqlalchemy as sa

revision = '7c4b1e92fa3d'
down_revision = '453e9783de9f'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('google_contact', sa.Column('google_dob', sa.Date(), nullable=True))


def downgrade():
    op.drop_column('google_contact', 'google_dob')
