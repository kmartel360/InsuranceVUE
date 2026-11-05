"""Add encrypted GitHub Copilot account credentials to users."""

from alembic import op
import sqlalchemy as sa


revision = "github_copilot_account_001"
down_revision = "policy_rewrite_auto_quotes_001"
branch_labels = None
depends_on = None


def upgrade():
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


def downgrade():
    op.drop_index("ix_users_github_copilot_user_id", table_name="users")
    op.drop_column("users", "github_copilot_connected_at")
    op.drop_column("users", "github_copilot_username")
    op.drop_column("users", "github_copilot_user_id")
    op.drop_column("users", "github_copilot_refresh_token_expires_at")
    op.drop_column("users", "github_copilot_access_token_expires_at")
    op.drop_column("users", "github_copilot_refresh_token")
    op.drop_column("users", "github_copilot_access_token")