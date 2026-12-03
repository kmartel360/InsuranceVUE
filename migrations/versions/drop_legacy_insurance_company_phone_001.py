"""Backfill and drop legacy single-string phone column from insurance_company."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "drop_legacy_insurance_company_phone_001"
down_revision = "drop_legacy_prospect_account_columns_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        sa.text(
            """
            UPDATE insurance_company
            SET phones = json_build_array(
                json_build_object('type', 'office', 'number', btrim(phone))
            )
            WHERE phone IS NOT NULL
              AND btrim(phone) <> ''
              AND (phones IS NULL OR json_array_length(phones) = 0)
            """
        )
    )
    op.drop_column("insurance_company", "phone")


def downgrade() -> None:
    op.add_column("insurance_company", sa.Column("phone", sa.String(length=32), nullable=True))
    op.execute(
        sa.text(
            """
            UPDATE insurance_company
            SET phone = left(phones->0->>'number', 32)
            WHERE phones IS NOT NULL
              AND json_array_length(phones) > 0
              AND phones->0->>'number' IS NOT NULL
            """
        )
    )
