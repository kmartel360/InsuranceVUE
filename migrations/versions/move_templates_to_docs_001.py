"""Move document template storage paths from instance/document_templates(/policy_rewrite) to docs/document_templates."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "move_templates_to_docs_001"
down_revision = "refresh_token_metadata_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    # Update system setting default if still pointing at legacy instance/document_templates
    conn.execute(
        sa.text(
            """
            UPDATE system_settings
            SET value = 'docs/document_templates'
            WHERE key = 'documents.template_storage_path'
              AND value IN ('instance/document_templates', '/app/instance/document_templates')
            """
        )
    )

    # Flatten instance/document_templates(/policy_rewrite)/... and docs/document_templates/policy_rewrite/...
    # directly into docs/document_templates/... (app code retains fallback to old paths until host files move)
    conn.execute(
        sa.text(
            """
            UPDATE policy_rewrite_document_templates
            SET file_path = regexp_replace(
                file_path,
                '^(instance|docs)/document_templates/(policy_rewrite/)?',
                'docs/document_templates/'
            )
            WHERE file_path ~ '^(instance|docs)/document_templates/(policy_rewrite/)?'
            """
        )
    )


def downgrade() -> None:
    conn = op.get_bind()

    conn.execute(
        sa.text(
            """
            UPDATE system_settings
            SET value = 'instance/document_templates'
            WHERE key = 'documents.template_storage_path'
              AND value = 'docs/document_templates'
            """
        )
    )

    conn.execute(
        sa.text(
            """
            UPDATE policy_rewrite_document_templates
            SET file_path = regexp_replace(
                file_path,
                '^docs/document_templates/',
                'instance/document_templates/policy_rewrite/'
            )
            WHERE file_path LIKE 'docs/document_templates/%'
            """
        )
    )
