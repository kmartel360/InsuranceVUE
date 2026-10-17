"""drop deprecated account_member columns

Revision ID: a94c4e2e7017
Revises: 20261016_006
Create Date: 2026-10-17 10:07:49.426801

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'a94c4e2e7017'
down_revision = '20261016_006'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('account_members', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_account_members_customer_code'))
        batch_op.drop_constraint(batch_op.f('account_members_customer_code_fkey'), type_='foreignkey')
        batch_op.drop_column('customer_code')
        batch_op.drop_column('member_type')
        batch_op.drop_column('is_driver_only')


def downgrade():
    with op.batch_alter_table('account_members', schema=None) as batch_op:
        batch_op.add_column(sa.Column('is_driver_only', sa.BOOLEAN(), server_default=sa.text('false'), autoincrement=False, nullable=False))
        batch_op.add_column(sa.Column('member_type', sa.VARCHAR(length=16), autoincrement=False, nullable=False))
        batch_op.add_column(sa.Column('customer_code', sa.VARCHAR(length=6), autoincrement=False, nullable=True))
        batch_op.create_foreign_key(batch_op.f('account_members_customer_code_fkey'), 'account', ['customer_code'], ['customer_code'], ondelete='SET NULL')
        batch_op.create_index(batch_op.f('ix_account_members_customer_code'), ['customer_code'], unique=False)
