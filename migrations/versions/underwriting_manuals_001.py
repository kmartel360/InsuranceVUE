"""Add underwriting_manuals table for admin-managed insurer UW manual PDFs."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "underwriting_manuals_001"
down_revision = "policy_rewrite_certificates_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "underwriting_manuals",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("insurance_company_id", sa.Integer(), nullable=True),
        sa.Column("carrier_name", sa.String(length=128), nullable=False),
        sa.Column(
            "line_category",
            sa.String(length=32),
            nullable=False,
            server_default="personal_auto",
        ),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("edition", sa.String(length=64), nullable=True),
        sa.Column("effective_date", sa.Date(), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_filename", sa.String(length=255), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("uploaded_by", sa.String(length=128), nullable=True),
        sa.Column("last_indexed_at", sa.DateTime(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "line_category IN ('personal_auto', 'property', 'commercial_auto', 'commercial_property', 'other')",
            name="ck_underwriting_manuals_line_category",
        ),
        sa.ForeignKeyConstraint(
            ["insurance_company_id"],
            ["insurance_company.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("stored_filename"),
    )
    op.create_index(
        op.f("ix_underwriting_manuals_carrier_name"),
        "underwriting_manuals",
        ["carrier_name"],
        unique=False,
    )
    op.create_index(
        op.f("ix_underwriting_manuals_insurance_company_id"),
        "underwriting_manuals",
        ["insurance_company_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_underwriting_manuals_is_active"),
        "underwriting_manuals",
        ["is_active"],
        unique=False,
    )
    op.create_index(
        op.f("ix_underwriting_manuals_line_category"),
        "underwriting_manuals",
        ["line_category"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_underwriting_manuals_line_category"), table_name="underwriting_manuals")
    op.drop_index(op.f("ix_underwriting_manuals_is_active"), table_name="underwriting_manuals")
    op.drop_index(
        op.f("ix_underwriting_manuals_insurance_company_id"),
        table_name="underwriting_manuals",
    )
    op.drop_index(op.f("ix_underwriting_manuals_carrier_name"), table_name="underwriting_manuals")
    op.drop_table("underwriting_manuals")
