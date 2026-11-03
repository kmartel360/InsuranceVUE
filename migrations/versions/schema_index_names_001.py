"""Align legacy index names after policy and coverage-template table renames.

Revision ID: schema_index_names_001
Revises: drop_client_quotes_001

Only names change: index OIDs, definitions, uniqueness, and table data survive.
The partial active-term indexes deliberately retain their established names.
"""

from alembic import op


revision = 'schema_index_names_001'
down_revision = 'drop_client_quotes_001'
branch_labels = None
depends_on = None


# Free the term's old ix_policy_* names before reusing them on the identity table.
INDEX_RENAMES = (
    ('ix_policy_auto_policy_id', 'ix_policy_term_auto_policy_id'),
    ('ix_policy_branch_id', 'ix_policy_term_branch_id'),
    ('ix_policy_client_customer_code', 'ix_policy_term_client_customer_code'),
    ('ix_policy_policy_identity_id', 'ix_policy_term_policy_id'),
    ('ix_policy_policy_number', 'ix_policy_term_policy_number'),
    ('ix_policy_start_date', 'ix_policy_term_start_date'),
    ('ix_policy_identity_client_customer_code', 'ix_policy_client_customer_code'),
    ('ix_policy_identity_policy_number', 'ix_policy_policy_number'),
    ('ix_commapp_application_types_category', 'ix_coverage_templates_category'),
    ('ix_commapp_application_types_code', 'ix_coverage_templates_code'),
    ('ix_commapp_application_types_is_active', 'ix_coverage_templates_is_active'),
    ('ix_commapp_application_types_is_default', 'ix_coverage_templates_is_default'),
    ('ix_commapp_step_components_form_component_id', 'ix_template_section_components_form_component_id'),
    ('ix_commapp_step_components_wizard_step_id', 'ix_template_section_components_wizard_step_id'),
    ('ix_commapp_wizard_steps_category', 'ix_template_sections_category'),
    ('ix_commapp_wizard_steps_code', 'ix_template_sections_code'),
    ('ix_commapp_wizard_steps_is_active', 'ix_template_sections_is_active'),
    ('ix_commapp_wizard_steps_is_specialty', 'ix_template_sections_is_specialty'),
)


def upgrade():
    op.execute("SET LOCAL lock_timeout = '5s'")
    for old, new in INDEX_RENAMES:
        op.execute(f'ALTER INDEX "{old}" RENAME TO "{new}"')


def downgrade():
    op.execute("SET LOCAL lock_timeout = '5s'")
    for old, new in reversed(INDEX_RENAMES):
        op.execute(f'ALTER INDEX "{new}" RENAME TO "{old}"')
