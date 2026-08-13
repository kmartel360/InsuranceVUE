"""Add category to commapp_application_types

Revision ID: add_apptype_category_001
Revises: add_commapp_signoffs_001
Create Date: 2026-08-13
"""
from alembic import op
import sqlalchemy as sa

revision = 'add_apptype_category_001'
down_revision = 'add_commapp_signoffs_001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('commapp_application_types', sa.Column('category', sa.String(100), nullable=True))
    op.create_index('ix_commapp_application_types_category', 'commapp_application_types', ['category'])


def downgrade():
    op.drop_index('ix_commapp_application_types_category', 'commapp_application_types')
    op.drop_column('commapp_application_types', 'category')
