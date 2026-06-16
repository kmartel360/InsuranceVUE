"""Rename client table to account

The 'client' table better represents an insurance account (a household or
business entity) rather than a CRM contact. Renaming to 'account' makes the
domain model clearer.  The SQLAlchemy model class remains named Client for
backward compatibility; only __tablename__ changes.

Revision ID: 20260616_002
Revises: 20260616_001
Create Date: 2026-06-16
"""
from alembic import op
import sqlalchemy as sa

revision = '20260616_002'
down_revision = '20260616_001'
branch_labels = None
depends_on = None


def upgrade():
    # Rename the table
    op.rename_table('client', 'account')

    # Rename sequences (PostgreSQL auto-creates none for this table since PK is a string,
    # but rename any dependent indexes that embed the old table name)
    # Indexes are renamed automatically by PostgreSQL when the table is renamed.


def downgrade():
    op.rename_table('account', 'client')
