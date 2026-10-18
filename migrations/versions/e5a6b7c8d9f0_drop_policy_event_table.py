"""Phase C final step: drop legacy policy_event table

PolicyEvent was fully superseded by PolicyTransaction during the Phase C
cutover (see d4c9f1a7b2e3). All FKs that used to reference policy_event
have already been repointed to policy_transactions, EXCEPT one leftover:
`commission_calculations.policy_event_id` still had a live FK constraint
pointing at policy_event in the DB even though the ORM model
(CommissionCalculation.policy_event_id) was already changed to a plain
non-FK historical column during the Phase C cutover — that FK constraint
itself was never dropped. This table is now dead data and safe to drop,
once that leftover constraint is dropped first.

NOTE: This migration is destructive and irreversible in practice (the
downgrade() recreates the table/columns/FKs but CANNOT restore the data).
Do not apply until a verified backup of policy_event exists, and only
after explicit user confirmation.

Revision ID: e5a6b7c8d9f0
Revises: d4c9f1a7b2e3
Create Date: 2026-10-18
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e5a6b7c8d9f0'
down_revision = 'd4c9f1a7b2e3'
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint(
        'commission_calculations_policy_event_id_fkey',
        'commission_calculations',
        type_='foreignkey',
    )
    op.drop_table('policy_event')


def downgrade():
    # Recreates the table structure only — data is NOT restored.
    op.create_table(
        'policy_event',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('policy_id', sa.Integer(), nullable=False),
        sa.Column('client_customer_code', sa.String(), nullable=True),
        sa.Column('policy_number', sa.String(), nullable=True),
        sa.Column('transaction_type', sa.String(), nullable=True),
        sa.Column('start_date', sa.Date(), nullable=True),
        sa.Column('expiry_date', sa.Date(), nullable=True),
        sa.Column('transaction_date', sa.Date(), nullable=True),
        sa.Column('line_of_business_id', sa.Integer(), nullable=True),
        sa.Column('insurance_company_id', sa.Integer(), nullable=True),
        sa.Column('premium', sa.Numeric(), nullable=True),
        sa.Column('commission_rate', sa.Numeric(), nullable=True),
        sa.Column('actual_commission', sa.Numeric(), nullable=True),
        sa.Column('statement_month', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.Column('commission_calculation_id', sa.Integer(), nullable=True),
        sa.Column('processed_by_user_id', sa.Integer(), nullable=True),
        sa.Column('commission_agreement_id', sa.Integer(), nullable=True),
        sa.Column('transaction_category', sa.String(), nullable=True),
        sa.Column('branch_id', sa.Integer(), nullable=True),
        sa.Column('writing_user_id', sa.Integer(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('reconciled', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('reconciled_at', sa.DateTime(), nullable=True),
        sa.Column('reconciled_by', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['policy_id'], ['policy.id'], name='policy_event_policy_id_fkey'),
        sa.ForeignKeyConstraint(['client_customer_code'], ['account.customer_code'], name='policy_event_client_customer_code_fkey'),
        sa.ForeignKeyConstraint(['line_of_business_id'], ['policy_type.id'], name='policy_event_line_of_business_id_fkey'),
        sa.ForeignKeyConstraint(['insurance_company_id'], ['insurance_company.id'], name='policy_event_insurance_company_id_fkey'),
        sa.ForeignKeyConstraint(['commission_calculation_id'], ['commission_calculations.id'], name='policy_event_commission_calculation_id_fkey'),
        sa.ForeignKeyConstraint(['processed_by_user_id'], ['users.id'], name='policy_event_processed_by_user_id_fkey'),
        sa.ForeignKeyConstraint(['commission_agreement_id'], ['commission_company_agreements.id'], name='policy_event_commission_agreement_id_fkey', ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], name='policy_event_branch_id_fkey', ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['writing_user_id'], ['users.id'], name='policy_event_writing_user_id_fkey', ondelete='SET NULL'),
    )
    op.create_foreign_key(
        'commission_calculations_policy_event_id_fkey',
        'commission_calculations', 'policy_event',
        ['policy_event_id'], ['id'],
    )
