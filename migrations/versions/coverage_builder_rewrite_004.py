"""Attach Coverage Builder Rewrite forms to lines of business."""

import sqlalchemy as sa
from alembic import op


revision = "coverage_builder_rewrite_004"
down_revision = "coverage_builder_rewrite_003"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "policy_type",
        sa.Column("coverage_builder_rewrite_form_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_policy_type_coverage_builder_rewrite_form_id",
        "policy_type",
        "coverage_builder_rewrite_forms",
        ["coverage_builder_rewrite_form_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.drop_constraint(
        "ck_policy_rewrite_revisions_type",
        "policy_rewrite_revisions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_policy_rewrite_revisions_type",
        "policy_rewrite_revisions",
        "revision_type IN ('review', 'issue', 'change_review', 'change_issue', "
        "'asset_baseline', 'asset_edit')",
    )


def downgrade():
    op.drop_constraint(
        "ck_policy_rewrite_revisions_type",
        "policy_rewrite_revisions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_policy_rewrite_revisions_type",
        "policy_rewrite_revisions",
        "revision_type IN ('review', 'issue', 'change_review', 'change_issue')",
    )
    op.drop_constraint(
        "fk_policy_type_coverage_builder_rewrite_form_id",
        "policy_type",
        type_="foreignkey",
    )
    op.drop_column("policy_type", "coverage_builder_rewrite_form_id")
