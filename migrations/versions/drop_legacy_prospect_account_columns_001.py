"""Drop retired legacy prospect columns (prospect_stage, converted_from_prospect_id) from account."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "drop_legacy_prospect_account_columns_001"
down_revision = "email_intake_and_search_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("account", "converted_from_prospect_id")
    op.drop_column("account", "prospect_stage")


def downgrade() -> None:
    op.add_column("account", sa.Column("prospect_stage", sa.String(length=64), nullable=True))
    op.add_column("account", sa.Column("converted_from_prospect_id", sa.Integer(), nullable=True))
