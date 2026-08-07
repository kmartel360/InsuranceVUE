"""Add template_type to commapp_document_templates

Revision ID: commapp_template_pdf_support
Revises: seed_system_settings_001
Create Date: 2026-08-07
"""
from alembic import op
import sqlalchemy as sa

revision = 'commapp_template_pdf_support'
down_revision = 'a7c4e1f92b3d'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'commapp_document_templates',
        sa.Column('template_type', sa.String(20), nullable=False, server_default='docx'),
    )


def downgrade():
    op.drop_column('commapp_document_templates', 'template_type')
