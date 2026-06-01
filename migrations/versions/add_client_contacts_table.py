"""Add client_contacts table for multi-contact support on commercial clients

Revision ID: client_contacts_001
Revises: gc_clients_001
Create Date: 2026-06-01
"""
from alembic import op
import sqlalchemy as sa

revision = 'client_contacts_001'
down_revision = 'gc_clients_001'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'client_contacts',
        sa.Column('id',            sa.Integer(),      nullable=False, primary_key=True),
        sa.Column('customer_code', sa.String(6),      nullable=False),
        sa.Column('first_name',    sa.String(64),     nullable=False),
        sa.Column('last_name',     sa.String(64),     nullable=True),
        sa.Column('role',          sa.String(128),    nullable=True),
        sa.Column('phone',         sa.String(64),     nullable=True),
        sa.Column('email',         sa.String(256),    nullable=True),
        sa.Column('is_primary',    sa.Boolean(),      nullable=False, server_default=sa.false()),
        sa.Column('notes',         sa.Text(),         nullable=True),
        sa.Column('created_at',    sa.DateTime(),     nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at',    sa.DateTime(),     nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ['customer_code'], ['client.customer_code'],
            name='fk_client_contacts_customer_code',
            ondelete='CASCADE',
        ),
    )
    op.create_index('ix_client_contacts_customer_code', 'client_contacts', ['customer_code'])

    # Migrate the legacy Client.contact string into the new table as primary contacts
    op.execute("""
        INSERT INTO client_contacts (customer_code, first_name, last_name, is_primary, created_at, updated_at)
        SELECT
            customer_code,
            -- Split "First Last" on first space; put everything after in last_name
            CASE WHEN strpos(contact, ' ') > 0
                 THEN left(contact, strpos(contact, ' ') - 1)
                 ELSE contact
            END AS first_name,
            CASE WHEN strpos(contact, ' ') > 0
                 THEN substring(contact FROM strpos(contact, ' ') + 1)
                 ELSE NULL
            END AS last_name,
            TRUE AS is_primary,
            now(),
            now()
        FROM client
        WHERE contact IS NOT NULL AND trim(contact) <> ''
    """)


def downgrade():
    op.drop_index('ix_client_contacts_customer_code', table_name='client_contacts')
    op.drop_table('client_contacts')
