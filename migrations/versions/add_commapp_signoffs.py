"""Add commapp_signoff_library table

Revision ID: add_commapp_signoffs_001
Revises: add_doc_wizard_001
Create Date: 2026-08-10
"""
from alembic import op
import sqlalchemy as sa

revision = 'add_commapp_signoffs_001'
down_revision = 'add_doc_wizard_001'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'commapp_signoff_library',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('category', sa.String(100), nullable=False),
        sa.Column('stored_path', sa.Text(), nullable=False),
        sa.Column('original_filename', sa.String(255), nullable=False),
        sa.Column('placeholders', sa.JSON(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('order_priority', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_commapp_signoff_library_category', 'commapp_signoff_library', ['category'])


def downgrade():
    op.drop_index('ix_commapp_signoff_library_category', table_name='commapp_signoff_library')
    op.drop_table('commapp_signoff_library')
