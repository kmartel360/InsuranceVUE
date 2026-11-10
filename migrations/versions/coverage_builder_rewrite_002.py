"""Create isolated Coverage Builder Rewrite page draft and version tables."""

import sqlalchemy as sa
from alembic import op


revision = "coverage_builder_rewrite_002"
down_revision = "coverage_builder_rewrite_001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "coverage_builder_rewrite_pages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("definition", sa.JSON(), nullable=False),
        sa.Column("published_version", sa.Integer(), nullable=False),
        sa.Column("_version", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.String(length=256), nullable=False),
        sa.Column("updated_by", sa.String(length=256), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "kind IN ('standard', 'specialty')",
            name="ck_coverage_builder_rewrite_pages_kind",
        ),
    )
    op.create_table(
        "coverage_builder_rewrite_page_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "page_id",
            sa.Integer(),
            sa.ForeignKey("coverage_builder_rewrite_pages.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("definition", sa.JSON(), nullable=False),
        sa.Column("published_by", sa.String(length=256), nullable=False),
        sa.Column("published_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "page_id",
            "number",
            name="uq_coverage_builder_rewrite_page_versions_page_number",
        ),
        sa.CheckConstraint(
            "kind IN ('standard', 'specialty')",
            name="ck_coverage_builder_rewrite_page_versions_kind",
        ),
    )
    op.create_index(
        "ix_coverage_builder_rewrite_page_versions_page_id",
        "coverage_builder_rewrite_page_versions",
        ["page_id"],
    )


def downgrade():
    op.drop_index(
        "ix_coverage_builder_rewrite_page_versions_page_id",
        table_name="coverage_builder_rewrite_page_versions",
    )
    op.drop_table("coverage_builder_rewrite_page_versions")
    op.drop_table("coverage_builder_rewrite_pages")
