"""add renewal_status to policy

Revision ID: 20260512_001
Revises: 3a09b06d44d7
Create Date: 2026-05-12

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '20260512_001'
down_revision = '3a09b06d44d7'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('policy', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                'renewal_status',
                sa.String(length=20),
                nullable=False,
                server_default='pending',
            )
        )


def downgrade():
    with op.batch_alter_table('policy', schema=None) as batch_op:
        batch_op.drop_column('renewal_status')
