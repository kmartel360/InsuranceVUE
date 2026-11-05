"""Persist policy information from the transplanted Auto quote editor."""

from alembic import op
import sqlalchemy as sa


revision = "rewrite_quote_ui_001"
down_revision = "social_brand_profiles_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "policy_rewrite_quotes",
        sa.Column("policy_information", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
    )


def downgrade():
    op.drop_column("policy_rewrite_quotes", "policy_information")
