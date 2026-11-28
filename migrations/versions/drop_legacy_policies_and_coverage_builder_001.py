"""Repoint client_activities.related_policy_id to policy_rewrite_quotes and drop retired legacy policy, commission, document, and coverage_builder tables."""

from __future__ import annotations

from alembic import op

revision = "drop_legacy_policies_and_coverage_builder_001"
down_revision = "drop_legacy_lines_and_billing_ledger_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Repoint client_activities.related_policy_id from policy_term.id -> policy_rewrite_quotes.id.
    op.drop_constraint(
        "client_activities_related_policy_id_fkey",
        "client_activities",
        type_="foreignkey",
    )
    op.execute(
        """
        UPDATE client_activities ca
        SET related_policy_id = (
            SELECT rq.id
            FROM policy_term pt
            JOIN policy_rewrite_quotes rq
              ON rq.client_customer_code = pt.client_customer_code
             AND rq.policy_number = pt.policy_number
            WHERE pt.id = ca.related_policy_id
            ORDER BY (rq.status = 'issued') DESC, rq.id DESC
            LIMIT 1
        )
        WHERE ca.related_policy_id IS NOT NULL
        """
    )
    op.create_foreign_key(
        "client_activities_related_policy_id_fkey",
        "client_activities",
        "policy_rewrite_quotes",
        ["related_policy_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # 2. Drop dead legacy FK columns on retained tables.
    op.drop_column("documents", "policy_id")
    op.drop_column("policy_type", "coverage_template_id")
    op.drop_column("document_templates", "coverage_template_id")

    # 3. Drop retired legacy policy, commission, and document tables in FK order.
    op.drop_table("statement_items")
    op.drop_table("insurer_statements")
    op.drop_table("client_document")
    op.drop_table("commission_allocations")
    op.drop_table("policy_insureds")
    op.drop_table("policy_transactions")
    # Break circular FK (policy.current_term_id <-> policy_term.policy_id) before dropping.
    op.drop_column("policy", "current_term_id")
    op.drop_table("policy_term")
    op.drop_table("policy")

    # 4. Drop retired legacy coverage_builder / commapp_* / template_versions tables.
    op.drop_table("policy_rewrite_template_versions")
    op.drop_table("template_section_components")
    op.drop_table("template_sections")
    op.drop_table("commapp_form_components")
    op.drop_table("coverage_templates")
    op.drop_table("commapp_document_templates")


def downgrade() -> None:
    raise NotImplementedError(
        "drop_legacy_policies_and_coverage_builder_001 is irreversible; restore from pg_dump backup."
    )
