"""Commission agreements for branches and users.

Two new tables:
  brokerage_branch_agreements  – per-branch, per-tx-type brokerage cut
  user_commission_agreements   – per-user, per-branch, per-tx-type agent cut

Revision ID: 20260319_003_commission_agreements
Revises: 20260319_billing_002
Create Date: 2026-03-19
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers
revision = '20260319_003'
down_revision = '20260319_billing_002'
branch_labels = None
depends_on = None


def upgrade():
    # ── brokerage_branch_agreements ─────────────────────────────────────────
    op.create_table(
        'brokerage_branch_agreements',
        sa.Column('id', sa.Integer(), nullable=False, primary_key=True),
        sa.Column('brokerage_id', sa.Integer(),
                  sa.ForeignKey('brokerages.id', ondelete='CASCADE'),
                  nullable=False, index=True),
        sa.Column('branch_id', sa.Integer(),
                  sa.ForeignKey('branches.id', ondelete='CASCADE'),
                  nullable=False, index=True),
        # NBS or RWL
        sa.Column('transaction_type', sa.String(10), nullable=False),
        # Percentage the brokerage keeps (0-100). Branch gets 100 - brokerage_percentage.
        sa.Column('brokerage_percentage', sa.Numeric(5, 2), nullable=False),
        sa.Column('effective_date', sa.Date(), nullable=True),
        sa.Column('end_date', sa.Date(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('notes', sa.String(512), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False,
                  server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('created_by', sa.Integer(),
                  sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        # Unique: one active agreement per branch per tx type at any time
        sa.UniqueConstraint('branch_id', 'transaction_type', 'effective_date',
                            name='uq_bba_branch_type_date'),
    )

    # ── user_commission_agreements ──────────────────────────────────────────
    op.create_table(
        'user_commission_agreements',
        sa.Column('id', sa.Integer(), nullable=False, primary_key=True),
        sa.Column('branch_id', sa.Integer(),
                  sa.ForeignKey('branches.id', ondelete='CASCADE'),
                  nullable=False, index=True),
        sa.Column('user_id', sa.Integer(),
                  sa.ForeignKey('users.id', ondelete='CASCADE'),
                  nullable=False, index=True),
        # NBS or RWL
        sa.Column('transaction_type', sa.String(10), nullable=False),
        # Percentage of TOTAL commission this user receives (0-100)
        sa.Column('user_percentage', sa.Numeric(5, 2), nullable=False),
        sa.Column('effective_date', sa.Date(), nullable=True),
        sa.Column('end_date', sa.Date(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('notes', sa.String(512), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False,
                  server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('created_by', sa.Integer(),
                  sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.UniqueConstraint('branch_id', 'user_id', 'transaction_type', 'effective_date',
                            name='uq_uca_branch_user_type_date'),
    )


def downgrade():
    op.drop_table('user_commission_agreements')
    op.drop_table('brokerage_branch_agreements')
