"""Add commercial_applications table

Revision ID: 11d0ba1bb6e5
Revises: merge_heads
Create Date: 2026-01-19 09:58:53.434812

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '11d0ba1bb6e5'
down_revision = 'merge_heads'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('commercial_applications',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('client_customer_code', sa.String(length=6), nullable=False),
    sa.Column('application_type', sa.String(length=50), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=True),
    sa.Column('form_data', sa.JSON(), nullable=False),
    sa.Column('generated_document_id', sa.Integer(), nullable=True),
    sa.Column('created_by', sa.String(length=100), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), nullable=True),
    sa.Column('submitted_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['client_customer_code'], ['client.customer_code'], ),
    sa.ForeignKeyConstraint(['generated_document_id'], ['documents.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('commercial_applications', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_commercial_applications_application_type'), ['application_type'], unique=False)
        batch_op.create_index(batch_op.f('ix_commercial_applications_client_customer_code'), ['client_customer_code'], unique=False)
        batch_op.create_index(batch_op.f('ix_commercial_applications_created_at'), ['created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_commercial_applications_status'), ['status'], unique=False)


def downgrade():
    with op.batch_alter_table('commercial_applications', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_commercial_applications_status'))
        batch_op.drop_index(batch_op.f('ix_commercial_applications_created_at'))
        batch_op.drop_index(batch_op.f('ix_commercial_applications_client_customer_code'))
        batch_op.drop_index(batch_op.f('ix_commercial_applications_application_type'))

    op.drop_table('commercial_applications')
