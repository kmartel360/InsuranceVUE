"""Add optional user_id and branch_id attribution columns to earnings_adjustment.

Revision ID: earnings_adjustment_attribution_001
Revises: cleanup_system_settings_001
Create Date: 2026-11-26
"""

from alembic import op
import sqlalchemy as sa


revision = "earnings_adjustment_attribution_001"
down_revision = "cleanup_system_settings_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("earnings_adjustment", sa.Column("user_id", sa.Integer(), nullable=True))
    op.add_column("earnings_adjustment", sa.Column("branch_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_earnings_adjustment_user_id",
        "earnings_adjustment",
        "users",
        ["user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_earnings_adjustment_branch_id",
        "earnings_adjustment",
        "branches",
        ["branch_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_earnings_adjustment_user_id", "earnings_adjustment", ["user_id"], unique=False)
    op.create_index("ix_earnings_adjustment_branch_id", "earnings_adjustment", ["branch_id"], unique=False)


def downgrade():
    op.drop_index("ix_earnings_adjustment_branch_id", table_name="earnings_adjustment")
    op.drop_index("ix_earnings_adjustment_user_id", table_name="earnings_adjustment")
    op.drop_constraint("fk_earnings_adjustment_branch_id", "earnings_adjustment", type_="foreignkey")
    op.drop_constraint("fk_earnings_adjustment_user_id", "earnings_adjustment", type_="foreignkey")
    op.drop_column("earnings_adjustment", "branch_id")
    op.drop_column("earnings_adjustment", "user_id")
