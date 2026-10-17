"""fix duplicate active policy terms and add partial unique index

Revision ID: 6b32d7f647e1
Revises: a94c4e2e7017
Create Date: 2026-10-17 19:03:35.991112

Pre-step for POLICY_LIFECYCLE_REWRITE_PLAN.md's partial unique index (see
"### 1. Renewal chain has no DB-level 'only one active term' guarantee").
Postgres rejects a unique-index creation while violating rows exist, so this
data-fix pass must run first. For every (client_customer_code, policy_number)
group with more than one simultaneously is_active=true row, keeps only the
row with the latest start_date active and marks every other row in the group
policy_status='renewed', is_active=False — the same outcome
`_renew()` already produces for every renewal going forward.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '6b32d7f647e1'
down_revision = 'a94c4e2e7017'
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()

    report = conn.execute(sa.text("""
        SELECT id, client_customer_code, policy_number, policy_status, start_date, expiry_date
        FROM policy
        WHERE policy_number IS NOT NULL
          AND is_active = true
          AND (client_customer_code, policy_number) IN (
              SELECT client_customer_code, policy_number
              FROM policy
              WHERE policy_number IS NOT NULL
              GROUP BY client_customer_code, policy_number
              HAVING COUNT(*) FILTER (WHERE is_active = true) > 1
          )
        ORDER BY client_customer_code, policy_number, start_date DESC
    """)).fetchall()
    for row in report:
        print(f"[fix_duplicate_active_policy_terms] candidate: {dict(row._mapping)}")

    result = conn.execute(sa.text("""
        WITH ranked AS (
            SELECT id,
                   ROW_NUMBER() OVER (
                       PARTITION BY client_customer_code, policy_number
                       ORDER BY start_date DESC, id DESC
                   ) AS rn
            FROM policy
            WHERE policy_number IS NOT NULL
              AND is_active = true
        )
        UPDATE policy
        SET policy_status = 'renewed', is_active = false
        FROM ranked
        WHERE policy.id = ranked.id
          AND ranked.rn > 1
        RETURNING policy.id
    """))
    fixed_ids = [row[0] for row in result.fetchall()]
    print(f"[fix_duplicate_active_policy_terms] deactivated {len(fixed_ids)} row(s): {fixed_ids}")

    op.create_index(
        'ix_policy_unique_active_policy_number',
        'policy',
        ['policy_number'],
        unique=True,
        postgresql_where=sa.text('is_active = true'),
    )


def downgrade():
    op.drop_index('ix_policy_unique_active_policy_number', table_name='policy')
    # The data-fix pass (deactivating duplicate active terms) is not reversed —
    # it corrects bad historical data and shouldn't be un-fixed on downgrade.
