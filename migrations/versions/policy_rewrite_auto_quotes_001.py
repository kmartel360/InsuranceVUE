"""Add isolated storage for policy-rewrite Auto quotes and terms."""

from alembic import op
import sqlalchemy as sa


revision = "policy_rewrite_auto_quotes_001"
down_revision = "policy_rewrite_rollout_001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "policy_rewrite_quotes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("client_customer_code", sa.String(length=6), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="quote", nullable=False),
        sa.Column("policy_number", sa.String(length=64), nullable=True),
        sa.Column("insurance_company_id", sa.Integer(), nullable=False),
        sa.Column("line_of_business_id", sa.Integer(), nullable=False),
        sa.Column("commission_agreement_id", sa.Integer(), nullable=False),
        sa.Column("brokerage_branch_agreement_id", sa.Integer(), nullable=False),
        sa.Column("user_commission_agreement_id", sa.Integer(), nullable=False),
        sa.Column("brokerage_id", sa.Integer(), nullable=False),
        sa.Column("branch_id", sa.Integer(), nullable=False),
        sa.Column("writing_user_id", sa.Integer(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=False),
        sa.Column("premium", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("statement_month", sa.String(length=7), nullable=True),
        sa.Column(
            "billing_type",
            sa.String(length=20),
            server_default="company_bill",
            nullable=False,
        ),
        sa.Column("named_insureds", sa.JSON(), nullable=False),
        sa.Column("auto_contract", sa.JSON(), nullable=False),
        sa.Column("commission_basis", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("issued_at", sa.DateTime(), nullable=True),
        sa.Column("issued_by_user_id", sa.Integer(), nullable=True),
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("_version", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "status IN ('quote', 'issued')",
            name="ck_policy_rewrite_quotes_status",
        ),
        sa.CheckConstraint(
            "expiry_date > start_date",
            name="ck_policy_rewrite_quotes_dates",
        ),
        sa.CheckConstraint(
            "premium IS NULL OR premium >= 0",
            name="ck_policy_rewrite_quotes_premium_nonnegative",
        ),
        sa.CheckConstraint(
            "statement_month IS NULL OR statement_month ~ "
            "'^[0-9]{4}-(0[1-9]|1[0-2])$'",
            name="ck_policy_rewrite_quotes_statement_month",
        ),
        sa.CheckConstraint(
            "billing_type IN ('company_bill', 'agency_bill')",
            name="ck_policy_rewrite_quotes_billing_type",
        ),
        sa.ForeignKeyConstraint(
            ["client_customer_code"],
            ["account.customer_code"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(["insurance_company_id"], ["insurance_company.id"]),
        sa.ForeignKeyConstraint(["line_of_business_id"], ["policy_type.id"]),
        sa.ForeignKeyConstraint(
            ["commission_agreement_id"],
            ["commission_company_agreements.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["brokerage_branch_agreement_id"],
            ["brokerage_branch_agreements.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_commission_agreement_id"],
            ["user_commission_agreements.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["brokerage_id"], ["brokerages.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["branch_id"], ["branches.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["writing_user_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["issued_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_policy_rewrite_quotes_client_customer_code",
        "policy_rewrite_quotes",
        ["client_customer_code"],
    )
    op.create_index(
        "ix_policy_rewrite_quotes_start_date",
        "policy_rewrite_quotes",
        ["start_date"],
    )
    op.create_index(
        "uq_policy_rewrite_quotes_issued_policy_number",
        "policy_rewrite_quotes",
        ["insurance_company_id", "policy_number"],
        unique=True,
        postgresql_where=sa.text("status = 'issued' AND policy_number IS NOT NULL"),
    )

    op.create_table(
        "policy_rewrite_revisions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("quote_id", sa.Integer(), nullable=False),
        sa.Column("quote_version", sa.Integer(), nullable=False),
        sa.Column("revision_type", sa.String(length=16), nullable=False),
        sa.Column("contract_snapshot", sa.JSON(), nullable=False),
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "revision_type IN ('review', 'issue')",
            name="ck_policy_rewrite_revisions_type",
        ),
        sa.ForeignKeyConstraint(
            ["quote_id"], ["policy_rewrite_quotes.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "quote_id",
            "quote_version",
            "revision_type",
            name="uq_policy_rewrite_revision_version_type",
        ),
    )
    op.create_index(
        "ix_policy_rewrite_revisions_quote_id",
        "policy_rewrite_revisions",
        ["quote_id"],
    )

    op.create_table(
        "policy_rewrite_transactions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("quote_id", sa.Integer(), nullable=False),
        sa.Column("transaction_type", sa.String(length=8), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("premium", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("statement_month", sa.String(length=7), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("gross_commission", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("brokerage_amount", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("branch_amount", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("agent_amount", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("agreement_snapshot", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "transaction_type = 'NBS'",
            name="ck_policy_rewrite_transactions_type",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'confirmed')",
            name="ck_policy_rewrite_transactions_status",
        ),
        sa.CheckConstraint(
            "premium >= 0",
            name="ck_policy_rewrite_transactions_premium_nonnegative",
        ),
        sa.CheckConstraint(
            "statement_month IS NULL OR statement_month ~ "
            "'^[0-9]{4}-(0[1-9]|1[0-2])$'",
            name="ck_policy_rewrite_transactions_statement_month",
        ),
        sa.CheckConstraint(
            "(status = 'pending' AND statement_month IS NULL "
            "AND gross_commission IS NULL AND brokerage_amount IS NULL "
            "AND branch_amount IS NULL AND agent_amount IS NULL) OR "
            "(status = 'confirmed' AND statement_month IS NOT NULL "
            "AND gross_commission IS NOT NULL AND brokerage_amount IS NOT NULL "
            "AND branch_amount IS NOT NULL AND agent_amount IS NOT NULL)",
            name="ck_policy_rewrite_transaction_financial_readiness",
        ),
        sa.ForeignKeyConstraint(
            ["quote_id"], ["policy_rewrite_quotes.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("quote_id"),
    )


def downgrade():
    op.drop_table("policy_rewrite_transactions")
    op.drop_index(
        "ix_policy_rewrite_revisions_quote_id",
        table_name="policy_rewrite_revisions",
    )
    op.drop_table("policy_rewrite_revisions")
    op.drop_index(
        "ix_policy_rewrite_quotes_start_date",
        table_name="policy_rewrite_quotes",
    )
    op.drop_index(
        "ix_policy_rewrite_quotes_client_customer_code",
        table_name="policy_rewrite_quotes",
    )
    op.drop_index(
        "uq_policy_rewrite_quotes_issued_policy_number",
        table_name="policy_rewrite_quotes",
    )
    op.drop_table("policy_rewrite_quotes")
