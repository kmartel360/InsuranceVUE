"""Add secondary indexes on audit_logs for timestamp, entity lookup, and operator filtering."""

from alembic import op

revision = "audit_logs_indexes_001"
down_revision = "auto_carrier_offerings_001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index("ix_audit_logs_timestamp", "audit_logs", ["timestamp"], unique=False)
    op.create_index(
        "ix_audit_logs_entity_type_entity_id",
        "audit_logs",
        ["entity_type", "entity_id"],
        unique=False,
    )
    op.create_index("ix_audit_logs_operator", "audit_logs", ["operator"], unique=False)


def downgrade():
    op.drop_index("ix_audit_logs_operator", table_name="audit_logs")
    op.drop_index("ix_audit_logs_entity_type_entity_id", table_name="audit_logs")
    op.drop_index("ix_audit_logs_timestamp", table_name="audit_logs")
