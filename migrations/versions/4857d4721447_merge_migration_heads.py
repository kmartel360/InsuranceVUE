"""merge_migration_heads

Revision ID: 4857d4721447
Revises: 7845c005195a, deprecate_legacy_contact
Create Date: 2026-01-31 18:12:39.979242

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '4857d4721447'
down_revision = ('7845c005195a', 'deprecate_legacy_contact')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
