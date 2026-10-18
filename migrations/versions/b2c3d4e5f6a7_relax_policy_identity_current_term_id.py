"""Phase D2 hotfix: relax policy_identity.current_term_id to nullable

D1 (d9e8c7b6a5f4) tightened BOTH `policy.policy_identity_id` and
`policy_identity.current_term_id` to NOT NULL. That leaves no way to create a
brand-new policy chain: the identity row can't be inserted without a
current_term_id (the term doesn't exist yet), and the term can't be inserted
without a policy_identity_id (the identity doesn't exist yet).

This was a correctness gap discovered while starting D2 (new-business policy
creation, quote import, and the auto-policy bind flow all started raising
IntegrityError/NotNullViolation on both local dev and remote dev). The fix is
to relax `policy_identity.current_term_id` back to nullable, which is what
models.py already declared (the DB and the ORM model had drifted out of sync
since D1). `policy.policy_identity_id` stays NOT NULL — every term must always
belong to an identity, but an identity may transiently have no current term
resolved during the two-phase bootstrap insert (identity first, then term,
then backfill current_term_id).

Revision ID: b2c3d4e5f6a7
Revises: d9e8c7b6a5f4
Create Date: 2026-10-18
"""
from alembic import op


# revision identifiers, used by Alembic.
revision = 'b2c3d4e5f6a7'
down_revision = 'd9e8c7b6a5f4'
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column('policy_identity', 'current_term_id', nullable=True)


def downgrade():
    op.alter_column('policy_identity', 'current_term_id', nullable=False)
