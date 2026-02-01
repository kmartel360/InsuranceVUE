"""Add client_activities table

Revision ID: 611dda55b8ea
Revises: 931429775e21
Create Date: 2026-02-01 15:06:00.484064

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '611dda55b8ea'
down_revision = '931429775e21'
branch_labels = None
depends_on = None


def upgrade():
    # Create client_activities table
    op.create_table(
        'client_activities',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('activity_type', sa.String(50), nullable=False),
        sa.Column('source', sa.String(20), nullable=False),
        sa.Column('title', sa.String(256), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('priority', sa.String(20), nullable=False),
        sa.Column('client_customer_code', sa.String(50), nullable=False),
        sa.Column('related_policy_id', sa.Integer(), nullable=True),
        sa.Column('related_document_id', sa.Integer(), nullable=True),
        sa.Column('created_by_user_id', sa.Integer(), nullable=True),
        sa.Column('assigned_to_user_id', sa.Integer(), nullable=True),
        sa.Column('closed_at', sa.DateTime(), nullable=True),
        sa.Column('closed_by_user_id', sa.Integer(), nullable=True),
        sa.Column('follow_up_date', sa.Date(), nullable=True),
        sa.Column('reminder_sent', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['client_customer_code'], ['client.customer_code'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['related_policy_id'], ['policies.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['related_document_id'], ['documents.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['created_by_user_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['assigned_to_user_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['closed_by_user_id'], ['users.id'], ondelete='SET NULL'),
    )
    
    # Create indexes
    op.create_index('ix_client_activities_client_customer_code', 'client_activities', ['client_customer_code'])
    op.create_index('ix_client_activities_status', 'client_activities', ['status'])
    op.create_index('ix_client_activities_follow_up_date', 'client_activities', ['follow_up_date'])
    op.create_index('ix_client_activities_created_at', 'client_activities', ['created_at'])


def downgrade():
    # Drop indexes
    op.drop_index('ix_client_activities_created_at', table_name='client_activities')
    op.drop_index('ix_client_activities_follow_up_date', table_name='client_activities')
    op.drop_index('ix_client_activities_status', table_name='client_activities')
    op.drop_index('ix_client_activities_client_customer_code', table_name='client_activities')
    
    # Drop table
    op.drop_table('client_activities')
