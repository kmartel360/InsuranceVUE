from flask import jsonify, request, current_app
from marshmallow import ValidationError
import logging
logger = logging.getLogger(__name__)

from app.extensions import db
from app.api.schemas import (
    FormComponentSchema,
    TemplateSectionSchema,
    TemplateSectionComponentsSchema,
    CoverageTemplateSchema,
    FormComponentListSchema,
    TemplateSectionListSchema,
    CoverageTemplateListSchema,
)
import models
from app.api.commercial_app import commercial_app_bp


@commercial_app_bp.route('/section-library', methods=['GET'])
def list_sections_library():
    section_type = request.args.get('section_type')
    category = request.args.get('category')
    is_active = request.args.get('is_active')
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 200, type=int)

    query = models.FormComponent.query

    if section_type:
        query = query.filter_by(section_type=section_type)
    if category:
        query = query.filter_by(category=category)
    if is_active is not None:
        query = query.filter_by(is_active=is_active.lower() == 'true')

    total = query.count()
    components = query.order_by(models.FormComponent.category, models.FormComponent.name).offset((page - 1) * limit).limit(limit).all()

    # Return distinct categories for the filter UI
    all_categories = [r[0] for r in db.session.query(models.FormComponent.category).filter(
        models.FormComponent.category.isnot(None)
    ).distinct().order_by(models.FormComponent.category).all()]

    schema = FormComponentListSchema()
    result = schema.dump({'components': components, 'total': total, 'page': page, 'limit': limit})
    result['categories'] = all_categories
    return jsonify(result)


@commercial_app_bp.route('/section-library/<int:id>', methods=['GET'])
def get_section_from_library(id):
    """Get single component by ID."""
    component = models.FormComponent.query.get_or_404(id)
    schema = FormComponentSchema()
    return jsonify(schema.dump(component))


@commercial_app_bp.route('/section-library', methods=['POST'])
def create_section_in_library():
    """Create new component."""
    schema = FormComponentSchema()

    try:
        data = request.get_json()
        current_app.logger.info(f"[create_section_in_library] payload keys: {list(data.keys()) if data else None}")

        # Ensure code uniqueness by appending _2, _3, etc.
        base_code = (data.get('code') or '').strip()
        unique_code = base_code
        suffix = 2
        while models.FormComponent.query.filter_by(code=unique_code).first():
            unique_code = f"{base_code}_{suffix}"
            suffix += 1
        data['code'] = unique_code

        component = schema.load(data)
        db.session.add(component)
        db.session.commit()

        return jsonify(schema.dump(component)), 201

    except ValidationError as err:
        current_app.logger.error(f"[create_section_in_library] ValidationError: {err.messages}")
        return jsonify({'errors': err.messages}), 400
    except Exception as e:
        current_app.logger.error(f"[create_section_in_library] Exception: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500


def _fields_by_uid(field_schema):
    """Map each field's stable _uid -> its current name/key, for diffing renames."""
    fields = (field_schema or {}).get('fields') or []
    result = {}
    for f in fields:
        uid = f.get('_uid')
        key = f.get('name') or f.get('key')
        if uid and key:
            result[uid] = key
    return result


@commercial_app_bp.route('/section-library/<int:id>', methods=['PUT'])
def update_section_in_library(id):
    """Update component.

    Also cascades any component-code or field-key rename into every
    CommercialPolicyCoverage.coverage_data record and DocumentTemplate field
    mapping that referenced the old code/key — see field_rename_service.
    """
    component = models.FormComponent.query.get_or_404(id)
    schema = FormComponentSchema()

    try:
        data = request.get_json()
        current_app.logger.info(f"[update_section_in_library] id={id} payload keys: {list(data.keys()) if data else None}")

        new_code = (data.get('code') or '').strip() if data else None
        if new_code and new_code != component.code:
            if models.FormComponent.query.filter(models.FormComponent.code == new_code, models.FormComponent.id != id).first():
                return jsonify({'errors': {'code': [f'Code "{new_code}" is already used by another component.']}}), 400

        old_code = component.code
        old_fields_by_uid = _fields_by_uid(component.field_schema)

        schema.load(data, instance=component, partial=True)

        new_fields_by_uid = _fields_by_uid(component.field_schema)
        key_renames = [
            (old_key, new_fields_by_uid[uid])
            for uid, old_key in old_fields_by_uid.items()
            if uid in new_fields_by_uid and new_fields_by_uid[uid] != old_key
        ]

        from app.services.commercial_app.field_rename_service import cascade_component_rename
        rename_summary = cascade_component_rename(old_code, component.code, key_renames)

        db.session.commit()

        result = schema.dump(component)
        if rename_summary['coverage_records_updated'] or rename_summary['template_mappings_updated']:
            result['_rename_cascade'] = rename_summary
        return jsonify(result)

    except ValidationError as err:
        db.session.rollback()
        current_app.logger.error(f"[update_section_in_library] ValidationError id={id}: {err.messages}")
        return jsonify({'errors': err.messages}), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"[update_section_in_library] Exception id={id}: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@commercial_app_bp.route('/section-library/<int:id>', methods=['DELETE'])
def delete_section_from_library(id):
    """Soft delete component."""
    component = models.FormComponent.query.get_or_404(id)
    component.is_active = False
    db.session.commit()
    return jsonify({'message': 'Component deactivated successfully'})


@commercial_app_bp.route('/section-library/<int:id>/permanent', methods=['DELETE'])
def permanently_delete_section(id):
    """Hard delete — removes the component and all step links."""
    component = models.FormComponent.query.get_or_404(id)
    db.session.delete(component)
    db.session.commit()
    return jsonify({'message': 'Component permanently deleted'})


@commercial_app_bp.route('/section-library/<int:id>/usage', methods=['GET'])
def get_section_usage(id):
    """Get usage information for a component."""
    component = models.FormComponent.query.get_or_404(id)
    
    # Find all sections using this component
    section_links = models.TemplateSectionComponents.query.filter_by(form_component_id=id).all()
    sections = []
    
    for link in section_links:
        section = models.TemplateSection.query.get(link.wizard_step_id)
        if section:
            sections.append({
                'section_id': section.id,
                'section_code': section.code,
                'section_name': section.name,
                'is_required': link.is_required,
                'order_position': link.order_position
            })
    
    return jsonify({
        'component_id': component.id,
        'component_code': component.code,
        'component_name': component.name,
        'usage_count': len(sections),
        'used_in_components': sections
    })


# ============================================================================


# ──────────────────────────────────────────────────────────────────────────


@commercial_app_bp.route('/section-schema/<string:section_code>', methods=['GET'])
def get_section_schema(section_code):
    """
    Get complete schema for a section including component details.
    
    Returns:
        200: Section schema with all component configurations
    """
    try:
        processor = SectionProcessor(section_code)
        schema = processor.get_section_schema()
        
        return jsonify(schema)
    
    except ValueError as e:
        return jsonify({'error': str(e)}), 404


# ============================================================================
# REGISTER BLUEPRINT
# ============================================================================

def register_blueprint(app):
    """Register template management blueprint with app."""
    app.register_blueprint(template_mgmt_bp)


