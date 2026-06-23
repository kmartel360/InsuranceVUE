"""add policy_type to document_templates

Revision ID: 20260623_002
Revises: 20260623_001
Create Date: 2026-06-23 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '20260623_002'
down_revision = '20260623_001'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('document_templates', schema=None) as batch_op:
        batch_op.add_column(sa.Column('policy_type', sa.String(length=50), nullable=True))


def downgrade():
    with op.batch_alter_table('document_templates', schema=None) as batch_op:
        batch_op.drop_column('policy_type')
