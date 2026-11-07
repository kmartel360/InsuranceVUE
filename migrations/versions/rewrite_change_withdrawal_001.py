"""Allow retaining withdrawn rewrite change drafts."""

from alembic import op
import sqlalchemy as sa

revision = "rewrite_change_withdrawal_001"
down_revision = "rewrite_renewal_cancel_001"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("ck_rewrite_change_status", "policy_rewrite_changes", type_="check")
    op.create_check_constraint(
        "ck_rewrite_change_status", "policy_rewrite_changes",
        "status IN ('draft', 'issued', 'reversed', 'withdrawn')",
    )


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM policy_rewrite_changes WHERE status = 'withdrawn')")):
        raise RuntimeError("Withdrawn drafts must be resolved explicitly before downgrading; they will not be reactivated automatically.")
    op.drop_constraint("ck_rewrite_change_status", "policy_rewrite_changes", type_="check")
    op.create_check_constraint(
        "ck_rewrite_change_status", "policy_rewrite_changes",
        "status IN ('draft', 'issued', 'reversed')",
    )