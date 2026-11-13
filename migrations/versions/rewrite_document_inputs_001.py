"""Remember explicitly blank document fields; existing templates remain unchanged."""

import sqlalchemy as sa
from alembic import op


revision = "rewrite_document_inputs_001"
down_revision = "rewrite_document_selection_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "policy_rewrite_document_templates",
        sa.Column("blank_fields", sa.JSON(), nullable=False, server_default="[]"),
    )


def downgrade():
    op.drop_column("policy_rewrite_document_templates", "blank_fields")
