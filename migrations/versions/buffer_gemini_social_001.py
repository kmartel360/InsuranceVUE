"""Add Buffer and Google Gemini user connections, asset share tokens, and Buffer deliveries."""

import sqlalchemy as sa
from alembic import op

revision = "buffer_gemini_social_001"
down_revision = "seed_iam_roles_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("buffer_api_key", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("buffer_organization_id", sa.String(length=128), nullable=True))
    op.add_column("users", sa.Column("buffer_organization_name", sa.String(length=255), nullable=True))
    op.add_column("users", sa.Column("buffer_connected_at", sa.DateTime(), nullable=True))
    op.add_column("users", sa.Column("gemini_api_key", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("gemini_connected_at", sa.DateTime(), nullable=True))

    op.add_column(
        "social_content_assets",
        sa.Column("public_share_token", sa.String(length=96), nullable=True),
    )
    op.create_index(
        "ix_social_content_assets_public_share_token",
        "social_content_assets",
        ["public_share_token"],
        unique=True,
    )

    op.create_table(
        "social_post_buffer_deliveries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "draft_id",
            sa.Integer(),
            sa.ForeignKey("social_post_drafts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("channel_id", sa.String(length=128), nullable=False),
        sa.Column("channel_name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("service", sa.String(length=32), nullable=False),
        sa.Column("buffer_post_id", sa.String(length=128), nullable=True),
        sa.Column("mode", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="queued"),
        sa.Column("due_at", sa.DateTime(), nullable=True),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        sa.Column("external_link", sa.String(length=2048), nullable=True),
        sa.Column("error_message", sa.String(length=1000), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "ix_social_post_buffer_deliveries_draft_id",
        "social_post_buffer_deliveries",
        ["draft_id"],
        unique=False,
    )
    op.create_index(
        "ix_social_post_buffer_deliveries_user_id",
        "social_post_buffer_deliveries",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_social_post_buffer_deliveries_buffer_post_id",
        "social_post_buffer_deliveries",
        ["buffer_post_id"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        "ix_social_post_buffer_deliveries_buffer_post_id",
        table_name="social_post_buffer_deliveries",
    )
    op.drop_index(
        "ix_social_post_buffer_deliveries_user_id",
        table_name="social_post_buffer_deliveries",
    )
    op.drop_index(
        "ix_social_post_buffer_deliveries_draft_id",
        table_name="social_post_buffer_deliveries",
    )
    op.drop_table("social_post_buffer_deliveries")

    op.drop_index(
        "ix_social_content_assets_public_share_token",
        table_name="social_content_assets",
    )
    op.drop_column("social_content_assets", "public_share_token")

    op.drop_column("users", "gemini_connected_at")
    op.drop_column("users", "gemini_api_key")
    op.drop_column("users", "buffer_connected_at")
    op.drop_column("users", "buffer_organization_name")
    op.drop_column("users", "buffer_organization_id")
    op.drop_column("users", "buffer_api_key")
