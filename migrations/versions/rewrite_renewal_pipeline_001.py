"""Add rewrite-owned renewal pipeline status."""

from alembic import op
import sqlalchemy as sa


revision = "rewrite_renewal_pipeline_001"
down_revision = "rewrite_contract_data_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "policy_rewrite_quotes",
        sa.Column("renewal_status", sa.String(length=16), server_default="pending", nullable=False),
    )
    op.create_check_constraint(
        "ck_policy_rewrite_quotes_renewal_status",
        "policy_rewrite_quotes",
        "renewal_status IN ('pending', 'contacted', 'quoted', 'renewed', 'lost', 'non_renewed')",
    )


def downgrade():
    if op.get_bind().scalar(sa.text(
        "SELECT EXISTS (SELECT 1 FROM policy_rewrite_quotes WHERE renewal_status <> 'pending')"
    )):
        raise RuntimeError("Cannot downgrade while rewrite renewal pipeline statuses exist.")
    op.drop_constraint(
        "ck_policy_rewrite_quotes_renewal_status",
        "policy_rewrite_quotes",
        type_="check",
    )
    op.drop_column("policy_rewrite_quotes", "renewal_status")
