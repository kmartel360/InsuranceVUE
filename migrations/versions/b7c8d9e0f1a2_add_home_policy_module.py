"""Add standalone Home Policy quote-shell module

Mirrors the Auto Policy module's architecture (see
design_docs/auto_policy/AUTO_POLICY_MODULE_AUDIT.md) so both line-of-business
modules share the same workflow shape: a standalone pre-bind `home_policy`
quote shell (branch_id + optimistic-locking version + policy_status +
linked_policy_id), with `home_policy_details` / `home_policy_change_log`
re-pointed to hang off it instead of directly off `policy_term`.

Existing data: `home_policy_details` previously attached 1:1 to an
already-bound `policy_term` row with no quote-shell concept at all. This
migration backfills one `home_policy` shell per existing
`home_policy_details` row (policy_status='active', linked_policy_id = the
policy_term it was attached to, insured_name/branch_id/basic fields pulled
from that policy_term + its account), then re-points both child tables'
FK to the new shell's id.

Revision ID: b7c8d9e0f1a2
Revises: f4a5b6c7d8e9
Create Date: 2026-10-18
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b7c8d9e0f1a2'
down_revision = 'f4a5b6c7d8e9'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'home_policy',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('policy_number', sa.String(64), nullable=False),
        sa.Column('insured_name', sa.String(255), nullable=False),
        sa.Column('insurer_name', sa.String(255)),
        sa.Column('insurance_company_id', sa.Integer, sa.ForeignKey('insurance_company.id', ondelete='SET NULL'), nullable=True),
        sa.Column('broker_name', sa.String(255)),
        sa.Column('broker_branch', sa.String(100)),
        sa.Column('start_date', sa.Date, nullable=False),
        sa.Column('expiry_date', sa.Date),
        sa.Column('premium', sa.Numeric(12, 2)),
        sa.Column('policy_status', sa.String(20), nullable=False, server_default='active'),
        sa.Column('notes', sa.Text),
        sa.Column('linked_policy_id', sa.Integer, sa.ForeignKey('policy_term.id', ondelete='SET NULL'), nullable=True),
        sa.Column('client_customer_code', sa.String(6), nullable=True),
        sa.Column('branch_id', sa.Integer, sa.ForeignKey('branches.id', ondelete='SET NULL'), nullable=True),
        sa.Column('_version', sa.Integer, nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime, nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_home_policy_policy_number', 'home_policy', ['policy_number'])
    op.create_index('ix_home_policy_branch_id', 'home_policy', ['branch_id'])

    # Backfill: one HomePolicy shell per existing (already-bound) home policy.
    op.execute("""
        INSERT INTO home_policy
            (policy_number, insured_name, insurance_company_id, start_date, expiry_date,
             premium, policy_status, linked_policy_id, client_customer_code, branch_id,
             _version, created_at, updated_at)
        SELECT
            pt.policy_number,
            COALESCE(NULLIF(a.name, ''), 'Unknown'),
            pt.insurance_company_id,
            pt.start_date,
            pt.expiry_date,
            COALESCE(pt.latest_premium, pt.premium),
            'active',
            pt.id,
            pt.client_customer_code,
            pt.branch_id,
            1,
            now(),
            now()
        FROM home_policy_details hpd
        JOIN policy_term pt ON pt.id = hpd.policy_id
        LEFT JOIN account a ON a.customer_code = pt.client_customer_code
    """)

    # Re-point home_policy_details off the new shell instead of policy_term directly.
    op.add_column('home_policy_details', sa.Column('home_policy_id', sa.Integer(), nullable=True))
    op.execute("""
        UPDATE home_policy_details hpd
        SET home_policy_id = hp.id
        FROM home_policy hp
        WHERE hp.linked_policy_id = hpd.policy_id
    """)
    op.drop_constraint('home_policy_details_policy_id_fkey', 'home_policy_details', type_='foreignkey')
    op.drop_index('ix_home_policy_details_policy_id', table_name='home_policy_details')
    op.drop_column('home_policy_details', 'policy_id')
    op.alter_column('home_policy_details', 'home_policy_id', nullable=False)
    op.create_index('ix_home_policy_details_home_policy_id', 'home_policy_details', ['home_policy_id'], unique=True)
    op.create_foreign_key(
        'fk_home_policy_details_home_policy_id', 'home_policy_details', 'home_policy',
        ['home_policy_id'], ['id'], ondelete='CASCADE',
    )

    # Re-point home_policy_change_log the same way (no existing rows to backfill today).
    op.add_column('home_policy_change_log', sa.Column('home_policy_id', sa.Integer(), nullable=True))
    op.execute("""
        UPDATE home_policy_change_log hcl
        SET home_policy_id = hp.id
        FROM home_policy hp
        WHERE hp.linked_policy_id = hcl.policy_id
    """)
    op.drop_constraint('home_policy_change_log_policy_id_fkey', 'home_policy_change_log', type_='foreignkey')
    op.drop_index('ix_home_policy_change_log_policy_id', table_name='home_policy_change_log')
    op.drop_column('home_policy_change_log', 'policy_id')
    op.alter_column('home_policy_change_log', 'home_policy_id', nullable=False)
    op.create_index('ix_home_policy_change_log_home_policy_id', 'home_policy_change_log', ['home_policy_id'])
    op.create_foreign_key(
        'fk_home_policy_change_log_home_policy_id', 'home_policy_change_log', 'home_policy',
        ['home_policy_id'], ['id'], ondelete='CASCADE',
    )


def downgrade():
    op.drop_constraint('fk_home_policy_change_log_home_policy_id', 'home_policy_change_log', type_='foreignkey')
    op.drop_index('ix_home_policy_change_log_home_policy_id', table_name='home_policy_change_log')
    op.add_column('home_policy_change_log', sa.Column('policy_id', sa.Integer(), nullable=True))
    op.execute("""
        UPDATE home_policy_change_log hcl
        SET policy_id = hp.linked_policy_id
        FROM home_policy hp
        WHERE hp.id = hcl.home_policy_id
    """)
    op.alter_column('home_policy_change_log', 'policy_id', nullable=False)
    op.create_index('ix_home_policy_change_log_policy_id', 'home_policy_change_log', ['policy_id'])
    op.create_foreign_key(
        'home_policy_change_log_policy_id_fkey', 'home_policy_change_log', 'policy_term',
        ['policy_id'], ['id'], ondelete='CASCADE',
    )
    op.drop_column('home_policy_change_log', 'home_policy_id')

    op.drop_constraint('fk_home_policy_details_home_policy_id', 'home_policy_details', type_='foreignkey')
    op.drop_index('ix_home_policy_details_home_policy_id', table_name='home_policy_details')
    op.add_column('home_policy_details', sa.Column('policy_id', sa.Integer(), nullable=True))
    op.execute("""
        UPDATE home_policy_details hpd
        SET policy_id = hp.linked_policy_id
        FROM home_policy hp
        WHERE hp.id = hpd.home_policy_id
    """)
    op.alter_column('home_policy_details', 'policy_id', nullable=False)
    op.create_index('ix_home_policy_details_policy_id', 'home_policy_details', ['policy_id'], unique=True)
    op.create_foreign_key(
        'home_policy_details_policy_id_fkey', 'home_policy_details', 'policy_term',
        ['policy_id'], ['id'], ondelete='CASCADE',
    )
    op.drop_column('home_policy_details', 'home_policy_id')

    op.drop_index('ix_home_policy_branch_id', table_name='home_policy')
    op.drop_index('ix_home_policy_policy_number', table_name='home_policy')
    op.drop_table('home_policy')
