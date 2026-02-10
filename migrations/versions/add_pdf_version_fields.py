"""add_pdf_version_fields

Revision ID: add_pdf_version_fields
Revises: a8b2b7c38e4c
Create Date: 2026-02-10 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'add_pdf_version_fields'
down_revision = 'a8b2b7c38e4c'
branch_labels = None
depends_on = None


def upgrade():
    # Add PDF version fields to documents table
    with op.batch_alter_table('documents', schema=None) as batch_op:
        batch_op.add_column(sa.Column('pdf_version_path', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('pdf_version_filename', sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column('pdf_generated_at', sa.DateTime(), nullable=True))


def downgrade():
    # Remove PDF version fields from documents table
    with op.batch_alter_table('documents', schema=None) as batch_op:
        batch_op.drop_column('pdf_generated_at')
        batch_op.drop_column('pdf_version_filename')
        batch_op.drop_column('pdf_version_path')
