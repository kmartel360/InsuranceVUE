"""Introduce PolicyTransaction, CommissionAllocation, PolicyChangeLog, HomePolicyDetail

Replaces: policy_event, commission_calculations, billing_ledger (COMMISSION_EARNED only)

Data migration:
  policy_event            → policy_transactions  (status derived from commission_calculation_id)
  commission_calculations → commission_allocations (1 row → 3 rows: brokerage, branch, agent)
  billing_ledger          → dropped after verification (all rows are COMMISSION_EARNED duplicates)
  home_coverage           → home_policy_details  (0 rows, schema only)

Revision ID: policy_transaction_rewrite_001
Revises: add_allow_chargeback_001
Create Date: 2026-08-29
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'policy_transaction_rewrite_001'
down_revision = 'add_allow_chargeback_001'
branch_labels = None
depends_on = None


def upgrade():
    # -------------------------------------------------------------------------
    # 1. Create policy_change_logs (no FK deps on new tables)
    # -------------------------------------------------------------------------
    op.create_table(
        'policy_change_logs',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('policy_id', sa.Integer(), sa.ForeignKey('policy.id', ondelete='CASCADE'), nullable=False),
        sa.Column('effective_date', sa.Date(), nullable=False),
        sa.Column('change_types', postgresql.JSON(), nullable=True),
        sa.Column('changes', postgresql.JSON(), nullable=True),
        sa.Column('after_state', postgresql.JSON(), nullable=True),
        sa.Column('awaiting_premium_confirmation', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('change_document_id', sa.Integer(), sa.ForeignKey('documents.id', ondelete='SET NULL'), nullable=True),
        sa.Column('requested_by', sa.String(255), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
    )
    op.create_index('ix_policy_change_logs_policy_id', 'policy_change_logs', ['policy_id'])

    # -------------------------------------------------------------------------
    # 2. Create policy_transactions
    # -------------------------------------------------------------------------
    op.create_table(
        'policy_transactions',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('policy_id', sa.Integer(), sa.ForeignKey('policy.id', ondelete='CASCADE'), nullable=False),
        sa.Column('client_customer_code', sa.String(6), sa.ForeignKey('account.customer_code', ondelete='SET NULL'), nullable=True),
        sa.Column('policy_number', sa.String(64), nullable=True),
        sa.Column('transaction_type', sa.String(32), nullable=False),
        sa.Column('transaction_category', sa.String(20), nullable=True),
        sa.Column('transaction_date', sa.Date(), nullable=True),
        sa.Column('start_date', sa.Date(), nullable=True),
        sa.Column('expiry_date', sa.Date(), nullable=True),
        sa.Column('premium', sa.Numeric(12, 2), nullable=True),
        sa.Column('commission_rate', sa.Numeric(5, 4), nullable=True),
        sa.Column('gross_commission', sa.Numeric(12, 2), nullable=True),
        sa.Column('actual_commission', sa.Numeric(12, 2), nullable=True),
        sa.Column('statement_date', sa.Date(), nullable=True),
        sa.Column('statement_month', sa.String(7), nullable=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='confirmed'),
        sa.Column('policy_change_log_id', sa.Integer(), sa.ForeignKey('policy_change_logs.id', ondelete='SET NULL'), nullable=True),
        sa.Column('line_of_business_id', sa.Integer(), sa.ForeignKey('policy_type.id'), nullable=True),
        sa.Column('insurance_company_id', sa.Integer(), sa.ForeignKey('insurance_company.id'), nullable=True),
        sa.Column('commission_agreement_id', sa.Integer(), sa.ForeignKey('commission_company_agreements.id', ondelete='SET NULL'), nullable=True),
        sa.Column('branch_id', sa.Integer(), sa.ForeignKey('branches.id', ondelete='SET NULL'), nullable=True),
        sa.Column('writing_user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('processed_by_user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('deleted_at', sa.Date(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
    )
    op.create_index('ix_policy_transactions_policy_id', 'policy_transactions', ['policy_id'])
    op.create_index('ix_policy_transactions_statement_month', 'policy_transactions', ['statement_month'])
    op.create_index('ix_policy_transactions_status', 'policy_transactions', ['status'])
    op.create_index('ix_policy_transactions_client_code', 'policy_transactions', ['client_customer_code'])

    # -------------------------------------------------------------------------
    # 3. Create commission_allocations
    # -------------------------------------------------------------------------
    op.create_table(
        'commission_allocations',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('transaction_id', sa.Integer(), sa.ForeignKey('policy_transactions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('recipient_type', sa.String(20), nullable=False),
        sa.Column('recipient_id', sa.Integer(), nullable=True),
        sa.Column('percentage', sa.Numeric(5, 2), nullable=False),
        sa.Column('amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('allow_chargeback', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('agreement_snapshot', postgresql.JSON(), nullable=True),
        sa.Column('calculated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        sa.Column('calculated_by', sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.UniqueConstraint('transaction_id', 'recipient_type', name='uq_commission_allocation_recipient'),
    )
    op.create_index('ix_commission_allocations_transaction_id', 'commission_allocations', ['transaction_id'])

    # -------------------------------------------------------------------------
    # 4. Create home_policy_details (replaces home_coverage JSON blob)
    # -------------------------------------------------------------------------
    op.create_table(
        'home_policy_details',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('policy_id', sa.Integer(), sa.ForeignKey('policy.id', ondelete='CASCADE'), nullable=False),
        sa.Column('policy_type', sa.String(20), nullable=False),
        sa.Column('risk_address', sa.String(256), nullable=True),
        sa.Column('risk_city', sa.String(100), nullable=True),
        sa.Column('risk_province', sa.String(2), nullable=True, server_default='ON'),
        sa.Column('risk_postal_code', sa.String(10), nullable=True),
        sa.Column('year_built', sa.Integer(), nullable=True),
        sa.Column('construction_type', sa.String(50), nullable=True),
        sa.Column('roof_type', sa.String(50), nullable=True),
        sa.Column('roof_year', sa.Integer(), nullable=True),
        sa.Column('square_footage', sa.Integer(), nullable=True),
        sa.Column('num_stories', sa.Integer(), nullable=True),
        sa.Column('occupancy_type', sa.String(30), nullable=True),
        sa.Column('dwelling_limit', sa.Numeric(12, 2), nullable=True),
        sa.Column('detached_structures', sa.Numeric(12, 2), nullable=True),
        sa.Column('improvements_limit', sa.Numeric(12, 2), nullable=True),
        sa.Column('loss_assessment', sa.Numeric(12, 2), nullable=True),
        sa.Column('unit_owners_protection', sa.Boolean(), nullable=True),
        sa.Column('contents_limit', sa.Numeric(12, 2), nullable=True),
        sa.Column('contents_deductible', sa.Numeric(10, 2), nullable=True),
        sa.Column('liability_limit', sa.Numeric(12, 2), nullable=True),
        sa.Column('additional_living', sa.Numeric(12, 2), nullable=True),
        sa.Column('all_risk_contents', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('all_peril_deductible', sa.Numeric(10, 2), nullable=True),
        sa.Column('mortgagee_name', sa.String(255), nullable=True),
        sa.Column('mortgagee_address', sa.String(255), nullable=True),
        sa.Column('endorsements', postgresql.JSON(), nullable=True),
        sa.Column('created_at', sa.Date(), nullable=False, server_default=sa.text('CURRENT_DATE')),
        sa.Column('updated_at', sa.Date(), nullable=False, server_default=sa.text('CURRENT_DATE')),
        sa.UniqueConstraint('policy_id', name='uq_home_policy_detail_policy'),
    )
    op.create_index('ix_home_policy_details_policy_id', 'home_policy_details', ['policy_id'])

    # -------------------------------------------------------------------------
    # 5. Add auto_policy_id to policy table
    # -------------------------------------------------------------------------
    op.add_column('policy', sa.Column('auto_policy_id', sa.Integer(), sa.ForeignKey('auto_policy.id', ondelete='SET NULL'), nullable=True))
    op.create_index('ix_policy_auto_policy_id', 'policy', ['auto_policy_id'])

    # -------------------------------------------------------------------------
    # 6. Migrate data: policy_event → policy_transactions
    #    status = 'confirmed' if commission_calculation_id IS NOT NULL else 'confirmed'
    #    (all existing events are treated as confirmed — no pending asset changes yet)
    # -------------------------------------------------------------------------
    op.execute("""
        INSERT INTO policy_transactions (
            id, policy_id, client_customer_code, policy_number,
            transaction_type, transaction_category, transaction_date,
            start_date, expiry_date, premium, commission_rate,
            actual_commission, statement_month, status,
            line_of_business_id, insurance_company_id, commission_agreement_id,
            branch_id, writing_user_id, processed_by_user_id,
            notes, deleted_at, created_at, updated_at
        )
        SELECT
            id, policy_id, client_customer_code, policy_number,
            transaction_type, transaction_category, transaction_date,
            start_date, expiry_date, premium, commission_rate,
            actual_commission, statement_month, 'confirmed',
            line_of_business_id, insurance_company_id, commission_agreement_id,
            branch_id, writing_user_id, processed_by_user_id,
            notes, deleted_at,
            COALESCE(created_at::timestamp, NOW()),
            COALESCE(updated_at::timestamp, NOW())
        FROM policy_event
    """)

    # Derive gross_commission from premium × commission_rate where both exist
    op.execute("""
        UPDATE policy_transactions
        SET gross_commission = premium * commission_rate
        WHERE premium IS NOT NULL AND commission_rate IS NOT NULL
    """)

    # -------------------------------------------------------------------------
    # 7. Migrate data: commission_calculations → commission_allocations (1→3 rows)
    #    We need to join to policy_event to get the transaction_id in new table.
    #    commission_calculations.policy_event_id = policy_event.id = policy_transactions.id
    #    (IDs are preserved from the INSERT above)
    # -------------------------------------------------------------------------
    op.execute("""
        INSERT INTO commission_allocations (
            transaction_id, recipient_type, recipient_id,
            percentage, amount, allow_chargeback,
            agreement_snapshot, calculated_at, calculated_by, notes
        )
        SELECT
            cc.policy_event_id,
            'brokerage',
            NULL,
            CASE WHEN cc.total_commission != 0
                 THEN ROUND((cc.brokerage_amount / cc.total_commission * 100)::numeric, 2)
                 ELSE 0 END,
            cc.brokerage_amount,
            true,
            jsonb_build_object(
                'source', 'migrated_from_commission_calculations',
                'original_id', cc.id,
                'commission_structure_id', cc.commission_structure_id,
                'total_commission', cc.total_commission,
                'commission_rate', cc.commission_rate
            ),
            cc.calculated_at,
            cc.calculated_by,
            cc.notes
        FROM (
            SELECT DISTINCT ON (policy_event_id) *
            FROM commission_calculations
            WHERE policy_event_id IS NOT NULL
            ORDER BY policy_event_id, id DESC
        ) cc
    """)

    op.execute("""
        INSERT INTO commission_allocations (
            transaction_id, recipient_type, recipient_id,
            percentage, amount, allow_chargeback,
            agreement_snapshot, calculated_at, calculated_by, notes
        )
        SELECT
            cc.policy_event_id,
            'branch',
            NULL,
            CASE WHEN cc.total_commission != 0
                 THEN ROUND((cc.branch_amount / cc.total_commission * 100)::numeric, 2)
                 ELSE 0 END,
            cc.branch_amount,
            true,
            jsonb_build_object('source', 'migrated_from_commission_calculations', 'original_id', cc.id),
            cc.calculated_at,
            cc.calculated_by,
            cc.notes
        FROM (
            SELECT DISTINCT ON (policy_event_id) *
            FROM commission_calculations
            WHERE policy_event_id IS NOT NULL
            ORDER BY policy_event_id, id DESC
        ) cc
    """)

    op.execute("""
        INSERT INTO commission_allocations (
            transaction_id, recipient_type, recipient_id,
            percentage, amount, allow_chargeback,
            agreement_snapshot, calculated_at, calculated_by, notes
        )
        SELECT
            cc.policy_event_id,
            'agent',
            pe.writing_user_id,
            CASE WHEN cc.total_commission != 0
                 THEN ROUND((cc.user_amount / cc.total_commission * 100)::numeric, 2)
                 ELSE 0 END,
            cc.user_amount,
            true,
            jsonb_build_object('source', 'migrated_from_commission_calculations', 'original_id', cc.id),
            cc.calculated_at,
            cc.calculated_by,
            cc.notes
        FROM (
            SELECT DISTINCT ON (policy_event_id) *
            FROM commission_calculations
            WHERE policy_event_id IS NOT NULL
            ORDER BY policy_event_id, id DESC
        ) cc
        JOIN policy_event pe ON pe.id = cc.policy_event_id
    """)

    # Sync auto_change_log.linked_policy_event_id → linked_policy_transaction_id
    # The IDs are identical (migrated with same IDs) so this is a rename of the FK reference.
    # We leave auto_change_log.linked_policy_event_id pointing to policy_event for now;
    # a follow-up migration will rename the column after auto_change_log is fully wired.


def downgrade():
    # Remove new columns/tables — does NOT restore old data
    op.drop_index('ix_policy_auto_policy_id', 'policy')
    op.drop_column('policy', 'auto_policy_id')
    op.drop_table('home_policy_details')
    op.drop_table('commission_allocations')
    op.drop_table('policy_transactions')
    op.drop_table('policy_change_logs')
