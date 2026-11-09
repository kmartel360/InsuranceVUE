"""Add rewrite-only document templates and revision links for generated documents."""

import sqlalchemy as sa
from alembic import op


revision = "rewrite_document_templates_001"
down_revision = "scrub_generation_log_inputs_001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "policy_rewrite_document_templates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("purpose", sa.String(length=50), nullable=False),
        sa.Column("contract_type", sa.String(length=32), nullable=True),
        sa.Column(
            "line_of_business_id",
            sa.Integer(),
            sa.ForeignKey("policy_type.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "document_category_id",
            sa.Integer(),
            sa.ForeignKey("document_categories.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_filename", sa.String(length=255), nullable=False, unique=True),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("file_type", sa.String(length=20), nullable=False),
        sa.Column("field_mappings", sa.JSON(), nullable=False),
        sa.Column("input_fields", sa.JSON(), nullable=False),
        sa.Column("is_builtin", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column(
            "replaces_template_id",
            sa.Integer(),
            sa.ForeignKey("policy_rewrite_document_templates.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("uploaded_by", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "file_type IN ('docx', 'pdf_form')",
            name="ck_policy_rewrite_document_templates_file_type",
        ),
    )
    op.create_index(
        "ix_policy_rewrite_document_templates_name",
        "policy_rewrite_document_templates",
        ["name"],
    )
    op.create_index(
        "ix_policy_rewrite_document_templates_purpose",
        "policy_rewrite_document_templates",
        ["purpose"],
    )
    op.create_index(
        "ix_policy_rewrite_document_templates_contract_type",
        "policy_rewrite_document_templates",
        ["contract_type"],
    )
    op.create_index(
        "ix_policy_rewrite_document_templates_line_of_business_id",
        "policy_rewrite_document_templates",
        ["line_of_business_id"],
    )
    op.create_index(
        "ix_policy_rewrite_document_templates_document_category_id",
        "policy_rewrite_document_templates",
        ["document_category_id"],
    )
    op.create_index(
        "ix_policy_rewrite_document_templates_replaces_template_id",
        "policy_rewrite_document_templates",
        ["replaces_template_id"],
    )
    op.create_index(
        "ix_policy_rewrite_document_templates_is_active",
        "policy_rewrite_document_templates",
        ["is_active"],
    )
    op.create_index(
        "uq_policy_rewrite_document_templates_active_replacement",
        "policy_rewrite_document_templates",
        ["replaces_template_id"],
        unique=True,
        postgresql_where=sa.text("is_active IS TRUE AND replaces_template_id IS NOT NULL"),
        sqlite_where=sa.text("is_active = 1 AND replaces_template_id IS NOT NULL"),
    )

    op.add_column(
        "documents",
        sa.Column(
            "policy_rewrite_quote_id",
            sa.Integer(),
            sa.ForeignKey("policy_rewrite_quotes.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "documents",
        sa.Column(
            "policy_rewrite_revision_id",
            sa.Integer(),
            sa.ForeignKey("policy_rewrite_revisions.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "documents",
        sa.Column(
            "policy_rewrite_cancellation_id",
            sa.Integer(),
            sa.ForeignKey("policy_rewrite_cancellations.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "documents",
        sa.Column(
            "policy_rewrite_document_template_id",
            sa.Integer(),
            sa.ForeignKey("policy_rewrite_document_templates.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_documents_policy_rewrite_quote_id", "documents", ["policy_rewrite_quote_id"])
    op.create_index(
        "ix_documents_policy_rewrite_revision_id",
        "documents",
        ["policy_rewrite_revision_id"],
    )
    op.create_index(
        "ix_documents_policy_rewrite_cancellation_id",
        "documents",
        ["policy_rewrite_cancellation_id"],
    )
    op.create_index(
        "ix_documents_policy_rewrite_document_template_id",
        "documents",
        ["policy_rewrite_document_template_id"],
    )


def downgrade():
    op.drop_index("ix_documents_policy_rewrite_document_template_id", table_name="documents")
    op.drop_index("ix_documents_policy_rewrite_cancellation_id", table_name="documents")
    op.drop_index("ix_documents_policy_rewrite_revision_id", table_name="documents")
    op.drop_index("ix_documents_policy_rewrite_quote_id", table_name="documents")
    op.drop_column("documents", "policy_rewrite_document_template_id")
    op.drop_column("documents", "policy_rewrite_cancellation_id")
    op.drop_column("documents", "policy_rewrite_revision_id")
    op.drop_column("documents", "policy_rewrite_quote_id")
    op.drop_index(
        "uq_policy_rewrite_document_templates_active_replacement",
        table_name="policy_rewrite_document_templates",
    )
    op.drop_index("ix_policy_rewrite_document_templates_is_active", table_name="policy_rewrite_document_templates")
    op.drop_index(
        "ix_policy_rewrite_document_templates_replaces_template_id",
        table_name="policy_rewrite_document_templates",
    )
    op.drop_index(
        "ix_policy_rewrite_document_templates_document_category_id",
        table_name="policy_rewrite_document_templates",
    )
    op.drop_index(
        "ix_policy_rewrite_document_templates_line_of_business_id",
        table_name="policy_rewrite_document_templates",
    )
    op.drop_index(
        "ix_policy_rewrite_document_templates_contract_type",
        table_name="policy_rewrite_document_templates",
    )
    op.drop_index("ix_policy_rewrite_document_templates_purpose", table_name="policy_rewrite_document_templates")
    op.drop_index("ix_policy_rewrite_document_templates_name", table_name="policy_rewrite_document_templates")
    op.drop_table("policy_rewrite_document_templates")
