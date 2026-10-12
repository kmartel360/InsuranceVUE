"""drop legacy commercial_coverage, commercial_applications, commapp_coverage_types

Revision ID: drop_legacy_commapp_001
Revises: add_dt_coverage_template_id
Create Date: 2026-10-12 18:10:00.000000

Drops the legacy pre-v2 commercial coverage/application tables now that
CommercialPolicyCoverage (v2) is the sole commercial coverage system. See
memory-bank/session notes "Legacy Commercial Coverage/Application Removal" for
the full confirmed removal plan this completes.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'drop_legacy_commapp_001'
down_revision = 'add_dt_coverage_template_id'
branch_labels = None
depends_on = None


def upgrade():
    # commercial_policy_coverage.commercial_application_id FK must go before
    # commercial_applications can be dropped.
    with op.batch_alter_table('commercial_policy_coverage', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('commercial_policy_coverage_commercial_application_id_fkey'), type_='foreignkey')
        batch_op.drop_column('commercial_application_id')

    op.drop_table('commercial_coverage')
    op.drop_table('commercial_applications')
    op.drop_table('commapp_coverage_types')


def downgrade():
    op.create_table('commapp_coverage_types',
        sa.Column('id', sa.INTEGER(), autoincrement=True, nullable=False),
        sa.Column('code', sa.VARCHAR(length=100), autoincrement=False, nullable=False),
        sa.Column('name', sa.VARCHAR(length=200), autoincrement=False, nullable=False),
        sa.Column('description', sa.TEXT(), autoincrement=False, nullable=True),
        sa.Column('category', sa.VARCHAR(length=100), autoincrement=False, nullable=True),
        sa.Column('section_ids', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('section_order', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('placeholder_map', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('is_standalone', sa.BOOLEAN(), autoincrement=False, nullable=True),
        sa.Column('requires_coverages', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('conflicts_with', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('icon', sa.VARCHAR(length=50), autoincrement=False, nullable=True),
        sa.Column('order_priority', sa.INTEGER(), autoincrement=False, nullable=True),
        sa.Column('is_active', sa.BOOLEAN(), autoincrement=False, nullable=True),
        sa.Column('created_at', postgresql.TIMESTAMP(), autoincrement=False, nullable=True),
        sa.PrimaryKeyConstraint('id', name=op.f('coverage_types_pkey')),
    )
    with op.batch_alter_table('commapp_coverage_types', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_commapp_coverage_types_is_active'), ['is_active'], unique=False)
        batch_op.create_index(batch_op.f('ix_commapp_coverage_types_code'), ['code'], unique=True)
        batch_op.create_index(batch_op.f('ix_commapp_coverage_types_category'), ['category'], unique=False)

    op.create_table('commercial_applications',
        sa.Column('id', sa.INTEGER(), autoincrement=True, nullable=False),
        sa.Column('client_customer_code', sa.VARCHAR(length=6), autoincrement=False, nullable=False),
        sa.Column('application_type', sa.VARCHAR(length=50), autoincrement=False, nullable=False),
        sa.Column('status', sa.VARCHAR(length=20), autoincrement=False, nullable=True),
        sa.Column('form_data', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=False),
        sa.Column('generated_document_id', sa.INTEGER(), autoincrement=False, nullable=True),
        sa.Column('created_by', sa.VARCHAR(length=100), autoincrement=False, nullable=True),
        sa.Column('created_at', postgresql.TIMESTAMP(), autoincrement=False, nullable=True),
        sa.Column('updated_at', postgresql.TIMESTAMP(), autoincrement=False, nullable=True),
        sa.Column('submitted_at', postgresql.TIMESTAMP(), autoincrement=False, nullable=True),
        sa.Column('application_type_id', sa.INTEGER(), autoincrement=False, nullable=True),
        sa.Column('template_id', sa.INTEGER(), autoincrement=False, nullable=True),
        sa.Column('enabled_components', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('enabled_coverages', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('policy_id', sa.INTEGER(), autoincrement=False, nullable=True),
        sa.ForeignKeyConstraint(['application_type_id'], ['coverage_templates.id'], name=op.f('fk_commercial_applications_application_type_id')),
        sa.ForeignKeyConstraint(['client_customer_code'], ['account.customer_code'], name=op.f('commercial_applications_client_customer_code_fkey')),
        sa.ForeignKeyConstraint(['generated_document_id'], ['documents.id'], name=op.f('commercial_applications_generated_document_id_fkey')),
        sa.ForeignKeyConstraint(['policy_id'], ['policy.id'], name=op.f('fk_commercial_applications_policy_id'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['template_id'], ['commapp_document_templates.id'], name=op.f('fk_commercial_applications_template_id')),
        sa.PrimaryKeyConstraint('id', name=op.f('commercial_applications_pkey')),
    )
    with op.batch_alter_table('commercial_applications', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_commercial_applications_status'), ['status'], unique=False)
        batch_op.create_index(batch_op.f('ix_commercial_applications_policy_id'), ['policy_id'], unique=True)
        batch_op.create_index(batch_op.f('ix_commercial_applications_created_at'), ['created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_commercial_applications_client_customer_code'), ['client_customer_code'], unique=False)
        batch_op.create_index(batch_op.f('ix_commercial_applications_application_type_id'), ['application_type_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_commercial_applications_application_type'), ['application_type'], unique=False)

    op.create_table('commercial_coverage',
        sa.Column('id', sa.INTEGER(), autoincrement=True, nullable=False),
        sa.Column('policy_id', sa.INTEGER(), autoincrement=False, nullable=False),
        sa.Column('liability_data', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('property_data', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('additional_coverages', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('custom_coverages', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('description_of_operations', sa.VARCHAR(length=512), autoincrement=False, nullable=True),
        sa.Column('insurance_company_id', sa.INTEGER(), autoincrement=False, nullable=True),
        sa.Column('created_at', sa.DATE(), autoincrement=False, nullable=True),
        sa.Column('updated_at', sa.DATE(), autoincrement=False, nullable=True),
        sa.Column('automobile_liability_data', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('location_data', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('multi_peril_data', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('business_interruption_data', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('equipment_breakdown_data', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('crime_data', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('cyber_data', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('legal_data', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('business_information_data', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.Column('operations_data', postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
        sa.ForeignKeyConstraint(['insurance_company_id'], ['insurance_company.id'], name=op.f('commercial_coverage_insurance_company_id_fkey')),
        sa.ForeignKeyConstraint(['policy_id'], ['policy.id'], name=op.f('commercial_coverage_policy_id_fkey')),
        sa.PrimaryKeyConstraint('id', name=op.f('commercial_coverage_pkey')),
    )

    with op.batch_alter_table('commercial_policy_coverage', schema=None) as batch_op:
        batch_op.add_column(sa.Column('commercial_application_id', sa.INTEGER(), autoincrement=False, nullable=True))
        batch_op.create_foreign_key(batch_op.f('commercial_policy_coverage_commercial_application_id_fkey'), 'commercial_applications', ['commercial_application_id'], ['id'], ondelete='SET NULL')
