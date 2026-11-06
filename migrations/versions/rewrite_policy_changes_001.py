"""Sequential rewrite policy changes and independently tracked financials."""

from alembic import op
import sqlalchemy as sa

revision = "rewrite_policy_changes_001"
down_revision = "test_account_reset_001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "policy_rewrite_changes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("quote_id", sa.Integer(), sa.ForeignKey("policy_rewrite_quotes.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("source_change_id", sa.Integer(), sa.ForeignKey("policy_rewrite_changes.id", ondelete="RESTRICT")),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("premium", sa.Numeric(12, 2)),
        sa.Column("notes", sa.Text()),
        sa.Column("contract_snapshot", sa.JSON(), nullable=False),
        sa.Column("created_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True)),
        sa.Column("bound_at", sa.DateTime(timezone=True)),
        sa.Column("reversed_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("status IN ('draft', 'issued', 'reversed')", name="ck_rewrite_change_status"),
    )
    op.create_index("ix_policy_rewrite_changes_quote_id", "policy_rewrite_changes", ["quote_id"])
    op.add_column("policy_rewrite_revisions", sa.Column("change_id", sa.Integer()))
    op.create_foreign_key("fk_rewrite_revision_change", "policy_rewrite_revisions", "policy_rewrite_changes", ["change_id"], ["id"], ondelete="RESTRICT")
    op.create_index("ix_policy_rewrite_revisions_change_id", "policy_rewrite_revisions", ["change_id"])
    op.drop_constraint("uq_policy_rewrite_revision_version_type", "policy_rewrite_revisions", type_="unique")
    op.create_index("uq_policy_rewrite_revision_version_type", "policy_rewrite_revisions", ["quote_id", "quote_version", "revision_type"], unique=True, postgresql_where=sa.text("change_id IS NULL"))
    op.create_index("uq_rewrite_change_revision", "policy_rewrite_revisions", ["change_id", "quote_version", "revision_type"], unique=True, postgresql_where=sa.text("change_id IS NOT NULL"))
    op.drop_constraint("ck_policy_rewrite_revisions_type", "policy_rewrite_revisions", type_="check")
    op.create_check_constraint("ck_policy_rewrite_revisions_type", "policy_rewrite_revisions", "revision_type IN ('review', 'issue', 'change_review', 'change_issue')")
    op.add_column("policy_rewrite_transactions", sa.Column("change_id", sa.Integer()))
    op.add_column("policy_rewrite_transactions", sa.Column("reversal_of_id", sa.Integer()))
    op.create_foreign_key("fk_rewrite_transaction_change", "policy_rewrite_transactions", "policy_rewrite_changes", ["change_id"], ["id"], ondelete="RESTRICT")
    op.create_foreign_key("fk_rewrite_transaction_reversal", "policy_rewrite_transactions", "policy_rewrite_transactions", ["reversal_of_id"], ["id"], ondelete="RESTRICT")
    op.create_index("ix_policy_rewrite_transactions_change_id", "policy_rewrite_transactions", ["change_id"])
    # The original migration used an unnamed single-quote unique constraint.
    constraints = sa.inspect(op.get_bind()).get_unique_constraints("policy_rewrite_transactions")
    for constraint in constraints:
        if constraint["column_names"] == ["quote_id"]:
            op.drop_constraint(constraint["name"], "policy_rewrite_transactions", type_="unique")
    op.create_unique_constraint("uq_rewrite_transaction_reversal", "policy_rewrite_transactions", ["reversal_of_id"])
    op.create_index("uq_rewrite_transaction_nbs", "policy_rewrite_transactions", ["quote_id"], unique=True, postgresql_where=sa.text("transaction_type = 'NBS'"))
    op.create_index("uq_rewrite_transaction_change", "policy_rewrite_transactions", ["change_id", "transaction_type"], unique=True, postgresql_where=sa.text("change_id IS NOT NULL"))
    op.alter_column("policy_rewrite_transactions", "premium", nullable=True, existing_type=sa.Numeric(12, 2))
    for name in ("type", "premium_nonnegative"):
        op.drop_constraint(f"ck_policy_rewrite_transactions_{name}", "policy_rewrite_transactions", type_="check")
    op.drop_constraint("ck_policy_rewrite_transaction_financial_readiness", "policy_rewrite_transactions", type_="check")
    op.create_check_constraint("ck_policy_rewrite_transactions_type", "policy_rewrite_transactions", "transaction_type IN ('NBS', 'PCH', 'PCH_REV')")
    op.create_check_constraint("ck_policy_rewrite_transactions_premium_nonnegative", "policy_rewrite_transactions", "(transaction_type = 'NBS' AND premium IS NOT NULL AND premium >= 0) OR transaction_type != 'NBS'")
    op.create_check_constraint("ck_rewrite_transaction_owner", "policy_rewrite_transactions", "(transaction_type = 'NBS' AND change_id IS NULL AND reversal_of_id IS NULL) OR (transaction_type = 'PCH' AND change_id IS NOT NULL AND reversal_of_id IS NULL) OR (transaction_type = 'PCH_REV' AND change_id IS NOT NULL AND reversal_of_id IS NOT NULL)")
    op.create_check_constraint("ck_policy_rewrite_transaction_financial_readiness", "policy_rewrite_transactions", "(status = 'pending' AND statement_month IS NULL AND gross_commission IS NULL AND brokerage_amount IS NULL AND branch_amount IS NULL AND agent_amount IS NULL) OR (status = 'confirmed' AND premium IS NOT NULL AND statement_month IS NOT NULL AND gross_commission IS NOT NULL AND brokerage_amount IS NOT NULL AND branch_amount IS NOT NULL AND agent_amount IS NOT NULL)")


def downgrade():
    connection = op.get_bind()
    if connection.scalar(sa.text("SELECT EXISTS (SELECT 1 FROM policy_rewrite_changes)")):
        raise RuntimeError("Cannot downgrade while policy change history exists.")
    for name in ("ck_rewrite_transaction_owner", "ck_policy_rewrite_transaction_financial_readiness", "ck_policy_rewrite_transactions_type", "ck_policy_rewrite_transactions_premium_nonnegative"):
        op.drop_constraint(name, "policy_rewrite_transactions", type_="check")
    op.create_check_constraint("ck_policy_rewrite_transactions_type", "policy_rewrite_transactions", "transaction_type = 'NBS'")
    op.create_check_constraint("ck_policy_rewrite_transactions_premium_nonnegative", "policy_rewrite_transactions", "premium >= 0")
    op.create_check_constraint("ck_policy_rewrite_transaction_financial_readiness", "policy_rewrite_transactions", "(status = 'pending' AND statement_month IS NULL AND gross_commission IS NULL AND brokerage_amount IS NULL AND branch_amount IS NULL AND agent_amount IS NULL) OR (status = 'confirmed' AND statement_month IS NOT NULL AND gross_commission IS NOT NULL AND brokerage_amount IS NOT NULL AND branch_amount IS NOT NULL AND agent_amount IS NOT NULL)")
    op.alter_column("policy_rewrite_transactions", "premium", nullable=False, existing_type=sa.Numeric(12, 2))
    op.drop_index("uq_rewrite_transaction_nbs", "policy_rewrite_transactions")
    op.drop_index("uq_rewrite_transaction_change", "policy_rewrite_transactions")
    op.create_unique_constraint("policy_rewrite_transactions_quote_id_key", "policy_rewrite_transactions", ["quote_id"])
    op.drop_constraint("uq_rewrite_transaction_reversal", "policy_rewrite_transactions", type_="unique")
    op.drop_constraint("fk_rewrite_transaction_reversal", "policy_rewrite_transactions", type_="foreignkey")
    op.drop_constraint("fk_rewrite_transaction_change", "policy_rewrite_transactions", type_="foreignkey")
    op.drop_index("ix_policy_rewrite_transactions_change_id", "policy_rewrite_transactions")
    op.drop_column("policy_rewrite_transactions", "reversal_of_id")
    op.drop_column("policy_rewrite_transactions", "change_id")
    op.drop_constraint("ck_policy_rewrite_revisions_type", "policy_rewrite_revisions", type_="check")
    op.create_check_constraint("ck_policy_rewrite_revisions_type", "policy_rewrite_revisions", "revision_type IN ('review', 'issue')")
    op.drop_constraint("fk_rewrite_revision_change", "policy_rewrite_revisions", type_="foreignkey")
    op.drop_index("uq_policy_rewrite_revision_version_type", "policy_rewrite_revisions")
    op.drop_index("uq_rewrite_change_revision", "policy_rewrite_revisions")
    op.create_unique_constraint("uq_policy_rewrite_revision_version_type", "policy_rewrite_revisions", ["quote_id", "quote_version", "revision_type"])
    op.drop_index("ix_policy_rewrite_revisions_change_id", "policy_rewrite_revisions")
    op.drop_column("policy_rewrite_revisions", "change_id")
    op.drop_table("policy_rewrite_changes")
