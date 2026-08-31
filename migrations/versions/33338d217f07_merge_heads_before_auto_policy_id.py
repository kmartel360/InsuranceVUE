"""merge heads before auto_policy_id

Revision ID: 33338d217f07
Revises: add_auto_policy_insurer_fk_001, policy_transaction_rewrite_001
Create Date: 2026-08-30 22:18:41.118068

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '33338d217f07'
down_revision = ('add_auto_policy_insurer_fk_001', 'policy_transaction_rewrite_001')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
