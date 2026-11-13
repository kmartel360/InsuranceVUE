"""Add an explicit print context without changing existing template mappings."""

import sqlalchemy as sa
from alembic import op


revision = "rewrite_document_selection_001"
down_revision = "rewrite_document_sources_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "policy_rewrite_document_templates",
        sa.Column("selection_type", sa.String(16), nullable=False, server_default="policy"),
    )
    op.create_check_constraint(
        "ck_rewrite_document_template_selection", "policy_rewrite_document_templates",
        "selection_type IN ('policy', 'vehicle', 'location')",
    )


def downgrade():
    op.drop_constraint("ck_rewrite_document_template_selection", "policy_rewrite_document_templates", type_="check")
    op.drop_column("policy_rewrite_document_templates", "selection_type")
