"""Add prospect_id to marketing_automation_log for welcome/lead-nurture automations

Revision ID: add_prospect_id_log_001
Revises: c81857469ca4
Create Date: 2026-06-04

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'add_prospect_id_log_001'
down_revision = 'c81857469ca4'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('marketing_automation_log') as batch_op:
        batch_op.add_column(
            sa.Column('prospect_id', sa.Integer(), nullable=True)
        )
        batch_op.create_foreign_key(
            'fk_automation_log_prospect_id',
            'prospects',
            ['prospect_id'], ['id'],
            ondelete='SET NULL',
        )
        batch_op.create_index('ix_marketing_automation_log_prospect_id', ['prospect_id'])


def downgrade():
    with op.batch_alter_table('marketing_automation_log') as batch_op:
        batch_op.drop_index('ix_marketing_automation_log_prospect_id')
        batch_op.drop_constraint('fk_automation_log_prospect_id', type_='foreignkey')
        batch_op.drop_column('prospect_id')
