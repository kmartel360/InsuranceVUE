"""Redesign budget system with monthly tracking and tax category FK

Revision ID: redesign_budget_monthly
Revises: add_tax_profile
Create Date: 2026-01-11

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import sqlite

# revision identifiers, used by Alembic.
revision = 'redesign_budget_monthly'
down_revision = 'add_tax_profile'
branch_labels = None
depends_on = None


def upgrade():
    # Drop old budget table completely (user said to clear all data)
    op.drop_table('budget')
    
    # Create new budget table with proper foreign key to tax_category
    op.create_table('budget',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('category', sa.String(128), nullable=False),
        sa.Column('tax_category_id', sa.Integer(), nullable=True),
        sa.Column('year', sa.Integer(), nullable=False),
        sa.Column('is_deductible', sa.Boolean(), default=False),
        sa.Column('description', sa.String(256), nullable=True),
        sa.Column('created_at', sa.Date(), nullable=True),
        sa.Column('updated_at', sa.Date(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.ForeignKeyConstraint(['tax_category_id'], ['tax_category.id'], ),
    )
    op.create_index('ix_budget_user_id', 'budget', ['user_id'])
    op.create_index('ix_budget_year', 'budget', ['year'])
    op.create_index('ix_budget_tax_category_id', 'budget', ['tax_category_id'])
    op.create_index('ix_budget_user_year', 'budget', ['user_id', 'year'])
    
    # Create budget_month table for monthly tracking with rollover
    op.create_table('budget_month',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('budget_id', sa.Integer(), nullable=False),
        sa.Column('month', sa.Integer(), nullable=False),  # 1-12
        sa.Column('amount', sa.Numeric(12, 2), nullable=False, default=0),
        sa.Column('notes', sa.String(512), nullable=True),
        sa.Column('created_at', sa.Date(), nullable=True),
        sa.Column('updated_at', sa.Date(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['budget_id'], ['budget.id'], ondelete='CASCADE'),
        sa.UniqueConstraint('budget_id', 'month', name='uq_budget_month_budget_month'),
    )
    op.create_index('ix_budget_month_budget_id', 'budget_month', ['budget_id'])
    op.create_index('ix_budget_month_month', 'budget_month', ['month'])


def downgrade():
    op.drop_table('budget_month')
    op.drop_table('budget')
    
    # Recreate old budget table structure (for rollback)
    op.create_table('budget',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('category', sa.String(128), nullable=False),
        sa.Column('description', sa.String(256)),
        sa.Column('amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('frequency', sa.String(32), default='monthly'),
        sa.Column('is_deductible', sa.Boolean(), default=False),
        sa.Column('tax_category', sa.String(128)),
        sa.Column('year', sa.Integer()),
        sa.Column('created_at', sa.Date()),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    )
    op.create_index('ix_budget_user_id', 'budget', ['user_id'])
