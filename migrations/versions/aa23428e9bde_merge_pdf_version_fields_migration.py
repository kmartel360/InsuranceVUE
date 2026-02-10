"""Merge PDF version fields migration

Revision ID: aa23428e9bde
Revises: 0960b951972c, add_pdf_version_fields
Create Date: 2026-02-10 18:55:08.249961

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'aa23428e9bde'
down_revision = ('0960b951972c', 'add_pdf_version_fields')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
