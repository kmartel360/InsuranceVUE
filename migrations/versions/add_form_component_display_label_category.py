"""add display_label and category to commapp_form_components

Revision ID: add_form_component_display_label_category
Revises: 
Create Date: 2026-08-08

"""
from alembic import op
import sqlalchemy as sa

revision = 'add_form_component_display_label_category'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('commapp_form_components', sa.Column('display_label', sa.String(200), nullable=True))
    op.add_column('commapp_form_components', sa.Column('category', sa.String(100), nullable=True))
    op.create_index('ix_commapp_form_components_category', 'commapp_form_components', ['category'])


def downgrade():
    op.drop_index('ix_commapp_form_components_category', table_name='commapp_form_components')
    op.drop_column('commapp_form_components', 'category')
    op.drop_column('commapp_form_components', 'display_label')
