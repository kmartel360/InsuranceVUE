"""Add performance indexes for documents.document_category_id and rewrite document templates form scope.

Revision ID: policy_rewrite_doc_indexes_001
Revises: policy_rewrite_lifecycle_indexes_001
Create Date: 2026-12-03
"""

from alembic import op

revision = "policy_rewrite_doc_indexes_001"
down_revision = "policy_rewrite_lifecycle_indexes_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_documents_document_category_id",
        "documents",
        ["document_category_id"],
        unique=False,
    )
    op.create_index(
        "ix_policy_rewrite_document_templates_form_version",
        "policy_rewrite_document_templates",
        ["form_id", "form_version"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_policy_rewrite_document_templates_form_version",
        table_name="policy_rewrite_document_templates",
    )
    op.drop_index(
        "ix_documents_document_category_id",
        table_name="documents",
    )

