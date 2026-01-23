"""merge certificate fields migration

Revision ID: 803a541a4769
Revises: 11d0ba1bb6e5, add_cert_fields_20260123
Create Date: 2026-01-23 11:59:00.359305

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '803a541a4769'
down_revision = ('11d0ba1bb6e5', 'add_cert_fields_20260123')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
