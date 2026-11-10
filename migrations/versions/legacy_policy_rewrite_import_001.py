"""Track legacy policy provenance on imported rewrite records."""

from alembic import op
import sqlalchemy as sa


revision = "legacy_policy_rewrite_import_001"
down_revision = "rewrite_document_templates_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "policy_rewrite_quotes",
        sa.Column("legacy_policy_term_id", sa.Integer(), nullable=True),
    )
    op.create_unique_constraint(
        "uq_policy_rewrite_quotes_legacy_policy_term",
        "policy_rewrite_quotes",
        ["legacy_policy_term_id"],
    )
    op.add_column(
        "policy_rewrite_quotes",
        sa.Column("import_source", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "policy_rewrite_quotes",
        sa.Column(
            "opening_premium_unrecorded",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "policy_rewrite_quotes",
        sa.Column(
            "assets_unrecorded",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "policy_rewrite_quotes",
        sa.Column(
            "is_historical_stub",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.create_check_constraint(
        "ck_policy_rewrite_quotes_import_source",
        "policy_rewrite_quotes",
        "import_source IS NULL OR import_source = 'legacy_import'",
    )

    for table in (
        "policy_rewrite_transactions",
        "policy_rewrite_lifecycle_transactions",
        "policy_rewrite_changes",
    ):
        op.add_column(
            table,
            sa.Column("legacy_transaction_id", sa.Integer(), nullable=True),
        )
        op.create_unique_constraint(
            f"uq_{table}_legacy_transaction",
            table,
            ["legacy_transaction_id"],
        )

    op.alter_column(
        "policy_rewrite_quotes",
        "brokerage_branch_agreement_id",
        existing_type=sa.Integer(),
        nullable=True,
    )
    op.alter_column(
        "policy_rewrite_quotes",
        "user_commission_agreement_id",
        existing_type=sa.Integer(),
        nullable=True,
    )


def downgrade():
    bind = op.get_bind()
    if bind.scalar(sa.text(
        "SELECT EXISTS (SELECT 1 FROM policy_rewrite_quotes WHERE import_source IS NOT NULL)"
    )):
        raise RuntimeError("Cannot downgrade while legacy-imported rewrite terms exist.")
    for table in (
        "policy_rewrite_transactions",
        "policy_rewrite_lifecycle_transactions",
        "policy_rewrite_changes",
    ):
        if bind.scalar(sa.text(
            f"SELECT EXISTS (SELECT 1 FROM {table} WHERE legacy_transaction_id IS NOT NULL)"
        )):
            raise RuntimeError(f"Cannot downgrade while {table} contains imported transactions.")

    op.alter_column(
        "policy_rewrite_quotes",
        "user_commission_agreement_id",
        existing_type=sa.Integer(),
        nullable=False,
    )
    op.alter_column(
        "policy_rewrite_quotes",
        "brokerage_branch_agreement_id",
        existing_type=sa.Integer(),
        nullable=False,
    )
    for table in (
        "policy_rewrite_transactions",
        "policy_rewrite_lifecycle_transactions",
        "policy_rewrite_changes",
    ):
        op.drop_constraint(f"uq_{table}_legacy_transaction", table, type_="unique")
        op.drop_column(table, "legacy_transaction_id")
    op.drop_constraint(
        "ck_policy_rewrite_quotes_import_source",
        "policy_rewrite_quotes",
        type_="check",
    )
    for column in ("is_historical_stub", "assets_unrecorded", "opening_premium_unrecorded", "import_source"):
        op.drop_column("policy_rewrite_quotes", column)
    op.drop_constraint(
        "uq_policy_rewrite_quotes_legacy_policy_term",
        "policy_rewrite_quotes",
        type_="unique",
    )
    op.drop_column("policy_rewrite_quotes", "legacy_policy_term_id")
