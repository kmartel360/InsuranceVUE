"""drop todo_items table

Revision ID: 453e9783de9f
Revises: 22a031fbc36f
Create Date: 2026-06-10

TodoItem was deprecated and replaced by ClientActivity.
All references removed from models, schemas, and API routes.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '453e9783de9f'
down_revision = '22a031fbc36f'
branch_labels = None
depends_on = None


def upgrade():
    op.drop_table('todo_items')


def downgrade():
    op.create_table(
        'todo_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('note', sa.Text(), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('follow_up_date', sa.Date(), nullable=True),
        sa.Column('completed', sa.Boolean(), nullable=True),
        sa.Column('completed_at', sa.Date(), nullable=True),
        sa.Column('reminder_sent', sa.Boolean(), nullable=True),
        sa.Column('created_at', sa.Date(), nullable=True),
        sa.Column('updated_at', sa.Date(), nullable=True),
        sa.Column('priority', sa.String(length=16), nullable=False),
        sa.Column('category', sa.String(length=32), nullable=False),
        sa.Column('client_customer_code', sa.String(length=6), nullable=True),
        sa.Column('completed_by', sa.String(length=128), nullable=True),
        sa.ForeignKeyConstraint(['client_customer_code'], ['client.customer_code']),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_todo_items_client_customer_code', 'todo_items', ['client_customer_code'])
    op.create_index('ix_todo_items_completed', 'todo_items', ['completed'])
    op.create_index('ix_todo_items_priority', 'todo_items', ['priority'])
    op.create_index('ix_todo_items_category', 'todo_items', ['category'])
