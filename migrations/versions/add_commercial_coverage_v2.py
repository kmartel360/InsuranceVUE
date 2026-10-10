"""Add standalone commercial coverage v2 module tables

Revision ID: add_commercial_coverage_v2_001
Revises: add_policy_id_to_commapp_001
Create Date: 2026-10-09
"""
from alembic import op
import sqlalchemy as sa

revision = 'add_commercial_coverage_v2_001'
down_revision = 'add_policy_id_to_commapp_001'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'commercial_policy_coverage',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('policy_id', sa.Integer, sa.ForeignKey('policy.id', ondelete='SET NULL'), nullable=True, unique=True),
        sa.Column('client_customer_code', sa.String(6), nullable=True),
        sa.Column('commercial_application_id', sa.Integer, sa.ForeignKey('commercial_applications.id', ondelete='SET NULL'), nullable=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='draft'),
        sa.Column('description_of_operations', sa.String(512)),
        sa.Column('construction_type', sa.String(100)),
        sa.Column('year_built', sa.Integer),
        sa.Column('square_footage', sa.Integer),
        sa.Column('number_of_employees', sa.Integer),
        sa.Column('occupancy_type', sa.String(100)),
        sa.Column('sprinklered', sa.Boolean),
        sa.Column('liability_data', sa.JSON),
        sa.Column('automobile_liability_data', sa.JSON),
        sa.Column('multi_peril_data', sa.JSON),
        sa.Column('business_interruption_data', sa.JSON),
        sa.Column('equipment_breakdown_data', sa.JSON),
        sa.Column('crime_data', sa.JSON),
        sa.Column('cyber_data', sa.JSON),
        sa.Column('legal_data', sa.JSON),
        sa.Column('additional_coverages', sa.JSON),
        sa.Column('custom_coverages', sa.JSON),
        sa.Column('insurance_company_id', sa.Integer, sa.ForeignKey('insurance_company.id'), nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False),
        sa.Column('updated_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_commercial_policy_coverage_policy_id', 'commercial_policy_coverage', ['policy_id'])

    op.create_table(
        'commercial_policy_coverage_location',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('coverage_id', sa.Integer, sa.ForeignKey('commercial_policy_coverage.id', ondelete='CASCADE'), nullable=False),
        sa.Column('order_position', sa.Integer, nullable=False, server_default='0'),
        sa.Column('address_line1', sa.String(255)),
        sa.Column('city', sa.String(100)),
        sa.Column('province', sa.String(50)),
        sa.Column('postal_code', sa.String(10)),
        sa.Column('broad_form_all_risk', sa.Boolean, server_default='false'),
        sa.Column('named_perils', sa.Boolean, server_default='false'),
        sa.Column('actual_cash_value', sa.Boolean, server_default='false'),
        sa.Column('replacement_cost', sa.Boolean, server_default='false'),
        sa.Column('delete_same_site_clause', sa.Boolean, server_default='false'),
        sa.Column('sewer_backup', sa.Boolean, server_default='false'),
        sa.Column('flood', sa.Boolean, server_default='false'),
        sa.Column('earthquake', sa.Boolean, server_default='false'),
        sa.Column('blanket_coverage', sa.Boolean, server_default='false'),
        sa.Column('stated_amount_waiver', sa.Boolean, server_default='false'),
        sa.Column('bylaws', sa.Boolean, server_default='false'),
        sa.Column('extension_endorsement', sa.Boolean, server_default='false'),
        sa.Column('building_coverage', sa.Boolean, server_default='false'),
        sa.Column('building_deductible', sa.Numeric(12, 2)),
        sa.Column('building_coinsurance', sa.String(10)),
        sa.Column('building_limit', sa.Numeric(12, 2)),
        sa.Column('contents_coverage', sa.Boolean, server_default='false'),
        sa.Column('contents_deductible', sa.Numeric(12, 2)),
        sa.Column('equipment_limit', sa.Numeric(12, 2)),
        sa.Column('tenants_improvements_limit', sa.Numeric(12, 2)),
        sa.Column('stock_acv_limit', sa.Numeric(12, 2)),
        sa.Column('customers_goods_limit', sa.Numeric(12, 2)),
        sa.Column('contents_total', sa.Numeric(12, 2)),
        sa.Column('condo_coverage', sa.Boolean, server_default='false'),
        sa.Column('condo_a_deductible', sa.Numeric(12, 2)),
        sa.Column('condo_a_limit', sa.Numeric(12, 2)),
        sa.Column('condo_b_deductible', sa.Numeric(12, 2)),
        sa.Column('condo_b_limit', sa.Numeric(12, 2)),
        sa.Column('condo_c_deductible', sa.Numeric(12, 2)),
        sa.Column('condo_c_limit', sa.Numeric(12, 2)),
        sa.Column('edp_coverage', sa.Boolean, server_default='false'),
        sa.Column('edp_deductible', sa.Numeric(12, 2)),
        sa.Column('edp_limit', sa.Numeric(12, 2)),
        sa.Column('off_premises_laptops', sa.Boolean, server_default='false'),
        sa.Column('number_of_laptops', sa.Integer),
        sa.Column('laptop_value', sa.Numeric(12, 2)),
        sa.Column('sign_floater', sa.Boolean, server_default='false'),
        sa.Column('sign_floater_deductible', sa.Numeric(12, 2)),
        sa.Column('sign_floater_limit', sa.Numeric(12, 2)),
        sa.Column('created_at', sa.DateTime, nullable=False),
        sa.Column('updated_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_commercial_policy_coverage_location_coverage_id', 'commercial_policy_coverage_location', ['coverage_id'])

    op.create_table(
        'commercial_coverage_change_log',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('coverage_id', sa.Integer, sa.ForeignKey('commercial_policy_coverage.id', ondelete='CASCADE'), nullable=False),
        sa.Column('effective_date', sa.Date, nullable=False),
        sa.Column('change_types', sa.JSON),
        sa.Column('before_state', sa.JSON),
        sa.Column('after_state', sa.JSON),
        sa.Column('change_summary', sa.JSON),
        sa.Column('notes', sa.Text),
        sa.Column('requested_by', sa.String(255)),
        sa.Column('change_document_id', sa.Integer, sa.ForeignKey('documents.id', ondelete='SET NULL'), nullable=True),
        sa.Column('linked_policy_event_id', sa.Integer, sa.ForeignKey('policy_event.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_commercial_coverage_change_log_coverage_id', 'commercial_coverage_change_log', ['coverage_id'])


def downgrade():
    op.drop_index('ix_commercial_coverage_change_log_coverage_id', table_name='commercial_coverage_change_log')
    op.drop_table('commercial_coverage_change_log')
    op.drop_index('ix_commercial_policy_coverage_location_coverage_id', table_name='commercial_policy_coverage_location')
    op.drop_table('commercial_policy_coverage_location')
    op.drop_index('ix_commercial_policy_coverage_policy_id', table_name='commercial_policy_coverage')
    op.drop_table('commercial_policy_coverage')
