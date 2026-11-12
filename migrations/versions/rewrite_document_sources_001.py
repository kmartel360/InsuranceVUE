"""Pin rewrite document templates to explicit published form sources."""

import sqlalchemy as sa
from alembic import op


revision = "rewrite_document_sources_001"
down_revision = "coverage_builder_rewrite_004"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("policy_rewrite_document_templates", sa.Column("form_id", sa.Integer(), nullable=True))
    op.add_column("policy_rewrite_document_templates", sa.Column("form_version", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_rewrite_document_template_form_version",
        "policy_rewrite_document_templates",
        "coverage_builder_rewrite_form_versions",
        ["form_id", "form_version"],
        ["form_id", "number"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "ck_rewrite_document_template_form_scope",
        "policy_rewrite_document_templates",
        "(contract_type IS NOT NULL AND contract_type = 'form' AND form_id IS NOT NULL AND form_version IS NOT NULL) OR "
        "((contract_type IS NULL OR contract_type <> 'form') AND form_id IS NULL AND form_version IS NULL)",
    )


def downgrade():
    op.drop_constraint("ck_rewrite_document_template_form_scope", "policy_rewrite_document_templates", type_="check")
    op.drop_constraint("fk_rewrite_document_template_form_version", "policy_rewrite_document_templates", type_="foreignkey")
    op.drop_column("policy_rewrite_document_templates", "form_version")
    op.drop_column("policy_rewrite_document_templates", "form_id")
