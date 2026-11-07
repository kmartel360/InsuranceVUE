"""Permit renewal-date agreement selection without an insurer-issued timestamp."""
from alembic import op
import sqlalchemy as sa

revision = "rewrite_renewal_date_basis_001"
down_revision = "rewrite_change_withdrawal_001"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("ck_rewrite_renewal_context", "policy_rewrite_quotes", type_="check")
    op.create_check_constraint("ck_rewrite_renewal_context", "policy_rewrite_quotes",
        "(renewal_of_id IS NULL AND insurer_issued_at IS NULL AND renewal_source_snapshot IS NULL) OR "
        "(renewal_of_id IS NOT NULL AND renewal_source_snapshot IS NOT NULL)")


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM policy_rewrite_quotes WHERE renewal_of_id IS NOT NULL AND insurer_issued_at IS NULL)")):
        raise RuntimeError("Renewals without insurer issuance timestamps require explicit handling before downgrade; no dates will be invented.")
    op.drop_constraint("ck_rewrite_renewal_context", "policy_rewrite_quotes", type_="check")
    op.create_check_constraint("ck_rewrite_renewal_context", "policy_rewrite_quotes",
        "(renewal_of_id IS NULL AND insurer_issued_at IS NULL AND renewal_source_snapshot IS NULL) OR "
        "(renewal_of_id IS NOT NULL AND insurer_issued_at IS NOT NULL AND renewal_source_snapshot IS NOT NULL)")