"""add google_contact table

Revision ID: a3f812c9d4e1
Revises: 10406493274e
Create Date: 2026-05-29

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'a3f812c9d4e1'
down_revision = '10406493274e'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'google_contact',
        sa.Column('id',                   sa.Integer(),     nullable=False),
        sa.Column('user_id',              sa.Integer(),     nullable=False),
        sa.Column('google_resource_name', sa.String(256),   nullable=False),
        sa.Column('display_name',         sa.String(256),   nullable=True),
        sa.Column('given_name',           sa.String(128),   nullable=True),
        sa.Column('family_name',          sa.String(128),   nullable=True),
        sa.Column('organization',         sa.String(256),   nullable=True),
        sa.Column('photo_url',            sa.String(512),   nullable=True),
        sa.Column('emails',               sa.JSON(),        nullable=True),
        sa.Column('phone_numbers',        sa.JSON(),        nullable=True),
        sa.Column('synced_at',            sa.DateTime(),    nullable=True),
        sa.Column('match_status',         sa.String(32),    nullable=False, server_default='pending'),
        sa.Column('match_score',          sa.Float(),       nullable=True),
        sa.Column('matched_client_id',    sa.String(6),     nullable=True),
        sa.Column('created_at',           sa.DateTime(),    nullable=False),
        sa.Column('updated_at',           sa.DateTime(),    nullable=False),
        sa.ForeignKeyConstraint(['user_id'],           ['users.id'],            ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['matched_client_id'], ['client.customer_code'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'google_resource_name', name='uq_google_contact_user_resource'),
    )
    op.create_index('ix_google_contact_user_id',         'google_contact', ['user_id'])
    op.create_index('ix_google_contact_match_status',    'google_contact', ['match_status'])
    op.create_index('ix_google_contact_matched_client',  'google_contact', ['matched_client_id'])


def downgrade():
    op.drop_index('ix_google_contact_matched_client', table_name='google_contact')
    op.drop_index('ix_google_contact_match_status',   table_name='google_contact')
    op.drop_index('ix_google_contact_user_id',        table_name='google_contact')
    op.drop_table('google_contact')
