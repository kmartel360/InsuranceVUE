"""Remove unused policy billing configuration without changing financial history."""

from alembic import op
import sqlalchemy as sa

revision = "remove_policy_billing_type_001"
down_revision = "auto_business_km_001"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint(
        "ck_policy_rewrite_quotes_billing_type",
        "policy_rewrite_quotes",
        type_="check",
    )
    op.drop_column("policy_rewrite_quotes", "billing_type")
    op.drop_column("policy_term", "billing_type")


def downgrade():
    for table in ("policy_term", "policy_rewrite_quotes"):
        op.add_column(
            table,
            sa.Column(
                "billing_type", sa.String(length=20),
                nullable=False, server_default="company_bill",
            ),
        )
    op.create_check_constraint(
        "ck_policy_rewrite_quotes_billing_type",
        "policy_rewrite_quotes",
        "billing_type IN ('company_bill', 'agency_bill')",
    )
