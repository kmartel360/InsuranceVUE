"""Add coverage_template_id to document_templates

Lets an admin assign a general client document template (e.g. "Certificate of
Liability") to a specific CoverageTemplate, so the field-mapping picker only
offers that template's assigned FormComponent fields instead of every
component in the builder, and hides the legacy commercial_coverage /
commercial_application sources for templates that opt in.

Revision ID: add_dt_coverage_template_id
Revises: add_lob_coverage_template_id
Create Date: 2026-10-12
"""
from alembic import op
import sqlalchemy as sa

revision = 'add_dt_coverage_template_id'
down_revision = 'add_lob_coverage_template_id'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('document_templates', sa.Column('coverage_template_id', sa.Integer(), nullable=True))
    op.create_foreign_key(
        'fk_document_templates_coverage_template_id',
        'document_templates', 'coverage_templates',
        ['coverage_template_id'], ['id'],
        ondelete='SET NULL',
    )


def downgrade():
    op.drop_constraint('fk_document_templates_coverage_template_id', 'document_templates', type_='foreignkey')
    op.drop_column('document_templates', 'coverage_template_id')
