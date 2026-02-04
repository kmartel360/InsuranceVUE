"""Rename components/sections for better terminology

Revision ID: rename_comp_sect_001
Revises: 
Create Date: 2026-02-03

Swaps terminology:
- application_sections → application_components  
- component_library → section_library
- section_components → component_sections

This matches the design where Components are wizard steps and Sections are reusable pieces.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'rename_comp_sect_001'
down_revision = '943a206250c9'  # Phase 1 migration
branch_labels = None
depends_on = None


def upgrade():
    # Rename tables
    op.rename_table('component_library', 'section_library')
    op.rename_table('application_sections', 'application_components')
    op.rename_table('section_components', 'component_sections')
    
    # Update column names in section_library
    with op.batch_alter_table('section_library') as batch_op:
        batch_op.alter_column('component_type', new_column_name='section_type')
        batch_op.alter_column('used_in_sections', new_column_name='used_in_components')
    
    # Update column names in application_components
    with op.batch_alter_table('application_components') as batch_op:
        batch_op.alter_column('depends_on_sections', new_column_name='depends_on_components')
    
    # Update column names in component_sections (swap section_id and component_id logic)
    # Note: The column names stay the same but their meaning is swapped
    # component_id now refers to application_components.id
    # section_id now refers to section_library.id
    
    # Update column names in coverage_types  
    with op.batch_alter_table('coverage_types') as batch_op:
        batch_op.alter_column('component_ids', new_column_name='section_ids')
        batch_op.alter_column('component_order', new_column_name='section_order')
    
    # Update column names in application_types
    with op.batch_alter_table('application_types') as batch_op:
        batch_op.alter_column('enabled_sections', new_column_name='enabled_components')
        batch_op.alter_column('required_sections', new_column_name='required_components')
        batch_op.alter_column('optional_sections', new_column_name='optional_components')
    
    # Update column names in commercial_applications
    with op.batch_alter_table('commercial_applications') as batch_op:
        batch_op.alter_column('enabled_sections', new_column_name='enabled_components')


def downgrade():
    # Reverse all changes
    with op.batch_alter_table('commercial_applications') as batch_op:
        batch_op.alter_column('enabled_components', new_column_name='enabled_sections')
    
    with op.batch_alter_table('application_types') as batch_op:
        batch_op.alter_column('enabled_components', new_column_name='enabled_sections')
        batch_op.alter_column('required_components', new_column_name='required_sections')
        batch_op.alter_column('optional_components', new_column_name='optional_sections')
    
    with op.batch_alter_table('coverage_types') as batch_op:
        batch_op.alter_column('section_ids', new_column_name='component_ids')
        batch_op.alter_column('section_order', new_column_name='component_order')
    
    with op.batch_alter_table('application_components') as batch_op:
        batch_op.alter_column('depends_on_components', new_column_name='depends_on_sections')
    
    with op.batch_alter_table('section_library') as batch_op:
        batch_op.alter_column('section_type', new_column_name='component_type')
        batch_op.alter_column('used_in_components', new_column_name='used_in_sections')
    
    op.rename_table('component_sections', 'section_components')
    op.rename_table('application_components', 'application_sections')
    op.rename_table('section_library', 'component_library')
