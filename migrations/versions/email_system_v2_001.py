"""Add email template categories, user email signatures, and email_logs history table."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "email_system_v2_001"
down_revision = "seed_boat_basic_stub_form_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("email_signature", sa.Text(), nullable=True))

    op.add_column(
        "email_template",
        sa.Column(
            "category",
            sa.String(length=32),
            nullable=False,
            server_default="general",
        ),
    )
    op.create_index("ix_email_template_category", "email_template", ["category"], unique=False)

    # Categorize existing seeded templates cleanly
    op.execute(
        sa.text(
            """
            UPDATE email_template
            SET category = CASE
                WHEN key LIKE 'prospect_xdate%' THEN 'prospect_xdate'
                WHEN key IN ('renewal', 'commercial') THEN 'renewal'
                WHEN key LIKE 'crossSell%' THEN 'cross_sell'
                WHEN key LIKE 'quote_%' THEN 'quote_proposal'
                ELSE 'general'
            END
            """
        )
    )

    op.create_table(
        "email_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "customer_code",
            sa.String(length=6),
            sa.ForeignKey("account.customer_code", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "policy_id",
            sa.Integer(),
            sa.ForeignKey("policy_rewrite_quotes.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "activity_id",
            sa.Integer(),
            sa.ForeignKey("client_activities.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("template_key", sa.String(length=64), nullable=True),
        sa.Column("delivery_method", sa.String(length=32), nullable=False, server_default="smtp"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="sent"),
        sa.Column("to_email", sa.String(length=256), nullable=False),
        sa.Column("cc_emails", sa.JSON(), nullable=True),
        sa.Column("bcc_emails", sa.JSON(), nullable=True),
        sa.Column("subject", sa.String(length=500), nullable=False),
        sa.Column("body_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("attachments", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_email_logs_user_id", "email_logs", ["user_id"], unique=False)
    op.create_index("ix_email_logs_customer_code", "email_logs", ["customer_code"], unique=False)
    op.create_index("ix_email_logs_policy_id", "email_logs", ["policy_id"], unique=False)
    op.create_index("ix_email_logs_created_at", "email_logs", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_email_logs_created_at", table_name="email_logs")
    op.drop_index("ix_email_logs_policy_id", table_name="email_logs")
    op.drop_index("ix_email_logs_customer_code", table_name="email_logs")
    op.drop_index("ix_email_logs_user_id", table_name="email_logs")
    op.drop_table("email_logs")

    op.drop_index("ix_email_template_category", table_name="email_template")
    op.drop_column("email_template", "category")

    op.drop_column("users", "email_signature")
