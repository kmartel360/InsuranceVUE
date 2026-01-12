"""Add vehicle_expense and home_office_expense tables

Revision ID: add_vehicle_home_expense
Revises: redesign_budget_monthly
Create Date: 2026-01-11

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'add_vehicle_home_expense'
down_revision = 'redesign_budget_monthly'
branch_labels = None
depends_on = None


def upgrade():
    # Create vehicle_expense table
    op.create_table('vehicle_expense',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('year', sa.Integer(), nullable=False),
        sa.Column('vehicle_description', sa.String(256), nullable=True),
        sa.Column('purchase_date', sa.Date(), nullable=True),
        sa.Column('purchase_price', sa.Numeric(12, 2), default=0),
        sa.Column('sale_date', sa.Date(), nullable=True),
        sa.Column('sale_price', sa.Numeric(12, 2), default=0),
        sa.Column('odometer_start', sa.Integer(), default=0),
        sa.Column('odometer_end', sa.Integer(), default=0),
        sa.Column('business_km', sa.Integer(), default=0),
        sa.Column('personal_km', sa.Integer(), default=0),
        sa.Column('cca_class', sa.String(16), default='10'),
        sa.Column('cca_rate', sa.Numeric(5, 4), default=0.30),
        sa.Column('ucc_beginning', sa.Numeric(12, 2), default=0),
        sa.Column('cca_claimed', sa.Numeric(12, 2), default=0),
        sa.Column('ucc_ending', sa.Numeric(12, 2), default=0),
        sa.Column('fuel', sa.Numeric(12, 2), default=0),
        sa.Column('insurance', sa.Numeric(12, 2), default=0),
        sa.Column('license_registration', sa.Numeric(12, 2), default=0),
        sa.Column('maintenance_repairs', sa.Numeric(12, 2), default=0),
        sa.Column('lease_payments', sa.Numeric(12, 2), default=0),
        sa.Column('loan_interest', sa.Numeric(12, 2), default=0),
        sa.Column('created_at', sa.Date(), nullable=True),
        sa.Column('updated_at', sa.Date(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.UniqueConstraint('user_id', 'year', 'vehicle_description', name='uq_vehicle_user_year_desc')
    )
    op.create_index(op.f('ix_vehicle_expense_user_id'), 'vehicle_expense', ['user_id'], unique=False)
    op.create_index(op.f('ix_vehicle_expense_year'), 'vehicle_expense', ['year'], unique=False)
    
    # Create home_office_expense table
    op.create_table('home_office_expense',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('year', sa.Integer(), nullable=False),
        sa.Column('home_type', sa.String(32), default='rent'),
        sa.Column('total_square_feet', sa.Numeric(10, 2), default=0),
        sa.Column('office_square_feet', sa.Numeric(10, 2), default=0),
        sa.Column('rent', sa.Numeric(12, 2), default=0),
        sa.Column('mortgage_interest', sa.Numeric(12, 2), default=0),
        sa.Column('property_tax', sa.Numeric(12, 2), default=0),
        sa.Column('home_insurance', sa.Numeric(12, 2), default=0),
        sa.Column('electricity', sa.Numeric(12, 2), default=0),
        sa.Column('heat', sa.Numeric(12, 2), default=0),
        sa.Column('water', sa.Numeric(12, 2), default=0),
        sa.Column('maintenance', sa.Numeric(12, 2), default=0),
        sa.Column('other_expenses', sa.Numeric(12, 2), default=0),
        sa.Column('created_at', sa.Date(), nullable=True),
        sa.Column('updated_at', sa.Date(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.UniqueConstraint('user_id', 'year', name='uq_home_office_user_year')
    )
    op.create_index(op.f('ix_home_office_expense_user_id'), 'home_office_expense', ['user_id'], unique=False)
    op.create_index(op.f('ix_home_office_expense_year'), 'home_office_expense', ['year'], unique=False)


def downgrade():
    # Drop home_office_expense
    op.drop_index(op.f('ix_home_office_expense_year'), table_name='home_office_expense')
    op.drop_index(op.f('ix_home_office_expense_user_id'), table_name='home_office_expense')
    op.drop_table('home_office_expense')
    
    # Drop vehicle_expense
    op.drop_index(op.f('ix_vehicle_expense_year'), table_name='vehicle_expense')
    op.drop_index(op.f('ix_vehicle_expense_user_id'), table_name='vehicle_expense')
    op.drop_table('vehicle_expense')
