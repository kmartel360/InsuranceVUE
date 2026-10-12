"""rename commapp_application_types/commapp_wizard_steps/commapp_step_components
   to coverage_templates/template_sections/template_section_components

Part of the "Coverage Template / Section" terminology rename — retiring the
"Application / Wizard" product language in favor of "hand built coverage pages
for lines of business" per product direction. See models.py CoverageTemplate /
TemplateSection / TemplateSectionComponents docstrings.

Only table names, the one `wizard_config` JSON column, and backing sequences
are renamed here (data-preserving `op.rename_table` / `op.alter_column`, not
drop/create). Existing index/constraint names are left as-is — purely
cosmetic and out of scope for this pass.

Revision ID: 8a3c5f2e9d41
Revises: 2f35ee3a71d6
Create Date: 2026-10-12 08:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '8a3c5f2e9d41'
down_revision = '2f35ee3a71d6'
branch_labels = None
depends_on = None


def upgrade():
    # Step 1: Rename tables (data-preserving)
    op.rename_table('commapp_application_types', 'coverage_templates')
    op.rename_table('commapp_wizard_steps', 'template_sections')
    op.rename_table('commapp_step_components', 'template_section_components')

    # Step 2: Rename the JSON config column on coverage_templates
    op.alter_column('coverage_templates', 'wizard_config', new_column_name='section_config')

    # Step 3: Rename backing sequences for clarity (functionally optional —
    # Postgres tracks sequence ownership by OID, not name — but matches this
    # codebase's established practice from the prior commapp rename).
    op.execute('ALTER SEQUENCE IF EXISTS commapp_application_types_id_seq RENAME TO coverage_templates_id_seq')
    op.execute('ALTER SEQUENCE IF EXISTS application_sections_id_seq RENAME TO template_sections_id_seq')
    op.execute('ALTER SEQUENCE IF EXISTS section_components_id_seq RENAME TO template_section_components_id_seq')


def downgrade():
    op.execute('ALTER SEQUENCE IF EXISTS coverage_templates_id_seq RENAME TO commapp_application_types_id_seq')
    op.execute('ALTER SEQUENCE IF EXISTS template_sections_id_seq RENAME TO application_sections_id_seq')
    op.execute('ALTER SEQUENCE IF EXISTS template_section_components_id_seq RENAME TO section_components_id_seq')

    op.alter_column('coverage_templates', 'section_config', new_column_name='wizard_config')

    op.rename_table('template_section_components', 'commapp_step_components')
    op.rename_table('template_sections', 'commapp_wizard_steps')
    op.rename_table('coverage_templates', 'commapp_application_types')
