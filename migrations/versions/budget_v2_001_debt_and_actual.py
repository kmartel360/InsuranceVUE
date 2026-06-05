"""Budget v2: add budget_type/budget_group to Budget, actual_amount to BudgetMonth, add Debt model

Revision ID: budget_v2_001
Revises: account_members_004
Create Date: 2026-06-05
"""
from alembic import op
import sqlalchemy as sa

revision = 'budget_v2_001'
down_revision = 'account_members_004'
branch_labels = None
depends_on = None


def upgrade():
    # ── Budget table ─────────────────────────────────────────────────────────
    op.add_column('budget', sa.Column(
        'budget_type', sa.String(16), nullable=False, server_default='expense'
    ))
    op.add_column('budget', sa.Column(
        'budget_group', sa.String(64), nullable=True
    ))

    # ── BudgetMonth table ────────────────────────────────────────────────────
    op.add_column('budget_month', sa.Column(
        'actual_amount', sa.Numeric(12, 2), nullable=True
    ))

    # ── Debt table ───────────────────────────────────────────────────────────
    op.create_table(
        'debt',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('user_id', sa.Integer, sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('name', sa.String(128), nullable=False),
        sa.Column('debt_type', sa.String(32), nullable=False, server_default='credit_card'),
        sa.Column('balance', sa.Numeric(12, 2), nullable=False, default=0),
        sa.Column('interest_rate', sa.Numeric(6, 4), nullable=False, default=0),
        sa.Column('minimum_payment', sa.Numeric(12, 2), nullable=False, default=0),
        sa.Column('credit_limit', sa.Numeric(12, 2), nullable=True),
        sa.Column('notes', sa.String(512), nullable=True),
        sa.Column('is_active', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('created_at', sa.Date, server_default=sa.func.current_date()),
        sa.Column('updated_at', sa.Date, server_default=sa.func.current_date()),
    )


def downgrade():
    op.drop_table('debt')
    op.drop_column('budget_month', 'actual_amount')
    op.drop_column('budget', 'budget_group')
    op.drop_column('budget', 'budget_type')
