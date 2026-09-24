"""Marketing Phase 1: drop dead Prospect/ProspectQuote tables, add send-queue columns

Drops the unused ``prospects``/``prospect_quotes`` tables (superseded entirely by
Account.is_prospect + ClientQuote — confirmed zero backend references), drops the
now-dangling ``prospect_id`` FK column on ``marketing_automation_log``, and adds
``body``/``sent_by`` to ``marketing_email_send`` so queued emails can be reviewed
and copied into a mail client rather than auto-sent via SMTP.

Revision ID: marketing_phase1_001
Revises: policy_event_reconciled_001
Create Date: 2026-09-24 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'marketing_phase1_001'
down_revision = 'policy_event_reconciled_001'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('marketing_automation_log', schema=None) as batch_op:
        batch_op.drop_column('prospect_id')

    with op.batch_alter_table('marketing_email_send', schema=None) as batch_op:
        batch_op.add_column(sa.Column('body', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('sent_by', sa.String(length=256), nullable=True))

    op.drop_table('prospect_quotes')
    op.drop_table('prospects')


def downgrade():
    op.create_table(
        'prospects',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('brokerage_id', sa.Integer(), sa.ForeignKey('brokerages.id', ondelete='SET NULL'), nullable=True, index=True),
        sa.Column('branch_id', sa.Integer(), sa.ForeignKey('branches.id', ondelete='SET NULL'), nullable=True, index=True),
        sa.Column('assigned_user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True, index=True),
        sa.Column('customer_type', sa.String(length=16), nullable=False, server_default='personal'),
        sa.Column('first_name', sa.String(length=64)),
        sa.Column('last_name', sa.String(length=64)),
        sa.Column('company_name', sa.String(length=128)),
        sa.Column('phones', sa.JSON()),
        sa.Column('emails', sa.JSON()),
        sa.Column('address', sa.String(length=512)),
        sa.Column('city', sa.String(length=128)),
        sa.Column('province', sa.String(length=64)),
        sa.Column('postal_code', sa.String(length=32)),
        sa.Column('source', sa.String(length=64)),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='new'),
        sa.Column('lines_of_business_interest', sa.JSON()),
        sa.Column('estimated_annual_premium', sa.Numeric(12, 2)),
        sa.Column('notes', sa.Text()),
        sa.Column('follow_up_date', sa.Date()),
        sa.Column('converted_at', sa.DateTime()),
        sa.Column('converted_client_code', sa.String(length=6), sa.ForeignKey('account.customer_code', ondelete='SET NULL'), nullable=True),
        sa.Column('do_not_solicit', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )
    op.create_table(
        'prospect_quotes',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('prospect_id', sa.Integer(), sa.ForeignKey('prospects.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('lob', sa.String(length=32), nullable=False),
        sa.Column('x_date', sa.Date(), index=True),
        sa.Column('current_insurer', sa.String(length=128)),
        sa.Column('current_premium', sa.Numeric(12, 2)),
        sa.Column('quoted_premium', sa.Numeric(12, 2)),
        sa.Column('quote_date', sa.Date()),
        sa.Column('quote_valid_until', sa.Date()),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='draft'),
        sa.Column('notes', sa.Text()),
        sa.Column('lob_data', sa.JSON()),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )

    with op.batch_alter_table('marketing_email_send', schema=None) as batch_op:
        batch_op.drop_column('sent_by')
        batch_op.drop_column('body')

    with op.batch_alter_table('marketing_automation_log', schema=None) as batch_op:
        batch_op.add_column(sa.Column('prospect_id', sa.Integer(), sa.ForeignKey('prospects.id', ondelete='SET NULL'), nullable=True, index=True))
