"""Policy schema improvements.

Changes:
  policy:
    - Rename statement_month → last_statement_date (Date, nullable)
    - Add policy_status VARCHAR(20) NOT NULL DEFAULT 'active'
    - Add cancellation_date Date nullable

  policy_event:
    - Add transaction_category VARCHAR(20) nullable
    - Add branch_id FK branches.id nullable
    - Add writing_user_id FK users.id nullable

Revision ID: 20260224_001
Revises: 20260319_003
Create Date: 2026-02-24
"""
from alembic import op
import sqlalchemy as sa

revision = '20260224_001'
down_revision = '20260319_003'
branch_labels = None
depends_on = None


def upgrade():
    # ── policy table ──────────────────────────────────────────────────────────
    op.alter_column('policy', 'statement_month', new_column_name='last_statement_date')

    op.add_column('policy',
        sa.Column('policy_status', sa.String(20), nullable=False, server_default='active'))
    op.add_column('policy',
        sa.Column('cancellation_date', sa.Date(), nullable=True))

    # ── policy_event table ────────────────────────────────────────────────────
    op.add_column('policy_event',
        sa.Column('transaction_category', sa.String(20), nullable=True))
    op.add_column('policy_event',
        sa.Column('branch_id', sa.Integer(),
                  sa.ForeignKey('branches.id', ondelete='SET NULL'), nullable=True))
    op.add_column('policy_event',
        sa.Column('writing_user_id', sa.Integer(),
                  sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True))

    op.create_index('ix_policy_event_transaction_category', 'policy_event', ['transaction_category'])
    op.create_index('ix_policy_event_branch_id', 'policy_event', ['branch_id'])
    op.create_index('ix_policy_status', 'policy', ['policy_status'])


def downgrade():
    op.drop_index('ix_policy_status', table_name='policy')
    op.drop_index('ix_policy_event_branch_id', table_name='policy_event')
    op.drop_index('ix_policy_event_transaction_category', table_name='policy_event')

    op.drop_column('policy_event', 'writing_user_id')
    op.drop_column('policy_event', 'branch_id')
    op.drop_column('policy_event', 'transaction_category')

    op.drop_column('policy', 'cancellation_date')
    op.drop_column('policy', 'policy_status')

    op.alter_column('policy', 'last_statement_date', new_column_name='statement_month')
