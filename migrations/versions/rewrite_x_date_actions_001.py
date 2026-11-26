"""Track prospect X-date next-year deferral and dismissal without altering quote dates."""

import sqlalchemy as sa
from alembic import op


revision = "rewrite_x_date_actions_001"
down_revision = "rewrite_reconciliation_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "policy_rewrite_quotes",
        sa.Column("x_date_follow_up_date", sa.Date(), nullable=True),
    )
    op.add_column(
        "policy_rewrite_quotes",
        sa.Column("x_date_dismissed_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade():
    op.drop_column("policy_rewrite_quotes", "x_date_dismissed_at")
    op.drop_column("policy_rewrite_quotes", "x_date_follow_up_date")
