"""Drop retired legacy_lines (11 tables) and billing_ledger plus their 3 unused FKs."""

from __future__ import annotations

from alembic import op

revision = "drop_legacy_lines_and_billing_ledger_001"
down_revision = "drop_commission_structures_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("statement_items", "ledger_entry_id")
    op.drop_column("policy_term", "auto_policy_id")
    op.drop_column("policy_term", "home_policy_id")

    op.drop_table("billing_ledger")

    op.drop_table("auto_vehicle_coverage")
    op.drop_table("auto_driver")
    op.drop_table("auto_vehicle")
    op.drop_table("auto_change_log")
    op.drop_table("auto_policy")

    op.drop_table("home_policy_details")
    op.drop_table("home_policy_change_log")
    op.drop_table("home_policy")

    op.drop_table("commercial_policy_coverage_location")
    op.drop_table("commercial_coverage_change_log")
    op.drop_table("commercial_policy_coverage")


def downgrade() -> None:
    raise NotImplementedError(
        "drop_legacy_lines_and_billing_ledger_001 is irreversible; restore from pg_dump backup."
    )
