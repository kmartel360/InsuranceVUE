"""Add prospect_quotes table and do_not_solicit flag to prospects

Revision ID: add_prospect_quotes_001
Revises: seed_system_settings_001
Create Date: 2026-07-04
"""
from alembic import op
import sqlalchemy as sa

revision = 'add_prospect_quotes_001'
down_revision = '20260623_002'
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = inspector.get_table_names()

    # ── Add do_not_solicit to prospects ──────────────────────────────────────
    existing_cols = [c['name'] for c in inspector.get_columns('prospects')]
    if 'do_not_solicit' not in existing_cols:
        op.add_column(
            'prospects',
            sa.Column('do_not_solicit', sa.Boolean(), nullable=False, server_default='false'),
        )

    # ── Create prospect_quotes table ─────────────────────────────────────────
    if 'prospect_quotes' not in existing_tables:
        op.create_table(
            'prospect_quotes',
            sa.Column('id',               sa.Integer(),     primary_key=True),
            sa.Column('prospect_id',      sa.Integer(),     nullable=False),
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
                      server_default=sa.func.now()),
            sa.ForeignKeyConstraint(
                ['prospect_id'], ['prospects.id'], ondelete='CASCADE'
            ),
        )

    # ── Indexes (create only if absent) ──────────────────────────────────────
    existing_indexes = {
        ix['name']
        for ix in inspector.get_indexes('prospect_quotes')
    } if 'prospect_quotes' in inspector.get_table_names() else set()

    if 'ix_prospect_quotes_x_date' not in existing_indexes:
        op.create_index('ix_prospect_quotes_x_date',      'prospect_quotes', ['x_date'])
    if 'ix_prospect_quotes_prospect_id' not in existing_indexes:
        op.create_index('ix_prospect_quotes_prospect_id', 'prospect_quotes', ['prospect_id'])


def downgrade():
    op.drop_table('prospect_quotes')
    op.drop_column('prospects', 'do_not_solicit')
