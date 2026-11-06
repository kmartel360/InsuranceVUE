"""Add explicitly marked test Accounts and durable reset cleanup receipts."""

from datetime import datetime
from alembic import op
import sqlalchemy as sa

revision = "test_account_reset_001"
down_revision = "remove_policy_billing_type_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("account", sa.Column(
        "is_test_data", sa.Boolean(), nullable=False, server_default=sa.false(),
    ))
    op.create_table(
        "test_account_resets",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("customer_code", sa.String(6), nullable=False),
        sa.Column("file_manifest", sa.JSON(), nullable=False),
        sa.Column("completed_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_test_account_resets_customer_code", "test_account_resets", ["customer_code"])
    settings = sa.table("system_settings",
        sa.column("key"), sa.column("value"), sa.column("value_type"), sa.column("category"),
        sa.column("description"), sa.column("is_editable", sa.Boolean()),
        sa.column("created_at", sa.DateTime()), sa.column("updated_at", sa.DateTime()),
    )
    op.bulk_insert(settings, [{
        "key": "testing.account_reset_enabled", "value": "false", "value_type": "bool",
        "category": "system", "is_editable": True,
        "description": "DANGER: allow administrators to permanently reset explicitly marked fake test Accounts, including issued policies and owned files. Keep disabled outside testing.",
        "created_at": datetime.utcnow(), "updated_at": datetime.utcnow(),
    }])


def downgrade():
    op.execute(sa.text("DELETE FROM system_settings WHERE key = 'testing.account_reset_enabled'"))
    op.drop_index("ix_test_account_resets_customer_code", table_name="test_account_resets")
    op.drop_table("test_account_resets")
    op.drop_column("account", "is_test_data")
