"""add_phones_and_emails_to_client

Revision ID: 7845c005195a
Revises: eec4da0fd036
Create Date: 2026-01-28 14:55:13.143608

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '7845c005195a'
down_revision = 'eec4da0fd036'
branch_labels = None
depends_on = None


def upgrade():
    # Add phones and emails columns to client table
    op.add_column('client', sa.Column('phones', sa.JSON(), nullable=True))
    op.add_column('client', sa.Column('emails', sa.JSON(), nullable=True))


def downgrade():
    # Remove phones and emails columns
    op.drop_column('client', 'emails')
    op.drop_column('client', 'phones')
