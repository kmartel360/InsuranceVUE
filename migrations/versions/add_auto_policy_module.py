"""Add standalone auto policy module tables

Revision ID: add_auto_policy_module_001
Revises: add_apptype_category_001
Create Date: 2026-08-13
"""
from alembic import op
import sqlalchemy as sa

revision = 'add_auto_policy_module_001'
down_revision = 'add_apptype_category_001'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'auto_policy',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('policy_number', sa.String(64), nullable=False),
        sa.Column('insured_name', sa.String(255), nullable=False),
        sa.Column('insurer_name', sa.String(255)),
        sa.Column('broker_name', sa.String(255)),
        sa.Column('broker_branch', sa.String(100)),
        sa.Column('start_date', sa.Date, nullable=False),
        sa.Column('expiry_date', sa.Date),
        sa.Column('premium', sa.Numeric(12, 2)),
        sa.Column('policy_status', sa.String(20), nullable=False, server_default='active'),
        sa.Column('notes', sa.Text),
        sa.Column('linked_policy_id', sa.Integer, sa.ForeignKey('policy.id', ondelete='SET NULL'), nullable=True),
        sa.Column('client_customer_code', sa.String(6), nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False),
        sa.Column('updated_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_auto_policy_policy_number', 'auto_policy', ['policy_number'])

    op.create_table(
        'auto_vehicle',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('auto_policy_id', sa.Integer, sa.ForeignKey('auto_policy.id', ondelete='CASCADE'), nullable=False),
        sa.Column('vehicle_uuid', sa.String(36), nullable=False),
        sa.Column('year', sa.Integer, nullable=False),
        sa.Column('make', sa.String(100), nullable=False),
        sa.Column('model', sa.String(100), nullable=False),
        sa.Column('trim', sa.String(100)),
        sa.Column('vin', sa.String(17)),
        sa.Column('plate', sa.String(15)),
        sa.Column('use_code', sa.String(20)),
        sa.Column('annual_km', sa.Integer),
        sa.Column('purchase_price', sa.Numeric(12, 2)),
        sa.Column('lienholder_name', sa.String(255)),
        sa.Column('lienholder_address', sa.String(255)),
        sa.Column('lienholder_postal', sa.String(10)),
        sa.Column('added_date', sa.Date, nullable=False),
        sa.Column('removed_date', sa.Date),
        sa.Column('created_at', sa.DateTime, nullable=False),
        sa.Column('updated_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_auto_vehicle_auto_policy_id', 'auto_vehicle', ['auto_policy_id'])
    op.create_index('ix_auto_vehicle_policy_active', 'auto_vehicle', ['auto_policy_id', 'removed_date'])

    op.create_table(
        'auto_vehicle_coverage',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('auto_vehicle_id', sa.Integer, sa.ForeignKey('auto_vehicle.id', ondelete='CASCADE'), nullable=False),
        sa.Column('coverage_code', sa.String(30), nullable=False),
        sa.Column('limit_amount', sa.Numeric(12, 2)),
        sa.Column('deductible', sa.Numeric(10, 2)),
        sa.Column('is_waived', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('endorsements', sa.JSON),
        sa.Column('notes', sa.String(255)),
        sa.UniqueConstraint('auto_vehicle_id', 'coverage_code', name='uq_auto_vehicle_coverage'),
    )
    op.create_index('ix_auto_vehicle_coverage_vehicle_id', 'auto_vehicle_coverage', ['auto_vehicle_id'])

    op.create_table(
        'auto_driver',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('auto_policy_id', sa.Integer, sa.ForeignKey('auto_policy.id', ondelete='CASCADE'), nullable=False),
        sa.Column('first_name', sa.String(100), nullable=False),
        sa.Column('last_name', sa.String(100), nullable=False),
        sa.Column('date_of_birth', sa.Date),
        sa.Column('gender', sa.String(16)),
        sa.Column('marital_status', sa.String(20)),
        sa.Column('licence_number', sa.String(20)),
        sa.Column('licence_province', sa.String(5), server_default='ON'),
        sa.Column('licence_class', sa.String(10)),
        sa.Column('g1_date', sa.Date),
        sa.Column('g2_date', sa.Date),
        sa.Column('g_date', sa.Date),
        sa.Column('drivers_training', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('years_licensed', sa.Integer),
        sa.Column('role', sa.String(20)),
        sa.Column('principal_vehicle_id', sa.Integer, sa.ForeignKey('auto_vehicle.id', ondelete='SET NULL'), nullable=True),
        sa.Column('added_date', sa.Date, nullable=False),
        sa.Column('removed_date', sa.Date),
        sa.Column('linked_member_id', sa.Integer, sa.ForeignKey('account_members.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False),
        sa.Column('updated_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_auto_driver_auto_policy_id', 'auto_driver', ['auto_policy_id'])

    op.create_table(
        'auto_change_log',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('auto_policy_id', sa.Integer, sa.ForeignKey('auto_policy.id', ondelete='CASCADE'), nullable=False),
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
    op.create_index('ix_auto_change_log_auto_policy_id', 'auto_change_log', ['auto_policy_id'])


def downgrade():
    op.drop_table('auto_change_log')
    op.drop_table('auto_driver')
    op.drop_table('auto_vehicle_coverage')
    op.drop_table('auto_vehicle')
    op.drop_table('auto_policy')
