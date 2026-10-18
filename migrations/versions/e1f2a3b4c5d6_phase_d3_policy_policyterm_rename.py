"""Phase D3: rename policy -> policy_term, policy_identity -> policy

This is the core rename of the policy lifecycle rewrite. The old term-level
`Policy` model/table becomes `PolicyTerm`/`policy_term`. The temporary
identity-level `PolicyIdentity` model/table (one row per renewal chain,
introduced in D1) takes over the `Policy`/`policy` name.

Postgres tracks foreign keys by the referenced table's OID, not its name, so
renaming a table automatically keeps every existing FK constraint pointing at
the same physical table/rows under its new name. That means:
- Every column that used to have an FK to `policy.id` (e.g.
  `commission_calculations.policy_id`, `client_document.policy_id`,
  `billing_ledger.policy_id`, etc.) now correctly points at `policy_term.id`
  without needing any changes, because `policy` IS `policy_term` after the
  first rename below.
- `policy_identity.current_term_id`'s FK to the old `policy.id` continues to
  point at the same physical table, now named `policy_term.id`.
- `policy.policy_identity_id`'s FK to `policy_identity.id` continues to point
  at the same physical table, now named `policy.id`, after the second rename
  below — hence the column rename to `policy_id` to match the new model.

Order matters: `policy` must be renamed to `policy_term` first to free up the
`policy` name before `policy_identity` is renamed to `policy`.

Revision ID: e1f2a3b4c5d6
Revises: b2c3d4e5f6a7
Create Date: 2026-10-18
"""
from alembic import op


# revision identifiers, used by Alembic.
revision = 'e1f2a3b4c5d6'
down_revision = 'b2c3d4e5f6a7'
branch_labels = None
depends_on = None


def upgrade():
    op.rename_table('policy', 'policy_term')
    op.rename_table('policy_identity', 'policy')
    op.alter_column('policy_term', 'policy_identity_id', new_column_name='policy_id')


def downgrade():
    op.alter_column('policy_term', 'policy_id', new_column_name='policy_identity_id')
    op.rename_table('policy', 'policy_identity')
    op.rename_table('policy_term', 'policy')
