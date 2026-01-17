"""Merge multiple migration heads

Revision ID: merge_heads
Revises: add_document_templates, ddffcde98e95
Create Date: 2026-01-17

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'merge_heads'
down_revision = ('add_document_templates', 'ddffcde98e95')
branch_labels = None
depends_on = None


def upgrade():
    # No schema changes needed - just merging migration heads
    pass


def downgrade():
    # No schema changes to revert
    pass
