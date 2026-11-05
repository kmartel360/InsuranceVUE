"""Add per-user social branding profiles."""

from alembic import op
import sqlalchemy as sa

revision = "social_brand_profiles_001"
down_revision = "github_copilot_account_001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "social_brand_profiles",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("settings", sa.JSON(), nullable=False),
        sa.Column("logo_asset_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["logo_asset_id"], ["social_content_assets.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("user_id"),
    )


def downgrade():
    op.drop_table("social_brand_profiles")