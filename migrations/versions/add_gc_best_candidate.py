"""Add best_candidate_id to google_contact for potential match display

Revision ID: gc_best_candidate_001
Revises: client_contacts_001
Create Date: 2026-06-01
"""
from alembic import op
import sqlalchemy as sa

revision = 'gc_best_candidate_001'
down_revision = 'client_contacts_001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'google_contact',
        sa.Column(
            'best_candidate_id',
            sa.String(6),
            sa.ForeignKey('client.customer_code', ondelete='SET NULL'),
            nullable=True,
        ),
    )


def downgrade():
    op.drop_column('google_contact', 'best_candidate_id')
