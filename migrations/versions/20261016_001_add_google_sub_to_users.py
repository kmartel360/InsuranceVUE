"""Add google_sub column to users (Sign in with Google — explicit link only).

Revision ID: 20261016_001
Revises: seed_system_timezone_001
Create Date: 2026-10-16

Separate from the existing google_calendar_* columns (Calendar/Contacts
integration tokens) — google_sub is the stable Google account identifier
used only for login, set via an explicit "Connect" action in Account
Settings while already authenticated. Unique + nullable: most users will
never link it.
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers
revision = '20261016_001'
down_revision = 'seed_system_timezone_001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('users', sa.Column('google_sub', sa.String(length=255), nullable=True))
    op.add_column('users', sa.Column('google_login_email', sa.String(length=256), nullable=True))
    op.create_index('ix_users_google_sub', 'users', ['google_sub'], unique=True)


def downgrade():
    op.drop_index('ix_users_google_sub', table_name='users')
    op.drop_column('users', 'google_login_email')
    op.drop_column('users', 'google_sub')
