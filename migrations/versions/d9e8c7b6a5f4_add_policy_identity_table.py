"""Phase D1: add policy_identity table (expand step)

Phase D, step D1 ("expand") of design_docs/policy/POLICY_LIFECYCLE_REWRITE_PLAN.md's
Policy identity / PolicyTerm split. Adds a new `policy_identity` table (temporary
name — becomes `policy` in Phase D3, once the old `policy` table is renamed to
`policy_term`) as a stable anchor across a policy's renewal chain, plus two new
nullable columns on the existing `policy` table: `policy_identity_id` (FK) and
`term_sequence` (0-indexed position within the chain).

This migration is fully additive and backward-compatible — no existing route,
service, or schema is touched. The old `policy` table keeps working exactly as
it does today; nothing reads `policy_identity` yet (that's Phase D2).

Backfill groups existing `policy` rows by (client_customer_code, policy_number),
ordered by start_date, creating one `policy_identity` row per group — done via a
plain Python loop (not a single bulk SQL statement) because NULL policy_number
rows must each become their own singleton identity (SQL GROUP BY would otherwise
collapse all NULLs for the same client into one incorrect merged chain — current
data has 0 such rows, but the migration must handle it correctly regardless of
environment). At current scale (647 policy rows / 392 groups) this is cheap
enough to run inside a single transaction with a plain (non-CONCURRENT) unique
index — see POLICY_LIFECYCLE_REWRITE_PLAN.md's "Revisited at scale" section,
which explicitly notes CONCURRENTLY isn't binding yet at this data volume.

Revision ID: d9e8c7b6a5f4
Revises: e5a6b7c8d9f0
Create Date: 2026-10-18
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd9e8c7b6a5f4'
down_revision = 'e5a6b7c8d9f0'
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()

    # 1. Create the new identity table. current_term_id references the
    #    already-existing `policy` table (nullable so it's forgiving, but
    #    always populated by the backfill below before we're done).
    op.create_table(
        'policy_identity',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('client_customer_code', sa.String(length=6), nullable=False),
        sa.Column('current_term_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('policy_number', sa.String(length=64), nullable=True),
        sa.Column('insurance_company_id', sa.Integer(), nullable=True),
        sa.Column('line_of_business_id', sa.Integer(), nullable=True),
        sa.Column('policy_status', sa.String(length=20), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=True),
        sa.Column('branch_id', sa.Integer(), nullable=True),
        sa.Column('writing_user_id', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['client_customer_code'], ['account.customer_code'], name='policy_identity_client_customer_code_fkey'),
        sa.ForeignKeyConstraint(['current_term_id'], ['policy.id'], name='policy_identity_current_term_id_fkey', ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['insurance_company_id'], ['insurance_company.id'], name='policy_identity_insurance_company_id_fkey'),
        sa.ForeignKeyConstraint(['line_of_business_id'], ['policy_type.id'], name='policy_identity_line_of_business_id_fkey'),
        sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], name='policy_identity_branch_id_fkey', ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['writing_user_id'], ['users.id'], name='policy_identity_writing_user_id_fkey', ondelete='SET NULL'),
    )
    op.create_index('ix_policy_identity_client_customer_code', 'policy_identity', ['client_customer_code'])
    op.create_index('ix_policy_identity_policy_number', 'policy_identity', ['policy_number'])

    # 2. New nullable columns on the existing `policy` table.
    op.add_column('policy', sa.Column('policy_identity_id', sa.Integer(), nullable=True))
    op.add_column('policy', sa.Column('term_sequence', sa.Integer(), nullable=True))
    op.create_index('ix_policy_policy_identity_id', 'policy', ['policy_identity_id'])
    op.create_foreign_key(
        'policy_policy_identity_id_fkey',
        'policy', 'policy_identity',
        ['policy_identity_id'], ['id'],
    )

    # 3. Backfill: one policy_identity row per (client_customer_code,
    #    policy_number) group. NULL policy_number rows are each their own
    #    singleton group (handled in Python below, not via SQL GROUP BY,
    #    which would incorrectly merge all NULLs for the same client).
    rows = conn.execute(sa.text("""
        SELECT id, client_customer_code, policy_number, start_date,
               insurance_company_id, line_of_business_id, policy_status,
               is_active, branch_id, writing_user_id
        FROM policy
        ORDER BY client_customer_code, policy_number NULLS FIRST, start_date, id
    """)).fetchall()

    groups = {}
    order = []
    for r in rows:
        key = ('__null__', r.id) if r.policy_number is None else (r.client_customer_code, r.policy_number)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(r)

    identity_count = 0
    for key in order:
        group_rows = groups[key]  # already in start_date, id order from the SELECT
        latest = group_rows[-1]   # latest start_date = current/active term
        result = conn.execute(
            sa.text("""
                INSERT INTO policy_identity (
                    client_customer_code, policy_number, current_term_id, created_at,
                    insurance_company_id, line_of_business_id, policy_status,
                    is_active, branch_id, writing_user_id
                )
                VALUES (
                    :ccc, :pn, :ctid, now(),
                    :ico, :lob, :status, :active, :branch, :writer
                )
                RETURNING id
            """),
            {
                "ccc": latest.client_customer_code,
                "pn": latest.policy_number,
                "ctid": latest.id,
                "ico": latest.insurance_company_id,
                "lob": latest.line_of_business_id,
                "status": latest.policy_status,
                "active": latest.is_active,
                "branch": latest.branch_id,
                "writer": latest.writing_user_id,
            },
        )
        identity_id = result.scalar()
        identity_count += 1

        for seq, row in enumerate(group_rows):
            conn.execute(
                sa.text("""
                    UPDATE policy
                    SET policy_identity_id = :iid, term_sequence = :seq
                    WHERE id = :pid
                """),
                {"iid": identity_id, "seq": seq, "pid": row.id},
            )

    print(f"[phase_d1_policy_identity] created {identity_count} policy_identity rows for {len(rows)} policy terms")

    # 4. Self-test assertions — fail loudly before committing if anything's off.
    unlinked = conn.execute(sa.text("SELECT COUNT(*) FROM policy WHERE policy_identity_id IS NULL")).scalar()
    assert unlinked == 0, f"{unlinked} policy row(s) left without a policy_identity_id after backfill"

    bad_current_term = conn.execute(sa.text("""
        SELECT COUNT(*) FROM policy_identity pi
        JOIN policy p ON p.id = pi.current_term_id
        WHERE p.policy_identity_id != pi.id
    """)).scalar()
    assert bad_current_term == 0, f"{bad_current_term} policy_identity row(s) have a current_term_id outside their own chain"

    null_current_term = conn.execute(sa.text("SELECT COUNT(*) FROM policy_identity WHERE current_term_id IS NULL")).scalar()
    assert null_current_term == 0, f"{null_current_term} policy_identity row(s) left without a current_term_id after backfill"

    cross_client = conn.execute(sa.text("""
        SELECT COUNT(*) FROM policy_identity pi
        JOIN policy p ON p.policy_identity_id = pi.id
        WHERE p.client_customer_code != pi.client_customer_code
    """)).scalar()
    assert cross_client == 0, f"{cross_client} policy row(s) belong to a policy_identity with a different client_customer_code"

    # 5. Now safe to tighten both FKs to NOT NULL.
    op.alter_column('policy', 'policy_identity_id', nullable=False)
    op.alter_column('policy_identity', 'current_term_id', nullable=False)

    # 6. One active term per identity, enforced at the DB level (mirrors the
    #    existing ix_policy_unique_active_policy_number pattern from 6b32d7f647e1,
    #    now keyed off the stable identity FK instead of the policy_number string).
    op.create_index(
        'ix_policy_unique_active_identity',
        'policy',
        ['policy_identity_id'],
        unique=True,
        postgresql_where=sa.text('is_active = true'),
    )


def downgrade():
    op.drop_index('ix_policy_unique_active_identity', table_name='policy')
    op.drop_constraint('policy_policy_identity_id_fkey', 'policy', type_='foreignkey')
    op.drop_index('ix_policy_policy_identity_id', table_name='policy')
    op.drop_column('policy', 'term_sequence')
    op.drop_column('policy', 'policy_identity_id')
    op.drop_table('policy_identity')
