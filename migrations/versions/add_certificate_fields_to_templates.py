"""add certificate fields to templates

Revision ID: add_cert_fields_20260123
Revises: 
Create Date: 2026-01-23 10:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'add_cert_fields_20260123'
down_revision = None  # Update this to the latest migration ID
branch_labels = None
depends_on = None


def upgrade():
    # Add certificate-specific boolean fields to document_templates
    op.add_column('document_templates', sa.Column('show_coverages', sa.Boolean(), nullable=False, server_default='0'))
    op.add_column('document_templates', sa.Column('show_certificate_holder', sa.Boolean(), nullable=False, server_default='0'))
    op.add_column('document_templates', sa.Column('show_named_insured', sa.Boolean(), nullable=False, server_default='0'))


def downgrade():
    # Remove certificate-specific fields
    op.drop_column('document_templates', 'show_named_insured')
    op.drop_column('document_templates', 'show_certificate_holder')
    op.drop_column('document_templates', 'show_coverages')
