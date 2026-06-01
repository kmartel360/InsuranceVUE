"""Add google_contact_clients junction table for multi-client Google contact links

Revision ID: gc_clients_001
Revises: add_prospect_id_log_001
Create Date: 2026-06-01

"""
from alembic import op
import sqlalchemy as sa


revision = 'gc_clients_001'
down_revision = 'add_prospect_id_log_001'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'google_contact_clients',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('google_contact_id', sa.Integer,
                  sa.ForeignKey('google_contact.id', ondelete='CASCADE'),
                  nullable=False, index=True),
        sa.Column('customer_code', sa.String(6),
                  sa.ForeignKey('client.customer_code', ondelete='CASCADE'),
                  nullable=False, index=True),
        sa.Column('label', sa.String(64), nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False,
                  server_default=sa.func.now()),
        sa.UniqueConstraint('google_contact_id', 'customer_code',
                            name='uq_gc_client_link'),
    )

    # Back-fill the junction table from existing matched_client_id links
    op.execute("""
        INSERT INTO google_contact_clients (google_contact_id, customer_code, created_at)
        SELECT id, matched_client_id, NOW()
        FROM google_contact
        WHERE matched_client_id IS NOT NULL
          AND match_status = 'approved'
        ON CONFLICT DO NOTHING
    """)


def downgrade():
    op.drop_table('google_contact_clients')
