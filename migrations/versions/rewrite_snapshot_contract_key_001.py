"""Rename the line contract key inside saved rewrite snapshots.

rewrite_contract_data_001 renamed the quote column, but review/issue revisions,
changes, cancellations and renewal baselines still embed it as ``auto_contract``.
"""

import sqlalchemy as sa
from alembic import op


revision = "rewrite_snapshot_contract_key_001"
down_revision = "rewrite_renewal_pipeline_001"
branch_labels = None
depends_on = None

SNAPSHOT_COLUMNS = (
    ("policy_rewrite_revisions", "contract_snapshot"),
    ("policy_rewrite_changes", "contract_snapshot"),
    ("policy_rewrite_cancellations", "contract_snapshot"),
    ("policy_rewrite_quotes", "renewal_source_snapshot"),
)


def _rename_key(old, new):
    for table, column in SNAPSHOT_COLUMNS:
        op.execute(
            f"""
            UPDATE {table}
            SET {column} = (
                ({column}::jsonb - '{old}')
                || jsonb_build_object('{new}', {column}::jsonb -> '{old}')
            )::json
            WHERE {column} IS NOT NULL
              AND jsonb_typeof({column}::jsonb) = 'object'
              AND {column}::jsonb ? '{old}'
              AND NOT {column}::jsonb ? '{new}'
            """
        )


def upgrade():
    # This revision name exceeds Alembic's default VARCHAR(32).
    op.alter_column(
        "alembic_version", "version_num",
        existing_type=sa.String(length=32), type_=sa.String(length=64),
        existing_nullable=False,
    )
    _rename_key("auto_contract", "contract_data")


def downgrade():
    _rename_key("contract_data", "auto_contract")
