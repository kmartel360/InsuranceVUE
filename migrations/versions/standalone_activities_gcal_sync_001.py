"""Allow standalone tasks without a client and track linked Google Calendar event IDs."""

import sqlalchemy as sa
from alembic import op


revision = "standalone_activities_gcal_sync_001"
down_revision = "rewrite_x_date_actions_001"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column(
        "client_activities",
        "client_customer_code",
        existing_type=sa.String(length=6),
        nullable=True,
    )
    op.add_column(
        "client_activities",
        sa.Column("google_event_id", sa.String(length=255), nullable=True),
    )


def downgrade():
    op.drop_column("client_activities", "google_event_id")
    op.alter_column(
        "client_activities",
        "client_customer_code",
        existing_type=sa.String(length=6),
        nullable=False,
    )
