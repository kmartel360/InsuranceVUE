"""Add JSON permissions column to roles for granular IAM role-based access control."""

import sqlalchemy as sa
from alembic import op


revision = "iam_role_permissions_001"
down_revision = "standalone_activities_gcal_sync_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "roles",
        sa.Column("permissions", sa.JSON(), nullable=True),
    )


def downgrade():
    op.drop_column("roles", "permissions")
