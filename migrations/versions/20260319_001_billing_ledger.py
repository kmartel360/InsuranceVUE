"""Phase 1 billing ledger — agency/company bill tracking

- Add billing_type column to policy table
- Create billing_ledger table for transaction-level financial entries

Revision ID: 20260319_billing_001
Revises: 20260301_lob_rename
Create Date: 2026-03-19
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers
revision = '20260319_billing_001'
down_revision = '20260301_lob_rename'
branch_labels = None
depends_on = None


def upgrade():
    # ── 1. billing_type on policy ─────────────────────────────────────────────
    with op.batch_alter_table('policy') as batch_op:
        batch_op.add_column(
            sa.Column(
                'billing_type',
                sa.String(20),
                nullable=False,
                server_default='company_bill',
            )
        )

    # ── 2. billing_ledger table ───────────────────────────────────────────────
    op.create_table(
        'billing_ledger',
        sa.Column('id', sa.Integer, primary_key=True),

        # Links
        sa.Column('policy_id', sa.Integer,
                  sa.ForeignKey('policy.id', ondelete='CASCADE'),
                  nullable=False, index=True),
        sa.Column('policy_event_id', sa.Integer,
                  sa.ForeignKey('policy_event.id', ondelete='SET NULL'),
                  nullable=True, index=True),
        sa.Column('insurance_company_id', sa.Integer,
                  sa.ForeignKey('insurance_company.id', ondelete='SET NULL'),
                  nullable=True),

        # What kind of entry this is
        # PREMIUM_RECEIVABLE  – agency bill: full premium client owes brokerage
        # PREMIUM_RECEIVED    – agency bill: cash received from client
        # REMITTANCE_DUE      – agency bill: net premium brokerage owes insurer
        # REMITTANCE_PAID     – agency bill: net premium sent to insurer
        # COMMISSION_EARNED   – both: commission recognised on this transaction
        # COMMISSION_RECEIVED – company bill: commission cash received from insurer
        sa.Column('entry_type', sa.String(30), nullable=False),

        # Signed amount — negative for reversals / cancellations
        sa.Column('amount', sa.Numeric(12, 2), nullable=False),

        sa.Column('entry_date', sa.Date, nullable=False, index=True),
        sa.Column('statement_month', sa.String(7), nullable=True, index=True),  # YYYY-MM
        sa.Column('reconciled', sa.Boolean, nullable=False, server_default='0'),
        sa.Column('notes', sa.String(512), nullable=True),

        sa.Column('created_at', sa.DateTime, nullable=False,
                  server_default=sa.func.now()),
        sa.Column('created_by', sa.Integer,
                  sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
    )


def downgrade():
    op.drop_table('billing_ledger')
    with op.batch_alter_table('policy') as batch_op:
        batch_op.drop_column('billing_type')
