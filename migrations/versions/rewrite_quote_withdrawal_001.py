"""Retain withdrawn rewrite quote and renewal drafts."""

from alembic import op
import sqlalchemy as sa

revision = "rewrite_quote_withdrawal_001"
down_revision = "rewrite_renewal_date_basis_001"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("ck_policy_rewrite_quotes_status", "policy_rewrite_quotes", type_="check")
    op.create_check_constraint(
        "ck_policy_rewrite_quotes_status", "policy_rewrite_quotes",
        "status IN ('quote', 'issued', 'withdrawn')",
    )


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM policy_rewrite_quotes WHERE status = 'withdrawn')")):
        raise RuntimeError("Withdrawn rewrite quotes must be explicitly resolved before downgrade; they will not be reactivated automatically.")
    op.drop_constraint("ck_policy_rewrite_quotes_status", "policy_rewrite_quotes", type_="check")
    op.create_check_constraint(
        "ck_policy_rewrite_quotes_status", "policy_rewrite_quotes",
        "status IN ('quote', 'issued')",
    )