"""LineOfBusiness rename and agreement fields

- Add is_active to policy_type table
- Make commission_rate nullable on policy_type
- Rename policy_type_id → line_of_business_id in commission_company_agreements
- Add label column to commission_company_agreements
- Make transaction_types nullable in commission_company_agreements
- Add commission_agreement_id FK to policy table
- Add commission_agreement_id FK to policy_event table

Revision ID: 20260301_lob_rename
Revises: 20260217_003_modify_existing_tables
Create Date: 2026-03-01
"""

from alembic import op
import sqlalchemy as sa
from decimal import Decimal

# revision identifiers
revision = '20260301_lob_rename'
down_revision = 'modify_existing_001'
branch_labels = None
depends_on = None


def upgrade():
    # --- policy_type table ---
    op.add_column('policy_type',
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1')
    )
    op.alter_column('policy_type', 'commission_rate',
        existing_type=sa.Numeric(5, 4),
        nullable=True
    )

    # --- commission_company_agreements table ---
    # Rename policy_type_id → line_of_business_id
    op.alter_column('commission_company_agreements', 'policy_type_id',
        new_column_name='line_of_business_id',
        existing_type=sa.Integer(),
        existing_nullable=False
    )
    # Add label column
    op.add_column('commission_company_agreements',
        sa.Column('label', sa.String(100), nullable=True)
    )
    # Make transaction_types nullable
    op.alter_column('commission_company_agreements', 'transaction_types',
        existing_type=sa.String(100),
        nullable=True
    )

    # --- policy table ---
    op.add_column('policy',
        sa.Column('commission_agreement_id', sa.Integer(),
                  sa.ForeignKey('commission_company_agreements.id', ondelete='SET NULL'),
                  nullable=True)
    )
    op.create_index('ix_policy_commission_agreement_id',
                    'policy', ['commission_agreement_id'])

    # --- policy_event table ---
    op.add_column('policy_event',
        sa.Column('commission_agreement_id', sa.Integer(),
                  sa.ForeignKey('commission_company_agreements.id', ondelete='SET NULL'),
                  nullable=True)
    )
    op.create_index('ix_policy_event_commission_agreement_id',
                    'policy_event', ['commission_agreement_id'])

    # --- Seed clean LOB records (insert-or-ignore) ---
    lob_table = sa.table('policy_type',
        sa.column('name', sa.String),
        sa.column('commission_rate', sa.Numeric),
        sa.column('is_active', sa.Boolean),
    )
    seed_lobs = [
        {'name': 'Commercial', 'commission_rate': None, 'is_active': True},
        {'name': 'Auto',       'commission_rate': None, 'is_active': True},
        {'name': 'Home',       'commission_rate': None, 'is_active': True},
        {'name': 'Fleet',      'commission_rate': None, 'is_active': True},
        {'name': 'Boat',       'commission_rate': None, 'is_active': True},
        {'name': 'Rental',     'commission_rate': None, 'is_active': True},
        {'name': 'Garage',     'commission_rate': None, 'is_active': True},
    ]
    conn = op.get_bind()
    for lob in seed_lobs:
        existing = conn.execute(
            sa.text("SELECT id FROM policy_type WHERE name = :name"),
            {'name': lob['name']}
        ).fetchone()
        if not existing:
            conn.execute(lob_table.insert().values(**lob))


def downgrade():
    # Remove commission_agreement_id from policy_event
    op.drop_index('ix_policy_event_commission_agreement_id', table_name='policy_event')
    op.drop_column('policy_event', 'commission_agreement_id')

    # Remove commission_agreement_id from policy
    op.drop_index('ix_policy_commission_agreement_id', table_name='policy')
    op.drop_column('policy', 'commission_agreement_id')

    # Revert commission_company_agreements
    op.alter_column('commission_company_agreements', 'transaction_types',
        existing_type=sa.String(100),
        nullable=False
    )
    op.drop_column('commission_company_agreements', 'label')
    op.alter_column('commission_company_agreements', 'line_of_business_id',
        new_column_name='policy_type_id',
        existing_type=sa.Integer(),
        existing_nullable=False
    )

    # Revert policy_type
    op.alter_column('policy_type', 'commission_rate',
        existing_type=sa.Numeric(5, 4),
        nullable=False
    )
    op.drop_column('policy_type', 'is_active')
