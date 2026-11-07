"""Independent rewrite renewal terms and RWL opening transactions."""

from alembic import op
import sqlalchemy as sa

revision = "rewrite_renewal_001"
down_revision = "rewrite_cancellation_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("policy_rewrite_quotes", sa.Column("renewal_of_id", sa.Integer()))
    op.add_column("policy_rewrite_quotes", sa.Column("insurer_issued_at", sa.DateTime(timezone=True)))
    op.add_column("policy_rewrite_quotes", sa.Column("renewal_source_snapshot", sa.JSON()))
    op.create_foreign_key("fk_rewrite_renewal_predecessor", "policy_rewrite_quotes", "policy_rewrite_quotes",
                          ["renewal_of_id"], ["id"], ondelete="RESTRICT")
    op.create_index("ix_policy_rewrite_quotes_renewal_of_id", "policy_rewrite_quotes", ["renewal_of_id"])
    op.create_index("uq_rewrite_issued_renewal", "policy_rewrite_quotes", ["renewal_of_id"], unique=True,
                    postgresql_where=sa.text("status = 'issued' AND renewal_of_id IS NOT NULL"))
    op.create_check_constraint("ck_rewrite_renewal_context", "policy_rewrite_quotes",
        "(renewal_of_id IS NULL AND insurer_issued_at IS NULL AND renewal_source_snapshot IS NULL) OR "
        "(renewal_of_id IS NOT NULL AND insurer_issued_at IS NOT NULL AND renewal_source_snapshot IS NOT NULL)")
    op.drop_index("uq_policy_rewrite_quotes_issued_policy_number", "policy_rewrite_quotes")
    op.create_index("uq_policy_rewrite_quotes_issued_policy_number", "policy_rewrite_quotes",
                    ["insurance_company_id", "policy_number"], unique=True,
                    postgresql_where=sa.text("status = 'issued' AND policy_number IS NOT NULL AND renewal_of_id IS NULL"))
    for name in ("ck_policy_rewrite_transactions_type", "ck_policy_rewrite_transactions_premium_nonnegative",
                 "ck_rewrite_transaction_owner"):
        op.drop_constraint(name, "policy_rewrite_transactions", type_="check")
    op.create_check_constraint("ck_policy_rewrite_transactions_type", "policy_rewrite_transactions",
                               "transaction_type IN ('NBS', 'RWL', 'PCH', 'PCH_REV')")
    op.create_check_constraint("ck_policy_rewrite_transactions_premium_nonnegative", "policy_rewrite_transactions",
        "(transaction_type IN ('NBS', 'RWL') AND premium IS NOT NULL AND premium >= 0) OR transaction_type NOT IN ('NBS', 'RWL')")
    op.create_check_constraint("ck_rewrite_transaction_owner", "policy_rewrite_transactions",
        "(transaction_type IN ('NBS', 'RWL') AND change_id IS NULL AND reversal_of_id IS NULL) OR "
        "(transaction_type = 'PCH' AND change_id IS NOT NULL AND reversal_of_id IS NULL) OR "
        "(transaction_type = 'PCH_REV' AND change_id IS NOT NULL AND reversal_of_id IS NOT NULL)")
    op.drop_index("uq_rewrite_transaction_nbs", "policy_rewrite_transactions")
    op.create_index("uq_rewrite_transaction_nbs", "policy_rewrite_transactions", ["quote_id"], unique=True,
                    postgresql_where=sa.text("transaction_type IN ('NBS', 'RWL')"))


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM policy_rewrite_quotes WHERE renewal_of_id IS NOT NULL)")):
        raise RuntimeError("Cannot downgrade while renewal history exists.")
    for name in ("ck_policy_rewrite_transactions_type", "ck_policy_rewrite_transactions_premium_nonnegative",
                 "ck_rewrite_transaction_owner"):
        op.drop_constraint(name, "policy_rewrite_transactions", type_="check")
    op.create_check_constraint("ck_policy_rewrite_transactions_type", "policy_rewrite_transactions",
                               "transaction_type IN ('NBS', 'PCH', 'PCH_REV')")
    op.create_check_constraint("ck_policy_rewrite_transactions_premium_nonnegative", "policy_rewrite_transactions",
        "(transaction_type = 'NBS' AND premium IS NOT NULL AND premium >= 0) OR transaction_type != 'NBS'")
    op.create_check_constraint("ck_rewrite_transaction_owner", "policy_rewrite_transactions",
        "(transaction_type = 'NBS' AND change_id IS NULL AND reversal_of_id IS NULL) OR "
        "(transaction_type = 'PCH' AND change_id IS NOT NULL AND reversal_of_id IS NULL) OR "
        "(transaction_type = 'PCH_REV' AND change_id IS NOT NULL AND reversal_of_id IS NOT NULL)")
    op.drop_index("uq_rewrite_transaction_nbs", "policy_rewrite_transactions")
    op.create_index("uq_rewrite_transaction_nbs", "policy_rewrite_transactions", ["quote_id"], unique=True,
                    postgresql_where=sa.text("transaction_type = 'NBS'"))
    op.drop_index("uq_rewrite_issued_renewal", "policy_rewrite_quotes")
    op.drop_index("uq_policy_rewrite_quotes_issued_policy_number", "policy_rewrite_quotes")
    op.create_index("uq_policy_rewrite_quotes_issued_policy_number", "policy_rewrite_quotes",
                    ["insurance_company_id", "policy_number"], unique=True,
                    postgresql_where=sa.text("status = 'issued' AND policy_number IS NOT NULL"))
    op.drop_constraint("ck_rewrite_renewal_context", "policy_rewrite_quotes", type_="check")
    op.drop_constraint("fk_rewrite_renewal_predecessor", "policy_rewrite_quotes", type_="foreignkey")
    op.drop_index("ix_policy_rewrite_quotes_renewal_of_id", "policy_rewrite_quotes")
    for name in ("renewal_source_snapshot", "insurer_issued_at", "renewal_of_id"):
        op.drop_column("policy_rewrite_quotes", name)
