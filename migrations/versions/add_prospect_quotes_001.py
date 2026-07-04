"""Add prospect_quotes table and do_not_solicit flag to prospects

Revision ID: add_prospect_quotes_001
Revises: seed_system_settings_001
Create Date: 2026-07-04
"""
from alembic import op
import sqlalchemy as sa

revision = 'add_prospect_quotes_001'
down_revision = 'seed_system_settings_001'
branch_labels = None
depends_on = None


def upgrade():
    # ── Add do_not_solicit to prospects ──────────────────────────────────────
    op.add_column(
        'prospects',
        sa.Column('do_not_solicit', sa.Boolean(), nullable=False, server_default='false'),
    )

    # ── Create prospect_quotes table ─────────────────────────────────────────
    op.create_table(
        'prospect_quotes',
        sa.Column('id',               sa.Integer(),     primary_key=True),
        sa.Column('prospect_id',      sa.Integer(),     nullable=False, index=True),
        sa.Column('lob',              sa.String(32),    nullable=False),
        sa.Column('x_date',           sa.Date(),        nullable=True),
        sa.Column('current_insurer',  sa.String(128),   nullable=True),
        sa.Column('current_premium',  sa.Numeric(12, 2), nullable=True),
        sa.Column('quoted_premium',   sa.Numeric(12, 2), nullable=True),
        sa.Column('quote_date',       sa.Date(),        nullable=True),
        sa.Column('quote_valid_until',sa.Date(),        nullable=True),
        sa.Column('status',           sa.String(32),    nullable=False, server_default='draft'),
        sa.Column('notes',            sa.Text(),        nullable=True),
        sa.Column('lob_data',         sa.JSON(),        nullable=True),
        sa.Column('created_at',       sa.DateTime(),    nullable=False,
                  server_default=sa.func.now()),
        sa.Column('updated_at',       sa.DateTime(),    nullable=False,
                  server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(
            ['prospect_id'], ['prospects.id'], ondelete='CASCADE'
        ),
    )
    op.create_index('ix_prospect_quotes_x_date',      'prospect_quotes', ['x_date'])
    op.create_index('ix_prospect_quotes_prospect_id', 'prospect_quotes', ['prospect_id'])


def downgrade():
    op.drop_table('prospect_quotes')
    op.drop_column('prospects', 'do_not_solicit')
