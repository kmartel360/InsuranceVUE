"""Drop retired post-migration Account.policy_rewrite_enabled pilot column."""

from alembic import op
import sqlalchemy as sa


revision = "drop_policy_rewrite_rollout_001"
down_revision = "drop_legacy_insurance_company_phone_001"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_column("account", "policy_rewrite_enabled")


def downgrade():
    op.add_column(
        "account",
        sa.Column(
            "policy_rewrite_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

