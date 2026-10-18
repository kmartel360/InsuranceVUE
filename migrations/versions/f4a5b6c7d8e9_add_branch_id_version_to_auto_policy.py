"""Add branch_id and version to auto_policy

Part of the Auto Policy module RBAC + optimistic locking fix (see
design_docs/auto_policy/AUTO_POLICY_MODULE_AUDIT.md findings #1 and #2):

- `branch_id` lets `app/api/utils.py:apply_auto_policy_visibility` /
  `auto_policy_in_scope` restrict the module to the writing agent's own
  branch(es), mirroring `PolicyTerm.branch_id` / `PolicyTransaction.branch_id`.
- `_version` backs `VersionedMixin` (optimistic locking) on `AutoPolicy`,
  mirroring `Account`, `PolicyTerm`, `CommercialPolicyCoverage`.

Existing rows are backfilled: `branch_id` from the linked `PolicyTerm.branch_id`
where `linked_policy_id` is set; quote-only rows with no linked policy yet are
left NULL (invisible to non-admin/non-corporate users until bound or otherwise
assigned a branch — see `_apply_branch_visibility`'s fail-closed semantics).
Going forward, `branch_id` is stamped at creation time (see
app/api/auto_policy/policies.py:_resolve_branch_id), so this gap only affects
historical quote rows that predate this migration.

Revision ID: f4a5b6c7d8e9
Revises: e1f2a3b4c5d6
Create Date: 2026-10-18
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'f4a5b6c7d8e9'
down_revision = 'e1f2a3b4c5d6'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('auto_policy', sa.Column('branch_id', sa.Integer(), nullable=True))
    op.add_column('auto_policy', sa.Column('_version', sa.Integer(), nullable=False, server_default='1'))
    op.create_index(op.f('ix_auto_policy_branch_id'), 'auto_policy', ['branch_id'], unique=False)
    op.create_foreign_key(
        'fk_auto_policy_branch_id_branches',
        'auto_policy', 'branches',
        ['branch_id'], ['id'],
        ondelete='SET NULL',
    )

    # Backfill branch_id from the linked PolicyTerm for already-bound policies.
    op.execute("""
        UPDATE auto_policy
        SET branch_id = policy_term.branch_id
        FROM policy_term
        WHERE auto_policy.linked_policy_id = policy_term.id
          AND auto_policy.branch_id IS NULL
          AND policy_term.branch_id IS NOT NULL
    """)


def downgrade():
    op.drop_constraint('fk_auto_policy_branch_id_branches', 'auto_policy', type_='foreignkey')
    op.drop_index(op.f('ix_auto_policy_branch_id'), table_name='auto_policy')
    op.drop_column('auto_policy', '_version')
    op.drop_column('auto_policy', 'branch_id')
