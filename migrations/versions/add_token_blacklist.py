"""Add token_blacklist table for server-side JWT revocation

Revision ID: add_token_blacklist
Revises: add_lob_coverage_type
Create Date: 2026-02-23
"""
from alembic import op
import sqlalchemy as sa

revision = 'add_token_blacklist'
down_revision = 'add_lob_coverage_type'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'token_blacklist',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('jti', sa.String(36), nullable=False),
        sa.Column('user_id', sa.Integer, sa.ForeignKey('users.id'), nullable=False),
        sa.Column('revoked_at', sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.Column('expires_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_token_blacklist_jti', 'token_blacklist', ['jti'], unique=True)
    op.create_index('ix_token_blacklist_user_id', 'token_blacklist', ['user_id'])


def downgrade():
    op.drop_index('ix_token_blacklist_user_id', table_name='token_blacklist')
    op.drop_index('ix_token_blacklist_jti', table_name='token_blacklist')
    op.drop_table('token_blacklist')
