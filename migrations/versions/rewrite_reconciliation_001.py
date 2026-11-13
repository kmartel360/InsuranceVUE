"""Manual statement reconciliation checkmark on both rewrite financial ledgers."""

import sqlalchemy as sa
from alembic import op


revision = "rewrite_reconciliation_001"
down_revision = "rewrite_document_inputs_001"
branch_labels = None
depends_on = None

_TABLES = ("policy_rewrite_transactions", "policy_rewrite_lifecycle_transactions")


def upgrade():
    for table in _TABLES:
        op.add_column(
            table,
            sa.Column("reconciled", sa.Boolean(), nullable=False, server_default=sa.false()),
        )
        op.add_column(table, sa.Column("reconciled_at", sa.DateTime(), nullable=True))
        op.add_column(table, sa.Column("reconciled_by", sa.Integer(), nullable=True))
        op.create_foreign_key(
            f"fk_{table}_reconciled_by",
            table,
            "users",
            ["reconciled_by"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade():
    for table in reversed(_TABLES):
        op.drop_constraint(f"fk_{table}_reconciled_by", table, type_="foreignkey")
        op.drop_column(table, "reconciled_by")
        op.drop_column(table, "reconciled_at")
        op.drop_column(table, "reconciled")
