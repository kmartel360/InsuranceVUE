"""add_modular_commercial_document_system_tables

Revision ID: b1b7f0612cf0
Revises: a8b2b7c38e4c
Create Date: 2026-02-03 10:35:31.108967

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b1b7f0612cf0'
down_revision = 'a8b2b7c38e4c'
branch_labels = None
depends_on = None


def upgrade():
    # Create commercial_document_templates table
    op.create_table('commercial_document_templates',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('category', sa.String(length=100), nullable=True),
    sa.Column('file_path', sa.String(length=500), nullable=False),
    sa.Column('file_size', sa.Integer(), nullable=True),
    sa.Column('mime_type', sa.String(length=100), nullable=True),
    sa.Column('version', sa.Integer(), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=True),
    sa.Column('parent_template_id', sa.Integer(), nullable=True),
    sa.Column('placeholder_count', sa.Integer(), nullable=True),
    sa.Column('placeholders', sa.JSON(), nullable=True),
    sa.Column('uploaded_by', sa.String(length=100), nullable=True),
    sa.Column('uploaded_at', sa.DateTime(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['parent_template_id'], ['commercial_document_templates.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('commercial_document_templates', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_commercial_document_templates_category'), ['category'], unique=False)
        batch_op.create_index(batch_op.f('ix_commercial_document_templates_is_active'), ['is_active'], unique=False)
        batch_op.create_index(batch_op.f('ix_commercial_document_templates_uploaded_at'), ['uploaded_at'], unique=False)

    # Create component_library table
    op.create_table('component_library',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=100), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('component_type', sa.String(length=50), nullable=True),
    sa.Column('vue_component_name', sa.String(length=200), nullable=True),
    sa.Column('field_schema', sa.JSON(), nullable=False),
    sa.Column('placeholder_map', sa.JSON(), nullable=True),
    sa.Column('usage_count', sa.Integer(), nullable=True),
    sa.Column('used_in_sections', sa.JSON(), nullable=True),
    sa.Column('icon', sa.String(length=50), nullable=True),
    sa.Column('default_props', sa.JSON(), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('code')
    )
    with op.batch_alter_table('component_library', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_component_library_code'), ['code'], unique=True)
        batch_op.create_index(batch_op.f('ix_component_library_component_type'), ['component_type'], unique=False)
        batch_op.create_index(batch_op.f('ix_component_library_is_active'), ['is_active'], unique=False)

    # Create application_sections table
    op.create_table('application_sections',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=100), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('category', sa.String(length=100), nullable=True),
    sa.Column('placeholder_map', sa.JSON(), nullable=True),
    sa.Column('depends_on_sections', sa.JSON(), nullable=True),
    sa.Column('icon', sa.String(length=50), nullable=True),
    sa.Column('order_priority', sa.Integer(), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('code')
    )
    with op.batch_alter_table('application_sections', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_application_sections_category'), ['category'], unique=False)
        batch_op.create_index(batch_op.f('ix_application_sections_code'), ['code'], unique=True)
        batch_op.create_index(batch_op.f('ix_application_sections_is_active'), ['is_active'], unique=False)

    # Create section_components junction table
    op.create_table('section_components',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('section_id', sa.Integer(), nullable=False),
    sa.Column('component_id', sa.Integer(), nullable=False),
    sa.Column('order_position', sa.Integer(), nullable=True),
    sa.Column('is_required', sa.Boolean(), nullable=True),
    sa.Column('conditional_logic', sa.JSON(), nullable=True),
    sa.ForeignKeyConstraint(['component_id'], ['component_library.id'], ),
    sa.ForeignKeyConstraint(['section_id'], ['application_sections.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('section_id', 'component_id', name='_section_component_uc')
    )
    with op.batch_alter_table('section_components', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_section_components_component_id'), ['component_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_section_components_section_id'), ['section_id'], unique=False)

    # Create coverage_types table
    op.create_table('coverage_types',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=100), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('category', sa.String(length=100), nullable=True),
    sa.Column('component_ids', sa.JSON(), nullable=True),
    sa.Column('component_order', sa.JSON(), nullable=True),
    sa.Column('placeholder_map', sa.JSON(), nullable=True),
    sa.Column('is_standalone', sa.Boolean(), nullable=True),
    sa.Column('requires_coverages', sa.JSON(), nullable=True),
    sa.Column('conflicts_with', sa.JSON(), nullable=True),
    sa.Column('icon', sa.String(length=50), nullable=True),
    sa.Column('order_priority', sa.Integer(), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('code')
    )
    with op.batch_alter_table('coverage_types', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_coverage_types_category'), ['category'], unique=False)
        batch_op.create_index(batch_op.f('ix_coverage_types_code'), ['code'], unique=True)
        batch_op.create_index(batch_op.f('ix_coverage_types_is_active'), ['is_active'], unique=False)

    # Create application_types table
    op.create_table('application_types',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=100), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('template_id', sa.Integer(), nullable=True),
    sa.Column('enabled_sections', sa.JSON(), nullable=False),
    sa.Column('required_sections', sa.JSON(), nullable=True),
    sa.Column('optional_sections', sa.JSON(), nullable=True),
    sa.Column('available_coverages', sa.JSON(), nullable=True),
    sa.Column('default_coverages', sa.JSON(), nullable=True),
    sa.Column('step_order', sa.JSON(), nullable=True),
    sa.Column('wizard_config', sa.JSON(), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['template_id'], ['commercial_document_templates.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('code')
    )
    with op.batch_alter_table('application_types', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_application_types_code'), ['code'], unique=True)
        batch_op.create_index(batch_op.f('ix_application_types_is_active'), ['is_active'], unique=False)

    # Add new columns to commercial_applications table
    with op.batch_alter_table('commercial_applications', schema=None) as batch_op:
        batch_op.add_column(sa.Column('application_type_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('template_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('enabled_sections', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('enabled_coverages', sa.JSON(), nullable=True))
        batch_op.create_index(batch_op.f('ix_commercial_applications_application_type_id'), ['application_type_id'], unique=False)
        batch_op.create_foreign_key('fk_commercial_applications_application_type_id', 'application_types', ['application_type_id'], ['id'])
        batch_op.create_foreign_key('fk_commercial_applications_template_id', 'commercial_document_templates', ['template_id'], ['id'])


def downgrade():
    # Remove new columns from commercial_applications
    with op.batch_alter_table('commercial_applications', schema=None) as batch_op:
        batch_op.drop_constraint('fk_commercial_applications_template_id', type_='foreignkey')
        batch_op.drop_constraint('fk_commercial_applications_application_type_id', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_commercial_applications_application_type_id'))
        batch_op.drop_column('enabled_coverages')
        batch_op.drop_column('enabled_sections')
        batch_op.drop_column('template_id')
        batch_op.drop_column('application_type_id')

    # Drop tables in reverse order
    with op.batch_alter_table('application_types', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_application_types_is_active'))
        batch_op.drop_index(batch_op.f('ix_application_types_code'))
    op.drop_table('application_types')

    with op.batch_alter_table('coverage_types', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_coverage_types_is_active'))
        batch_op.drop_index(batch_op.f('ix_coverage_types_code'))
        batch_op.drop_index(batch_op.f('ix_coverage_types_category'))
    op.drop_table('coverage_types')

    with op.batch_alter_table('section_components', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_section_components_section_id'))
        batch_op.drop_index(batch_op.f('ix_section_components_component_id'))
    op.drop_table('section_components')

    with op.batch_alter_table('application_sections', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_application_sections_is_active'))
        batch_op.drop_index(batch_op.f('ix_application_sections_code'))
        batch_op.drop_index(batch_op.f('ix_application_sections_category'))
    op.drop_table('application_sections')

    with op.batch_alter_table('component_library', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_component_library_is_active'))
        batch_op.drop_index(batch_op.f('ix_component_library_component_type'))
        batch_op.drop_index(batch_op.f('ix_component_library_code'))
    op.drop_table('component_library')

    with op.batch_alter_table('commercial_document_templates', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_commercial_document_templates_uploaded_at'))
        batch_op.drop_index(batch_op.f('ix_commercial_document_templates_is_active'))
        batch_op.drop_index(batch_op.f('ix_commercial_document_templates_category'))
    op.drop_table('commercial_document_templates')
