"""Create isolated Coverage Builder Rewrite form draft and version tables."""

import sqlalchemy as sa
from alembic import op


revision = "coverage_builder_rewrite_003"
down_revision = "coverage_builder_rewrite_002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "coverage_builder_rewrite_forms",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("definition", sa.JSON(), nullable=False),
        sa.Column("published_version", sa.Integer(), nullable=False),
        sa.Column("_version", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.String(length=256), nullable=False),
        sa.Column("updated_by", sa.String(length=256), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "coverage_builder_rewrite_form_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "form_id",
            sa.Integer(),
            sa.ForeignKey("coverage_builder_rewrite_forms.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("definition", sa.JSON(), nullable=False),
        sa.Column("published_by", sa.String(length=256), nullable=False),
        sa.Column("published_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "form_id",
            "number",
            name="uq_coverage_builder_rewrite_form_versions_form_number",
        ),
    )
    op.create_index(
        "ix_coverage_builder_rewrite_form_versions_form_id",
        "coverage_builder_rewrite_form_versions",
        ["form_id"],
    )


def downgrade():
    op.drop_index(
        "ix_coverage_builder_rewrite_form_versions_form_id",
        table_name="coverage_builder_rewrite_form_versions",
    )
    op.drop_table("coverage_builder_rewrite_form_versions")
    op.drop_table("coverage_builder_rewrite_forms")
