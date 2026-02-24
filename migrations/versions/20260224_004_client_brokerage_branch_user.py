"""Add brokerage_id, branch_id, writing_user_id to client

Revision ID: 20260224_004
Revises: 20260224_003
Create Date: 2026-02-24

Adds direct broker ownership columns to the client table and backfills from
the client's most recent policy that has a branch_id set.

Backfill strategy:
  1. branch_id + writing_user_id  ← most recent policy (by start_date DESC) with branch_id NOT NULL
  2. brokerage_id                 ← derived from branches.brokerage_id for the resolved branch
"""
from alembic import op
import sqlalchemy as sa

revision = '20260224_004'
down_revision = '20260224_003'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('client', sa.Column('brokerage_id', sa.Integer,
                  sa.ForeignKey('brokerages.id', ondelete='SET NULL'), nullable=True))
    op.add_column('client', sa.Column('branch_id', sa.Integer,
                  sa.ForeignKey('branches.id', ondelete='SET NULL'), nullable=True))
    op.add_column('client', sa.Column('writing_user_id', sa.Integer,
                  sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True))

    op.create_index('ix_client_brokerage_id', 'client', ['brokerage_id'])
    op.create_index('ix_client_branch_id', 'client', ['branch_id'])
    op.create_index('ix_client_writing_user_id', 'client', ['writing_user_id'])

    # Step 1 – pull branch + writing user from the most recent policy per client
    # that has a branch_id populated.
    op.execute("""
        WITH latest AS (
            SELECT DISTINCT ON (client_customer_code)
                client_customer_code,
                branch_id,
                writing_user_id
            FROM policy
            WHERE branch_id IS NOT NULL
            ORDER BY client_customer_code, start_date DESC, id DESC
        )
        UPDATE client c
        SET
            branch_id       = latest.branch_id,
            writing_user_id = latest.writing_user_id
        FROM latest
        WHERE c.customer_code = latest.client_customer_code
    """)

    # Step 2 – derive brokerage_id from the resolved branch
    op.execute("""
        UPDATE client c
        SET brokerage_id = b.brokerage_id
        FROM branches b
        WHERE c.branch_id = b.id
          AND b.brokerage_id IS NOT NULL
    """)


def downgrade():
    op.drop_index('ix_client_writing_user_id', table_name='client')
    op.drop_index('ix_client_branch_id', table_name='client')
    op.drop_index('ix_client_brokerage_id', table_name='client')
    op.drop_column('client', 'writing_user_id')
    op.drop_column('client', 'branch_id')
    op.drop_column('client', 'brokerage_id')
