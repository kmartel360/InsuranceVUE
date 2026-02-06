"""rename_commercial_app_tables_with_commapp_prefix

Revision ID: 0960b951972c
Revises: rename_comp_sect_001
Create Date: 2026-02-06 11:58:12.775316

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0960b951972c'
down_revision = 'rename_comp_sect_001'
branch_labels = None
depends_on = None


def upgrade():
    """
    Rename all commercial application tables with commapp_ prefix for clarity.
    Also renames model classes conceptually:
    - section_library → commapp_form_components (FormComponent model)
    - application_components → commapp_wizard_steps (WizardStep model)
    - component_sections → commapp_step_components (StepComponents model)
    - application_types → commapp_application_types (ApplicationType model)
    - commercial_document_templates → commapp_document_templates (DocumentTemplate model)
    - coverage_types → commapp_coverage_types (CoverageType model)
    """
    
    # Step 1: Drop existing foreign key constraints before renaming
    # (We'll recreate them with proper names after table renames)
    op.drop_constraint('component_sections_component_id_fkey', 'component_sections', type_='foreignkey')
    op.drop_constraint('component_sections_section_id_fkey', 'component_sections', type_='foreignkey')
    op.drop_constraint('application_types_template_id_fkey', 'application_types', type_='foreignkey')
    
    # Step 2: Rename tables
    op.rename_table('section_library', 'commapp_form_components')
    op.rename_table('application_components', 'commapp_wizard_steps')
    op.rename_table('component_sections', 'commapp_step_components')
    op.rename_table('application_types', 'commapp_application_types')
    op.rename_table('commercial_document_templates', 'commapp_document_templates')
    op.rename_table('coverage_types', 'commapp_coverage_types')
    
    # Step 3: Rename foreign key columns in commapp_step_components for clarity
    op.alter_column('commapp_step_components', 'component_id', new_column_name='wizard_step_id')
    op.alter_column('commapp_step_components', 'section_id', new_column_name='form_component_id')
    
    # Step 4: Rename sequences (PostgreSQL automatically creates these for SERIAL columns)
    op.execute('ALTER SEQUENCE IF EXISTS section_library_id_seq RENAME TO commapp_form_components_id_seq')
    op.execute('ALTER SEQUENCE IF EXISTS application_components_id_seq RENAME TO commapp_wizard_steps_id_seq')
    op.execute('ALTER SEQUENCE IF EXISTS component_sections_id_seq RENAME TO commapp_step_components_id_seq')
    op.execute('ALTER SEQUENCE IF EXISTS application_types_id_seq RENAME TO commapp_application_types_id_seq')
    op.execute('ALTER SEQUENCE IF EXISTS commercial_document_templates_id_seq RENAME TO commapp_document_templates_id_seq')
    op.execute('ALTER SEQUENCE IF EXISTS coverage_types_id_seq RENAME TO commapp_coverage_types_id_seq')
    
    # Step 5: Recreate foreign key constraints with proper names and updated column references
    op.create_foreign_key(
        'commapp_step_components_wizard_step_id_fkey',
        'commapp_step_components', 'commapp_wizard_steps',
        ['wizard_step_id'], ['id'],
        ondelete='CASCADE'
    )
    op.create_foreign_key(
        'commapp_step_components_form_component_id_fkey',
        'commapp_step_components', 'commapp_form_components',
        ['form_component_id'], ['id'],
        ondelete='CASCADE'
    )
    op.create_foreign_key(
        'commapp_application_types_template_id_fkey',
        'commapp_application_types', 'commapp_document_templates',
        ['template_id'], ['id'],
        ondelete='SET NULL'
    )
    
    print("✓ Successfully renamed commercial application tables with commapp_ prefix")
    print("✓ Updated foreign key column names for clarity")
    print("✓ Recreated foreign key constraints")


def downgrade():
    """
    Rollback: Restore original table and column names.
    """
    
    # Step 1: Drop the new foreign key constraints
    op.drop_constraint('commapp_step_components_wizard_step_id_fkey', 'commapp_step_components', type_='foreignkey')
    op.drop_constraint('commapp_step_components_form_component_id_fkey', 'commapp_step_components', type_='foreignkey')
    op.drop_constraint('commapp_application_types_template_id_fkey', 'commapp_application_types', type_='foreignkey')
    
    # Step 2: Rename foreign key columns back
    op.alter_column('commapp_step_components', 'wizard_step_id', new_column_name='component_id')
    op.alter_column('commapp_step_components', 'form_component_id', new_column_name='section_id')
    
    # Step 3: Rename tables back to original names
    op.rename_table('commapp_form_components', 'section_library')
    op.rename_table('commapp_wizard_steps', 'application_components')
    op.rename_table('commapp_step_components', 'component_sections')
    op.rename_table('commapp_application_types', 'application_types')
    op.rename_table('commapp_document_templates', 'commercial_document_templates')
    op.rename_table('commapp_coverage_types', 'coverage_types')
    
    # Step 4: Rename sequences back
    op.execute('ALTER SEQUENCE IF EXISTS commapp_form_components_id_seq RENAME TO section_library_id_seq')
    op.execute('ALTER SEQUENCE IF EXISTS commapp_wizard_steps_id_seq RENAME TO application_components_id_seq')
    op.execute('ALTER SEQUENCE IF EXISTS commapp_step_components_id_seq RENAME TO component_sections_id_seq')
    op.execute('ALTER SEQUENCE IF EXISTS commapp_application_types_id_seq RENAME TO application_types_id_seq')
    op.execute('ALTER SEQUENCE IF EXISTS commapp_document_templates_id_seq RENAME TO commercial_document_templates_id_seq')
    op.execute('ALTER SEQUENCE IF EXISTS commapp_coverage_types_id_seq RENAME TO coverage_types_id_seq')
    
    # Step 5: Recreate original foreign key constraints
    op.create_foreign_key(
        'component_sections_component_id_fkey',
        'component_sections', 'application_components',
        ['component_id'], ['id'],
        ondelete='CASCADE'
    )
    op.create_foreign_key(
        'component_sections_section_id_fkey',
        'component_sections', 'section_library',
        ['section_id'], ['id'],
        ondelete='CASCADE'
    )
    op.create_foreign_key(
        'application_types_template_id_fkey',
        'application_types', 'commercial_document_templates',
        ['template_id'], ['id'],
        ondelete='SET NULL'
    )
    
    print("✓ Successfully rolled back to original table names")

