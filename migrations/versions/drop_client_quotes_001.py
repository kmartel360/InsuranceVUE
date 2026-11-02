"""Drop dead client_quotes table (ClientQuote model removed)

The Prospect/X-Date system has been rebuilt on top of PolicyTerm (unissued
quotes, start_date = x-date) instead of this standalone table, which had
zero rows in production/dev at the time of removal.

Revision ID: drop_client_quotes_001
Revises: c3d4e5f6a7b8
Create Date: 2026-11-02 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'drop_client_quotes_001'
down_revision = 'c3d4e5f6a7b8'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('client_quotes', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_client_quotes_x_date'))
        batch_op.drop_index(batch_op.f('ix_client_quotes_client_customer_code'))

    op.drop_table('client_quotes')


def downgrade():
    op.create_table(
        'client_quotes',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('client_customer_code', sa.String(length=6), sa.ForeignKey('account.customer_code', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('lob', sa.String(length=32), nullable=False),
        sa.Column('x_date', sa.Date(), nullable=True, index=True),
        sa.Column('current_insurer', sa.String(length=128), nullable=True),
        sa.Column('current_premium', sa.Numeric(12, 2), nullable=True),
        sa.Column('quoted_premium', sa.Numeric(12, 2), nullable=True),
        sa.Column('quote_date', sa.Date(), nullable=True),
        sa.Column('quote_valid_until', sa.Date(), nullable=True),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='draft'),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('lob_data', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )
    with op.batch_alter_table('client_quotes', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_client_quotes_client_customer_code'), ['client_customer_code'], unique=False)
        batch_op.create_index(batch_op.f('ix_client_quotes_x_date'), ['x_date'], unique=False)
