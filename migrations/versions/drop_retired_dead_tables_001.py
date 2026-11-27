"""Drop retired dead tables (commission_calculations, commapp_signoff_library) and unused GitHub Copilot user columns."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "drop_retired_dead_tables_001"
down_revision = "audit_logs_indexes_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index("ix_users_github_copilot_user_id", table_name="users")
    op.drop_column("users", "github_copilot_connected_at")
    op.drop_column("users", "github_copilot_username")
    op.drop_column("users", "github_copilot_user_id")
    op.drop_column("users", "github_copilot_refresh_token_expires_at")
    op.drop_column("users", "github_copilot_access_token_expires_at")
    op.drop_column("users", "github_copilot_refresh_token")
    op.drop_column("users", "github_copilot_access_token")

    op.drop_table("commission_calculations")
    op.drop_table("commapp_signoff_library")


def downgrade() -> None:
    op.create_table(
        "commapp_signoff_library",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(length=100), nullable=False),
        sa.Column("stored_path", sa.Text(), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("placeholders", sa.JSON(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("order_priority", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_commapp_signoff_library_category",
        "commapp_signoff_library",
        ["category"],
        unique=False,
    )

    op.create_table(
        "commission_calculations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("policy_event_id", sa.Integer(), nullable=True),
        sa.Column(
            "policy_id",
            sa.Integer(),
            sa.ForeignKey("policy_term.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "commission_structure_id",
            sa.Integer(),
            sa.ForeignKey("commission_structures.id"),
            nullable=True,
        ),
        sa.Column("premium", sa.Numeric(12, 2), nullable=False),
        sa.Column("commission_rate", sa.Numeric(5, 4), nullable=False),
        sa.Column("total_commission", sa.Numeric(12, 2), nullable=False),
        sa.Column("brokerage_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("branch_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("user_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("override_reason", sa.Text(), nullable=True),
        sa.Column("calculated_at", sa.DateTime(), nullable=False),
        sa.Column(
            "calculated_by",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
    )
    op.create_index(
        "ix_commission_calculations_policy_event_id",
        "commission_calculations",
        ["policy_event_id"],
        unique=False,
    )
    op.create_index(
        "ix_commission_calculations_policy_id",
        "commission_calculations",
        ["policy_id"],
        unique=False,
    )
    op.create_index(
        "ix_commission_calculations_calculated_at",
        "commission_calculations",
        ["calculated_at"],
        unique=False,
    )

    op.add_column("users", sa.Column("github_copilot_access_token", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("github_copilot_refresh_token", sa.Text(), nullable=True))
    op.add_column(
        "users",
        sa.Column("github_copilot_access_token_expires_at", sa.DateTime(), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("github_copilot_refresh_token_expires_at", sa.DateTime(), nullable=True),
    )
    op.add_column("users", sa.Column("github_copilot_user_id", sa.BigInteger(), nullable=True))
    op.add_column("users", sa.Column("github_copilot_username", sa.String(length=39), nullable=True))
    op.add_column("users", sa.Column("github_copilot_connected_at", sa.DateTime(), nullable=True))
    op.create_index(
        "ix_users_github_copilot_user_id",
        "users",
        ["github_copilot_user_id"],
        unique=True,
    )
