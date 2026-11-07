"""Rewrite-only cancellation evidence and linked financial servicing."""

from alembic import op
import sqlalchemy as sa

revision = "rewrite_cancellation_001"
down_revision = "rewrite_policy_changes_001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "policy_rewrite_cancellations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("quote_id", sa.Integer(), sa.ForeignKey("policy_rewrite_quotes.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("bound_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("contract_snapshot", sa.JSON(), nullable=False),
        sa.Column("affected_change_ids", sa.JSON(), nullable=False),
        sa.Column("invalidated_draft_ids", sa.JSON(), nullable=False),
        sa.Column("reason", sa.Text()),
        sa.Column("created_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("restored_at", sa.DateTime(timezone=True)),
        sa.Column("restoration_type", sa.String(16)),
        sa.Column("restored_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.CheckConstraint("restoration_type IS NULL OR restoration_type IN ('rescind', 'reinstate')", name="ck_rewrite_restoration_type"),
        sa.CheckConstraint("(restored_at IS NULL) = (restoration_type IS NULL)", name="ck_rewrite_restoration_state"),
    )
    op.create_index("ix_policy_rewrite_cancellations_quote_id", "policy_rewrite_cancellations", ["quote_id"])
    op.create_index("uq_rewrite_active_cancellation", "policy_rewrite_cancellations", ["quote_id"], unique=True,
                    postgresql_where=sa.text("restored_at IS NULL"))
    op.create_table(
        "policy_rewrite_lifecycle_transactions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("quote_id", sa.Integer(), sa.ForeignKey("policy_rewrite_quotes.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("cancellation_id", sa.Integer(), sa.ForeignKey("policy_rewrite_cancellations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("transaction_type", sa.String(16), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("premium", sa.Numeric(12, 2)),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("statement_month", sa.String(7)),
        sa.Column("gross_commission", sa.Numeric(12, 2)),
        sa.Column("brokerage_amount", sa.Numeric(12, 2)),
        sa.Column("branch_amount", sa.Numeric(12, 2)),
        sa.Column("agent_amount", sa.Numeric(12, 2)),
        sa.Column("agreement_snapshot", sa.JSON(), nullable=False),
        sa.Column("original_change_transaction_id", sa.Integer(), sa.ForeignKey("policy_rewrite_transactions.id", ondelete="RESTRICT")),
        sa.Column("inverse_of_id", sa.Integer(), sa.ForeignKey("policy_rewrite_lifecycle_transactions.id", ondelete="RESTRICT"), unique=True),
        sa.Column("adjustment_of_id", sa.Integer(), sa.ForeignKey("policy_rewrite_lifecycle_transactions.id", ondelete="RESTRICT")),
        sa.Column("reason", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("transaction_type IN ('XLC', 'XLC_REV', 'PCH_VOID', 'PCH_RESTORE', 'ADJ')", name="ck_rewrite_lifecycle_transaction_type"),
        sa.CheckConstraint("status IN ('pending', 'confirmed')", name="ck_rewrite_lifecycle_financial_status"),
        sa.CheckConstraint("statement_month IS NULL OR statement_month ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'", name="ck_rewrite_lifecycle_statement_month"),
        sa.CheckConstraint(
            "(status = 'pending' AND statement_month IS NULL AND gross_commission IS NULL "
            "AND brokerage_amount IS NULL AND branch_amount IS NULL AND agent_amount IS NULL) OR "
            "(status = 'confirmed' AND premium IS NOT NULL AND statement_month IS NOT NULL "
            "AND gross_commission IS NOT NULL AND brokerage_amount IS NOT NULL AND branch_amount IS NOT NULL AND agent_amount IS NOT NULL)",
            name="ck_rewrite_lifecycle_readiness"),
        sa.CheckConstraint(
            "(transaction_type = 'XLC' AND inverse_of_id IS NULL AND original_change_transaction_id IS NULL AND adjustment_of_id IS NULL) OR "
            "(transaction_type = 'PCH_VOID' AND inverse_of_id IS NULL AND original_change_transaction_id IS NOT NULL AND adjustment_of_id IS NULL) OR "
            "(transaction_type IN ('XLC_REV', 'PCH_RESTORE') AND inverse_of_id IS NOT NULL AND original_change_transaction_id IS NULL AND adjustment_of_id IS NULL) OR "
            "(transaction_type = 'ADJ' AND adjustment_of_id IS NOT NULL AND inverse_of_id IS NULL AND original_change_transaction_id IS NULL)",
            name="ck_rewrite_lifecycle_owner"),
        sa.UniqueConstraint("cancellation_id", "original_change_transaction_id", name="uq_rewrite_cancellation_change_void"),
    )
    op.create_index("ix_policy_rewrite_lifecycle_transactions_quote_id", "policy_rewrite_lifecycle_transactions", ["quote_id"])
    op.create_index("ix_policy_rewrite_lifecycle_transactions_cancellation_id", "policy_rewrite_lifecycle_transactions", ["cancellation_id"])
    op.create_index("uq_rewrite_cancellation_transaction", "policy_rewrite_lifecycle_transactions",
                    ["cancellation_id", "transaction_type"], unique=True,
                    postgresql_where=sa.text("transaction_type IN ('XLC', 'XLC_REV')"))


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM policy_rewrite_cancellations)")):
        raise RuntimeError("Cannot downgrade while cancellation history exists.")
    op.drop_table("policy_rewrite_lifecycle_transactions")
    op.drop_table("policy_rewrite_cancellations")
