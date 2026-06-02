"""Add google_contact_id to client_contacts table

Revision ID: client_contacts_gc_link_001
Revises: gc_best_candidate_001
Create Date: 2026-06-02
"""
from alembic import op
import sqlalchemy as sa

revision = 'client_contacts_gc_link_001'
down_revision = 'gc_best_candidate_001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'client_contacts',
        sa.Column(
            'google_contact_id',
            sa.Integer,
            sa.ForeignKey('google_contact.id', ondelete='SET NULL'),
            nullable=True,
        ),
    )


def downgrade():
    op.drop_column('client_contacts', 'google_contact_id')
