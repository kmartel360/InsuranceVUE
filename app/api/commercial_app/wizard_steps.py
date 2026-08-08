from flask import jsonify, request, current_app
from marshmallow import ValidationError
import logging
logger = logging.getLogger(__name__)

from app.extensions import db
from app.api.schemas import (
    FormComponentSchema,
    WizardStepSchema,
    StepComponentsSchema,
    CoverageTypeSchema,
    ApplicationTypeSchema,
    FormComponentListSchema,
    WizardStepListSchema,
    CoverageTypeListSchema,
    ApplicationTypeListSchema,
)
import models
from app.api.commercial_app import commercial_app_bp


# APPLICATION COMPONENTS (Wizard Steps)
# ============================================================================

@commercial_app_bp.route('/components', methods=['GET'])
def list_components():
    """List all application sections."""
    category = request.args.get('category')
    is_active = request.args.get('is_active')
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 50, type=int)
    
    query = models.WizardStep.query
    
    if category:
        query = query.filter_by(category=category)
    
    if is_active is not None:
        query = query.filter_by(is_active=is_active.lower() == 'true')
    
    total = query.count()
    sections = query.order_by(models.WizardStep.order_priority).offset((page - 1) * limit).limit(limit).all()
    
    schema = WizardStepListSchema()
    return jsonify(schema.dump({
        'steps': sections,
        'total': total,
        'page': page,
        'limit': limit
    }))


@commercial_app_bp.route('/components/<int:id>', methods=['GET'])
def get_section(id):
    """Get single section by ID."""
    section = models.WizardStep.query.get_or_404(id)
    schema = WizardStepSchema()
    return jsonify(schema.dump(section))


@commercial_app_bp.route('/components/<int:id>/components', methods=['GET'])
def get_component_sections(id):
    """
    Get all SECTIONS (Forms) linked to a COMPONENT (Wizard Step).
    URL is confusing due to terminology legacy.
    Path: /components/{ApplicationComponentID}/components
    Returns: List of SectionLibrary items
    """
    # 1. Get the Wizard Step (ApplicationComponent)
    parent_component = models.WizardStep.query.get_or_404(id)
    
    # 2. Get links where wizard_step_id matches parent
    # wizard_step_id column -> WizardStep (Parent - was ApplicationComponent)
    # form_component_id column -> FormComponent (Child - was SectionLibrary)
    links = models.StepComponents.query.filter_by(
        wizard_step_id=id
    ).order_by(models.StepComponents.order_position).all()
    
    result = []
    for link in links:
        # 3. Get the Form/Table (FormComponent)
        child_section = models.FormComponent.query.get(link.form_component_id)
        if child_section:
            schema = FormComponentSchema()
            section_data = schema.dump(child_section)
            # Add link metadata
            section_data['component_id'] = child_section.id  # Frontend expects 'component_id' as the ID of the linked item
            section_data['order_position'] = link.order_position
            section_data['is_required'] = link.is_required
            section_data['conditional_logic'] = link.conditional_logic
            result.append(section_data)
    
    return jsonify({
        'section_id': parent_component.id,  # Frontend uses section_id to identify the parent
        'section_code': parent_component.code,
        'section_name': parent_component.name,
        'components': result  # Frontend expects list in 'components' key
    })


@commercial_app_bp.route('/components', methods=['POST'])
def create_component():
    """Create new section."""
    schema = WizardStepSchema()
    
    try:
        section = schema.load(request.get_json())
        db.session.add(section)
        db.session.commit()
        
        return jsonify(schema.dump(section)), 201
    
    except ValidationError as err:
        current_app.logger.error(f"[create_component] ValidationError: {err.messages}")
        return jsonify({'errors': err.messages}), 400


@commercial_app_bp.route('/components/<int:id>', methods=['PUT'])
def update_component(id):
    """Update section."""
    section = models.WizardStep.query.get_or_404(id)
    schema = WizardStepSchema()

    try:
        data = request.get_json()
        current_app.logger.info(f"[update_component] id={id} payload={data}")
        schema.load(data, instance=section, partial=True)
        db.session.commit()

        return jsonify(schema.dump(section))

    except ValidationError as err:
        current_app.logger.error(f"[update_component] ValidationError id={id}: {err.messages}")
        return jsonify({'errors': err.messages}), 400


@commercial_app_bp.route('/components/<int:id>', methods=['DELETE'])
def delete_component(id):
    """Soft delete section."""
    section = models.WizardStep.query.get_or_404(id)
    section.is_active = False
    db.session.commit()
    
    return jsonify({'message': 'Section deactivated successfully'})


@commercial_app_bp.route('/components/<int:component_id>/sections/<int:section_id>', methods=['POST'])
def link_section_to_component(component_id, section_id):
    """
    Link a Section (Child) to a Component (Parent).
    URL: /components/{ApplicationComponentID}/sections/{SectionLibraryID}
    
    component_id: ApplicationComponent (Wizard Step)
    section_id: SectionLibrary (Form/Table)
    """
    # Verify both exist
    parent_component = models.WizardStep.query.get_or_404(component_id)
    child_section = models.FormComponent.query.get_or_404(section_id)
    
    data = request.get_json() or {}
    
    # Check if link already exists
    # wizard_step_id column -> WizardStep (parent component)
    # form_component_id column -> FormComponent (child section)
    existing_link = models.StepComponents.query.filter_by(
        wizard_step_id=component_id,
        form_component_id=section_id
    ).first()
    
    if existing_link:
        # Update existing link
        existing_link.order_position = data.get('order_position', existing_link.order_position)
        existing_link.is_required = data.get('is_required', existing_link.is_required)
        existing_link.conditional_logic = data.get('conditional_logic', existing_link.conditional_logic)
        
        db.session.commit()
        
        schema = StepComponentsSchema()
        return jsonify(schema.dump(existing_link)), 200
    
    link = models.StepComponents(
        wizard_step_id=component_id,
        form_component_id=section_id,
        order_position=data.get('order_position', 0),
        is_required=data.get('is_required', False),
        conditional_logic=data.get('conditional_logic')
    )
    
    db.session.add(link)
    db.session.commit()
    
    schema = StepComponentsSchema()
    return jsonify(schema.dump(link)), 201


@commercial_app_bp.route('/components/<int:component_id>/sections/<int:section_id>', methods=['DELETE'])
def unlink_section_from_component(component_id, section_id):
    """
    Unlink a Section (Child) from a Component (Parent).
    """
    link = models.StepComponents.query.filter_by(
        wizard_step_id=component_id,
        form_component_id=section_id
    ).first_or_404()
    
    db.session.delete(link)
    db.session.commit()
    return jsonify({'message': 'Section unlinked successfully'})
    
    return jsonify({'message': 'Component unlinked successfully'})


# ============================================================================
# COVERAGE TYPES
# ============================================================================

