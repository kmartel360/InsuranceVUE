"""Add composite and partial performance indexes for policy rewrite lifecycle queries.

Revision ID: policy_rewrite_lifecycle_indexes_001
Revises: drop_policy_rewrite_rollout_001
Create Date: 2026-12-03 13:00:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "policy_rewrite_lifecycle_indexes_001"
down_revision = "drop_policy_rewrite_rollout_001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        "ix_policy_rewrite_quotes_writer_status_expiry",
        "policy_rewrite_quotes",
        ["writing_user_id", "status", "expiry_date"],
        unique=False,
    )
    op.create_index(
        "ix_policy_rewrite_transactions_pending",
        "policy_rewrite_transactions",
        ["quote_id", "effective_date"],
        unique=False,
        postgresql_where=sa.text("status = 'pending'"),
    )
    op.create_index(
        "ix_policy_rewrite_lifecycle_tx_pending",
        "policy_rewrite_lifecycle_transactions",
        ["quote_id", "effective_date"],
        unique=False,
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade():
    op.drop_index(
        "ix_policy_rewrite_lifecycle_tx_pending",
        table_name="policy_rewrite_lifecycle_transactions",
    )
    op.drop_index(
        "ix_policy_rewrite_transactions_pending",
        table_name="policy_rewrite_transactions",
    )
    op.drop_index(
        "ix_policy_rewrite_quotes_writer_status_expiry",
        table_name="policy_rewrite_quotes",
    )
