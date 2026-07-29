"""backfill client lifecycle_status for existing clients

Revision ID: 3159ecafb639
Revises: 0629fdb6c24c
Create Date: 2026-07-29 11:47:35.050387

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '3159ecafb639'
down_revision = '0629fdb6c24c'
branch_labels = None
depends_on = None


def upgrade():
    # Existing rows predate the prospect lifecycle fields and were left with
    # lifecycle_status = NULL. is_prospect already defaults to false for them
    # (see 0629fdb6c24c), so explicitly stamp lifecycle_status = 'client' for
    # any non-prospect row that doesn't have it set yet.
    op.execute(
        "UPDATE account SET lifecycle_status = 'client' "
        "WHERE lifecycle_status IS NULL AND is_prospect = false"
    )


def downgrade():
    op.execute(
        "UPDATE account SET lifecycle_status = NULL "
        "WHERE lifecycle_status = 'client' AND is_prospect = false"
    )
