"""Rename the rewrite contract payload to a line-neutral field."""

from alembic import op
import sqlalchemy as sa


revision = "rewrite_contract_data_001"
down_revision = "rewrite_quote_withdrawal_001"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column(
        "policy_rewrite_quotes",
        "auto_contract",
        new_column_name="contract_data",
        existing_type=sa.JSON(),
        existing_nullable=False,
    )


def downgrade():
    op.alter_column(
        "policy_rewrite_quotes",
        "contract_data",
        new_column_name="auto_contract",
        existing_type=sa.JSON(),
        existing_nullable=False,
    )