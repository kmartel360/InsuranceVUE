"""Drop retired legacy document_templates and document_generation_log tables."""

from __future__ import annotations

from alembic import op

revision = "drop_legacy_document_templates_001"
down_revision = "drop_legacy_policies_and_coverage_builder_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("documents", "template_id")
    op.drop_table("document_generation_log")
    op.drop_table("document_templates")


def downgrade() -> None:
    raise NotImplementedError(
        "drop_legacy_document_templates_001 is irreversible; restore from pg_dump backup."
    )
