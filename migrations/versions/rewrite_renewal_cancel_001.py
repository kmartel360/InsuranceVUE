"""Link explicit from-start renewal cancellations to their opening RWL."""

from alembic import op
import sqlalchemy as sa

revision = "rewrite_renewal_cancel_001"
down_revision = "rewrite_renewal_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("policy_rewrite_cancellations", sa.Column(
        "cancellation_type", sa.String(16), nullable=False, server_default="ordinary",
    ))
    op.create_check_constraint("ck_rewrite_cancellation_type", "policy_rewrite_cancellations",
                               "cancellation_type IN ('ordinary', 'renewal')")
    op.add_column("policy_rewrite_lifecycle_transactions", sa.Column("renewal_transaction_id", sa.Integer()))
    op.create_foreign_key("fk_rewrite_lifecycle_renewal", "policy_rewrite_lifecycle_transactions",
                          "policy_rewrite_transactions", ["renewal_transaction_id"], ["id"], ondelete="RESTRICT")
    op.create_check_constraint("ck_rewrite_lifecycle_renewal_link", "policy_rewrite_lifecycle_transactions",
                               "renewal_transaction_id IS NULL OR transaction_type = 'XLC'")


def downgrade():
    if op.get_bind().scalar(sa.text(
        "SELECT EXISTS (SELECT 1 FROM policy_rewrite_cancellations WHERE cancellation_type = 'renewal')"
    )):
        raise RuntimeError("Cannot downgrade while renewal cancellation history exists.")
    op.drop_constraint("ck_rewrite_lifecycle_renewal_link", "policy_rewrite_lifecycle_transactions", type_="check")
    op.drop_constraint("fk_rewrite_lifecycle_renewal", "policy_rewrite_lifecycle_transactions", type_="foreignkey")
    op.drop_column("policy_rewrite_lifecycle_transactions", "renewal_transaction_id")
    op.drop_constraint("ck_rewrite_cancellation_type", "policy_rewrite_cancellations", type_="check")
    op.drop_column("policy_rewrite_cancellations", "cancellation_type")
