"""Add device, IP, location, and last_seen_at metadata columns to refresh_tokens."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "refresh_token_metadata_001"
down_revision = "underwriting_manuals_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("refresh_tokens", sa.Column("ip_address", sa.String(length=64), nullable=True))
    op.add_column("refresh_tokens", sa.Column("user_agent", sa.String(length=512), nullable=True))
    op.add_column("refresh_tokens", sa.Column("device_label", sa.String(length=120), nullable=True))
    op.add_column("refresh_tokens", sa.Column("location", sa.String(length=160), nullable=True))
    op.add_column("refresh_tokens", sa.Column("last_seen_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("refresh_tokens", "last_seen_at")
    op.drop_column("refresh_tokens", "location")
    op.drop_column("refresh_tokens", "device_label")
    op.drop_column("refresh_tokens", "user_agent")
    op.drop_column("refresh_tokens", "ip_address")
