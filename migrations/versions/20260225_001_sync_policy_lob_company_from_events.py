"""sync policy line_of_business_id and insurance_company_id from events

Revision ID: 20260225_001
Revises: 20260224_006
Create Date: 2026-02-25

Backfills policy.line_of_business_id and policy.insurance_company_id from the
most recent non-deleted policy event that carries those values.
This fixes cases where the policy record was out of sync with its events.

"""
from alembic import op

revision = '20260225_001'
down_revision = '20260224_006'
branch_labels = None
depends_on = None


def upgrade():
    # Sync line_of_business_id: take the value from the most recent event
    # (by start_date DESC, id DESC) that has a non-null line_of_business_id.
    op.execute("""
        UPDATE policy p
        SET line_of_business_id = sub.line_of_business_id
        FROM (
            SELECT DISTINCT ON (pe.policy_id)
                pe.policy_id,
                pe.line_of_business_id
            FROM policy_event pe
            WHERE pe.line_of_business_id IS NOT NULL
              AND pe.deleted_at IS NULL
            ORDER BY pe.policy_id, pe.start_date DESC, pe.id DESC
        ) sub
        WHERE p.id = sub.policy_id
          AND (p.line_of_business_id IS NULL OR p.line_of_business_id != sub.line_of_business_id)
    """)

    # Sync insurance_company_id from the most recent event that has it set.
    op.execute("""
        UPDATE policy p
        SET insurance_company_id = sub.insurance_company_id
        FROM (
            SELECT DISTINCT ON (pe.policy_id)
                pe.policy_id,
                pe.insurance_company_id
            FROM policy_event pe
            WHERE pe.insurance_company_id IS NOT NULL
              AND pe.deleted_at IS NULL
            ORDER BY pe.policy_id, pe.start_date DESC, pe.id DESC
        ) sub
        WHERE p.id = sub.policy_id
          AND (p.insurance_company_id IS NULL OR p.insurance_company_id != sub.insurance_company_id)
    """)


def downgrade():
    # No safe downgrade — the original values were incorrect
    pass
