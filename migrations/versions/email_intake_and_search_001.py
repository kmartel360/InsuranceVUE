"""Extend email_logs for inbound email intake (.eml/.msg), deduplication, and raw E&O archiving."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "email_intake_and_search_001"
down_revision = "move_templates_to_docs_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "email_logs",
        sa.Column("direction", sa.String(length=16), nullable=False, server_default="outbound"),
    )
    op.add_column("email_logs", sa.Column("from_email", sa.String(length=256), nullable=True))
    op.add_column("email_logs", sa.Column("from_name", sa.String(length=256), nullable=True))
    op.add_column("email_logs", sa.Column("sent_at", sa.DateTime(), nullable=True))
    op.add_column("email_logs", sa.Column("message_id", sa.String(length=512), nullable=True))
    op.add_column("email_logs", sa.Column("content_hash", sa.String(length=64), nullable=True))
    op.add_column("email_logs", sa.Column("raw_file_path", sa.Text(), nullable=True))
    op.add_column("email_logs", sa.Column("raw_filename", sa.String(length=255), nullable=True))

    op.create_index(op.f("ix_email_logs_activity_id"), "email_logs", ["activity_id"], unique=False)
    op.create_index(op.f("ix_email_logs_direction"), "email_logs", ["direction"], unique=False)
    op.create_index(op.f("ix_email_logs_from_email"), "email_logs", ["from_email"], unique=False)
    op.create_index(op.f("ix_email_logs_sent_at"), "email_logs", ["sent_at"], unique=False)
    op.create_index(op.f("ix_email_logs_message_id"), "email_logs", ["message_id"], unique=False)
    op.create_index(op.f("ix_email_logs_content_hash"), "email_logs", ["content_hash"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_email_logs_content_hash"), table_name="email_logs")
    op.drop_index(op.f("ix_email_logs_message_id"), table_name="email_logs")
    op.drop_index(op.f("ix_email_logs_sent_at"), table_name="email_logs")
    op.drop_index(op.f("ix_email_logs_from_email"), table_name="email_logs")
    op.drop_index(op.f("ix_email_logs_direction"), table_name="email_logs")
    op.drop_index(op.f("ix_email_logs_activity_id"), table_name="email_logs")

    op.drop_column("email_logs", "raw_filename")
    op.drop_column("email_logs", "raw_file_path")
    op.drop_column("email_logs", "content_hash")
    op.drop_column("email_logs", "message_id")
    op.drop_column("email_logs", "sent_at")
    op.drop_column("email_logs", "from_name")
    op.drop_column("email_logs", "from_email")
    op.drop_column("email_logs", "direction")
