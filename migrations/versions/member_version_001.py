"""Add an opaque version counter to global Member profiles.

Revision ID: member_version_001
Revises: drop_marketing_module_001
"""

from alembic import op
import sqlalchemy as sa


revision = "member_version_001"
down_revision = "drop_marketing_module_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "account_members",
        sa.Column("_version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.alter_column("account_members", "_version", server_default=None)


def downgrade():
    op.drop_column("account_members", "_version")
