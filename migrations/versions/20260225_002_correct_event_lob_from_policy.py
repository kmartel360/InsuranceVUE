"""correct event lob/company from policy (policy is source of truth)

Revision ID: 20260225_002
Revises: 20260225_001
Create Date: 2026-02-25

Migration 20260225_001 was reversed — it accidentally pushed event values onto
policies, overwriting corrections made via the Data Migration policy review tab.

This migration corrects the direction: policy.line_of_business_id and
policy.insurance_company_id are pushed DOWN to every non-deleted event that
has a different (or NULL) value. The policy record is always authoritative.

NOTE: Any policies whose LOB/company was overwritten by 20260225_001 must be
re-corrected via the Admin → Data Migration → Policy Review tab before this
migration will restore the correct event values.
"""
from alembic import op

revision = '20260225_002'
down_revision = '20260225_001'
branch_labels = None
depends_on = None


def upgrade():
    # Push policy.line_of_business_id → events where they differ or are NULL
    op.execute("""
        UPDATE policy_event pe
        SET line_of_business_id = p.line_of_business_id
        FROM policy p
        WHERE pe.policy_id = p.id
          AND pe.deleted_at IS NULL
          AND p.line_of_business_id IS NOT NULL
          AND (pe.line_of_business_id IS NULL
               OR pe.line_of_business_id != p.line_of_business_id)
    """)

    # Push policy.insurance_company_id → events where they differ or are NULL
    op.execute("""
        UPDATE policy_event pe
        SET insurance_company_id = p.insurance_company_id
        FROM policy p
        WHERE pe.policy_id = p.id
          AND pe.deleted_at IS NULL
          AND p.insurance_company_id IS NOT NULL
          AND (pe.insurance_company_id IS NULL
               OR pe.insurance_company_id != p.insurance_company_id)
    """)


def downgrade():
    pass
