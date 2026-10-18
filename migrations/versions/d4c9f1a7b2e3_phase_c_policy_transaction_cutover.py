"""Phase C: PolicyTransaction cutover — add ReconciliationMixin columns, repoint FKs

Adds the 3 ReconciliationMixin columns (reconciled, reconciled_at, reconciled_by)
to policy_transactions, and repoints 5 FK constraints that previously referenced
policy_event.id to reference policy_transactions.id instead. No data migration is
needed: PolicyTransaction rows mirror PolicyEvent rows 1:1 on id (see
design_docs/policy/POLICY_LIFECYCLE_REWRITE_PLAN.md), so existing integer FK
values remain valid under the new target table.

The policy_event table itself is NOT dropped by this migration — that is a
separate, deliberately deferred final step.

Revision ID: a1b2c3d4e5f6
Revises: 6b32d7f647e1
Create Date: 2026-10-17

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd4c9f1a7b2e3'
down_revision = '6b32d7f647e1'
branch_labels = None
depends_on = None


def upgrade():
    # 1. ReconciliationMixin columns on policy_transactions
    op.add_column('policy_transactions', sa.Column('reconciled', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('policy_transactions', sa.Column('reconciled_at', sa.DateTime(), nullable=True))
    op.add_column('policy_transactions', sa.Column('reconciled_by', sa.Integer(), nullable=True))
    op.create_foreign_key(
        'policy_transactions_reconciled_by_fkey',
        'policy_transactions', 'users',
        ['reconciled_by'], ['id'],
        ondelete='SET NULL',
    )

    # 2. Repoint FK constraints from policy_event.id -> policy_transactions.id
    op.drop_constraint('commercial_coverage_change_log_linked_policy_event_id_fkey', 'commercial_coverage_change_log', type_='foreignkey')
    op.create_foreign_key(
        'commercial_coverage_change_log_linked_policy_event_id_fkey',
        'commercial_coverage_change_log', 'policy_transactions',
        ['linked_policy_event_id'], ['id'],
    )

    op.drop_constraint('home_policy_change_log_linked_policy_event_id_fkey', 'home_policy_change_log', type_='foreignkey')
    op.create_foreign_key(
        'home_policy_change_log_linked_policy_event_id_fkey',
        'home_policy_change_log', 'policy_transactions',
        ['linked_policy_event_id'], ['id'],
    )

    op.drop_constraint('auto_change_log_linked_policy_event_id_fkey', 'auto_change_log', type_='foreignkey')
    op.create_foreign_key(
        'auto_change_log_linked_policy_event_id_fkey',
        'auto_change_log', 'policy_transactions',
        ['linked_policy_event_id'], ['id'],
    )

    op.drop_constraint('billing_ledger_policy_event_id_fkey', 'billing_ledger', type_='foreignkey')
    op.create_foreign_key(
        'billing_ledger_policy_event_id_fkey',
        'billing_ledger', 'policy_transactions',
        ['policy_event_id'], ['id'],
    )

    op.drop_constraint('statement_items_policy_event_id_fkey', 'statement_items', type_='foreignkey')
    op.create_foreign_key(
        'statement_items_policy_event_id_fkey',
        'statement_items', 'policy_transactions',
        ['policy_event_id'], ['id'],
    )


def downgrade():
    op.drop_constraint('statement_items_policy_event_id_fkey', 'statement_items', type_='foreignkey')
    op.create_foreign_key(
        'statement_items_policy_event_id_fkey',
        'statement_items', 'policy_event',
        ['policy_event_id'], ['id'],
    )

    op.drop_constraint('billing_ledger_policy_event_id_fkey', 'billing_ledger', type_='foreignkey')
    op.create_foreign_key(
        'billing_ledger_policy_event_id_fkey',
        'billing_ledger', 'policy_event',
        ['policy_event_id'], ['id'],
    )

    op.drop_constraint('auto_change_log_linked_policy_event_id_fkey', 'auto_change_log', type_='foreignkey')
    op.create_foreign_key(
        'auto_change_log_linked_policy_event_id_fkey',
        'auto_change_log', 'policy_event',
        ['linked_policy_event_id'], ['id'],
    )

    op.drop_constraint('home_policy_change_log_linked_policy_event_id_fkey', 'home_policy_change_log', type_='foreignkey')
    op.create_foreign_key(
        'home_policy_change_log_linked_policy_event_id_fkey',
        'home_policy_change_log', 'policy_event',
        ['linked_policy_event_id'], ['id'],
    )

    op.drop_constraint('commercial_coverage_change_log_linked_policy_event_id_fkey', 'commercial_coverage_change_log', type_='foreignkey')
    op.create_foreign_key(
        'commercial_coverage_change_log_linked_policy_event_id_fkey',
        'commercial_coverage_change_log', 'policy_event',
        ['linked_policy_event_id'], ['id'],
    )

    op.drop_constraint('policy_transactions_reconciled_by_fkey', 'policy_transactions', type_='foreignkey')
    op.drop_column('policy_transactions', 'reconciled_by')
    op.drop_column('policy_transactions', 'reconciled_at')
    op.drop_column('policy_transactions', 'reconciled')
