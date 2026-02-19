"""Phase 2 billing — insurer statements + statement items

- insurer_statements: one row per monthly insurer statement
- statement_items: one row per line item on a statement

Revision ID: 20260319_billing_002
Revises: 20260319_billing_001
Create Date: 2026-03-19
"""
from alembic import op
import sqlalchemy as sa

revision = '20260319_billing_002'
down_revision = '20260319_billing_001'
branch_labels = None
depends_on = None


def upgrade():
    # ── 1. insurer_statements ─────────────────────────────────────────────────
    op.create_table(
        'insurer_statements',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('insurance_company_id', sa.Integer,
                  sa.ForeignKey('insurance_company.id', ondelete='CASCADE'),
                  nullable=False, index=True),

        # The month this statement covers, stored as first-of-month date
        sa.Column('statement_month', sa.String(7), nullable=False, index=True),  # YYYY-MM
        sa.Column('statement_date', sa.Date, nullable=True),   # date on the document

        # Totals as reported by insurer
        sa.Column('reported_premium', sa.Numeric(14, 2), nullable=True),
        sa.Column('reported_commission', sa.Numeric(14, 2), nullable=True),

        # Status lifecycle
        # uploaded   → not yet reconciled
        # in_review  → reconciliation in progress
        # reconciled → all items matched, ledger entries written
        # discrepancy → closed with unresolved items
        sa.Column('status', sa.String(20), nullable=False, server_default='uploaded'),

        sa.Column('file_name', sa.String(255), nullable=True),
        sa.Column('notes', sa.Text, nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.Column('uploaded_by', sa.Integer,
                  sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('reconciled_at', sa.DateTime, nullable=True),
        sa.Column('reconciled_by', sa.Integer,
                  sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),

        sa.UniqueConstraint('insurance_company_id', 'statement_month',
                            name='uq_statement_company_month'),
    )

    # ── 2. statement_items ────────────────────────────────────────────────────
    op.create_table(
        'statement_items',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('statement_id', sa.Integer,
                  sa.ForeignKey('insurer_statements.id', ondelete='CASCADE'),
                  nullable=False, index=True),

        # As reported on the statement (raw insurer data)
        sa.Column('raw_policy_number', sa.String(64), nullable=False),
        sa.Column('raw_transaction_type', sa.String(32), nullable=True),
        sa.Column('raw_premium', sa.Numeric(12, 2), nullable=True),
        sa.Column('raw_commission_rate', sa.Numeric(5, 4), nullable=True),
        sa.Column('raw_commission', sa.Numeric(12, 2), nullable=False),
        sa.Column('raw_insured_name', sa.String(256), nullable=True),

        # Matched internal records (nullable until matched)
        sa.Column('policy_id', sa.Integer,
                  sa.ForeignKey('policy.id', ondelete='SET NULL'), nullable=True, index=True),
        sa.Column('policy_event_id', sa.Integer,
                  sa.ForeignKey('policy_event.id', ondelete='SET NULL'), nullable=True, index=True),

        # match_status: unmatched | auto | manual
        sa.Column('match_status', sa.String(20), nullable=False, server_default='unmatched'),

        # Discrepancy: positive = insurer paid more than expected, negative = less
        sa.Column('discrepancy_amount', sa.Numeric(12, 2), nullable=True),

        # Ledger entry written after reconciliation
        sa.Column('ledger_entry_id', sa.Integer,
                  sa.ForeignKey('billing_ledger.id', ondelete='SET NULL'), nullable=True),

        sa.Column('notes', sa.String(512), nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False, server_default=sa.func.now()),
    )


def downgrade():
    op.drop_table('statement_items')
    op.drop_table('insurer_statements')
