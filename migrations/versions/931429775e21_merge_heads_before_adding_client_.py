"""Merge heads before adding client activities

Revision ID: 931429775e21
Revises: 552b1c8168da, 7845c005195a
Create Date: 2026-02-01 11:43:00.713608

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '931429775e21'
down_revision = ('552b1c8168da', '7845c005195a')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
