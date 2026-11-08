"""Store frozen admin coverage-template structures for rewrite contracts."""

import sqlalchemy as sa
from alembic import op


revision = "rewrite_template_versions_001"
down_revision = "rewrite_snapshot_contract_key_001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "policy_rewrite_template_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "coverage_template_id",
            sa.Integer(),
            sa.ForeignKey("coverage_templates.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("structure_hash", sa.String(length=64), nullable=False),
        sa.Column("structure", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("structure_hash", name="uq_policy_rewrite_template_versions_hash"),
    )
    op.create_index(
        "ix_policy_rewrite_template_versions_coverage_template_id",
        "policy_rewrite_template_versions",
        ["coverage_template_id"],
    )


def downgrade():
    op.drop_index(
        "ix_policy_rewrite_template_versions_coverage_template_id",
        table_name="policy_rewrite_template_versions",
    )
    op.drop_table("policy_rewrite_template_versions")
