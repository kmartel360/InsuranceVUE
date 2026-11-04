"""Add user-owned social assets and post drafts."""

from alembic import op
import sqlalchemy as sa


revision = "social_content_workspace_001"
down_revision = "dr14_domain_constraints_001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "social_content_assets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=64), nullable=False),
        sa.Column("mime_type", sa.String(length=32), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("alt_text", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_key", name="uq_social_content_assets_storage_key"),
    )
    op.create_index("ix_social_content_assets_user_id", "social_content_assets", ["user_id"])

    op.create_table(
        "social_post_drafts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("asset_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("caption", sa.Text(), nullable=False),
        sa.Column("platforms", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("published_url", sa.String(length=2048), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["asset_id"], ["social_content_assets.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_social_post_drafts_user_id", "social_post_drafts", ["user_id"])
    op.create_index("ix_social_post_drafts_asset_id", "social_post_drafts", ["asset_id"])
    op.create_index("ix_social_post_drafts_status", "social_post_drafts", ["status"])


def downgrade():
    op.drop_index("ix_social_post_drafts_status", table_name="social_post_drafts")
    op.drop_index("ix_social_post_drafts_asset_id", table_name="social_post_drafts")
    op.drop_index("ix_social_post_drafts_user_id", table_name="social_post_drafts")
    op.drop_table("social_post_drafts")
    op.drop_index("ix_social_content_assets_user_id", table_name="social_content_assets")
    op.drop_table("social_content_assets")