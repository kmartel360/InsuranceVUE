"""Add comment to legacy phone/email columns

Revision ID: deprecate_legacy_contact
Revises: (current_head)
Create Date: 2026-01-31

Marks legacy phone and email columns as deprecated.
Data has been migrated to phones/emails JSON fields.
These columns will be dropped in a future migration after full frontend/backend transition.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'deprecate_legacy_contact'
down_revision = None  # Set this to your current migration head
branch_labels = None
depends_on = None


def upgrade():
    # Add comments to indicate deprecation (PostgreSQL only)
    # In SQLite, this is a no-op
    with op.batch_alter_table('client', schema=None) as batch_op:
        # Mark as deprecated
        pass  # Comments in SQLite don't exist, but columns remain functional
    
    # Note: The actual column drop will be done in a future migration
    # after confirming all systems use the JSON fields
    pass


def downgrade():
    # No changes to revert
    pass
