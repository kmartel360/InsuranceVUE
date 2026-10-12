from flask import jsonify, request, current_app
from marshmallow import ValidationError
import logging
logger = logging.getLogger(__name__)

from app.extensions import db
from app.api.schemas import (
    FormComponentSchema,
    TemplateSectionSchema,
    TemplateSectionComponentsSchema,
    CoverageTypeSchema,
    CoverageTemplateSchema,
    FormComponentListSchema,
    TemplateSectionListSchema,
    CoverageTypeListSchema,
    CoverageTemplateListSchema,
)
import models
from app.api.commercial_app import commercial_app_bp
from werkzeug.utils import secure_filename
import os
import json
from pathlib import Path
from app.services.template_engine import TemplateEngine
from app.services.section_processor import SectionProcessor, ApplicationProcessor


def _enforce_single_default(app_type):
    """Ensure at most one CoverageTemplate is is_default=True per category
    (including the None/global-fallback category). Must be called after
    app_type has been flushed/has an id."""
    if not app_type.is_default:
        return
    models.CoverageTemplate.query.filter(
        models.CoverageTemplate.id != app_type.id,
        models.CoverageTemplate.category == app_type.category,
    ).update({'is_default': False}, synchronize_session=False)



@commercial_app_bp.route('/coverage-templates', methods=['GET'])
def list_application_types():
    """List all application types."""
    is_active = request.args.get('is_active')
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 50, type=int)
    
    query = models.CoverageTemplate.query
    
    if is_active is not None:
        query = query.filter_by(is_active=is_active.lower() == 'true')
    
    total = query.count()
    app_types = query.order_by(models.CoverageTemplate.name).offset((page - 1) * limit).limit(limit).all()
    
    schema = CoverageTemplateListSchema()
    return jsonify(schema.dump({
        'application_types': app_types,
        'total': total,
        'page': page,
        'limit': limit
    }))


@commercial_app_bp.route('/coverage-templates/<int:id>', methods=['GET'])
def get_application_type(id):
    """Get single application type by ID."""
    app_type = models.CoverageTemplate.query.get_or_404(id)
    schema = CoverageTemplateSchema()
    return jsonify(schema.dump(app_type))


@commercial_app_bp.route('/coverage-templates/code/<string:code>', methods=['GET'])
def get_application_type_by_code(code):
    """Get application type by code."""
    app_type = models.CoverageTemplate.query.filter_by(code=code, is_active=True).first_or_404()
    schema = CoverageTemplateSchema()
    return jsonify(schema.dump(app_type))


@commercial_app_bp.route('/coverage-templates/<int:id>/full-config', methods=['GET'])
def get_application_type_full_config(id):
    """Return every wizard step's components in a single response.

    Replaces the per-step N+1 pattern where the wizard page fired one
    GET /components/<id>/components per step on every page load. Response is
    keyed by step id so the wizard can look up each step's components in O(1).
    """
    app_type = models.CoverageTemplate.query.get_or_404(id)
    section_config = app_type.section_config or {}
    step_ids = [s.get('step_id') for s in section_config.get('steps', []) if s.get('step_id')]

    if not step_ids:
        return jsonify({'application_type_id': id, 'steps': {}})

    steps = models.TemplateSection.query.filter(models.TemplateSection.id.in_(step_ids)).all()
    steps_by_id = {s.id: s for s in steps}

    # Single query for every link across all requested steps, instead of one
    # query per step.
    links = (
        models.TemplateSectionComponents.query
        .filter(models.TemplateSectionComponents.wizard_step_id.in_(step_ids))
        .order_by(models.TemplateSectionComponents.order_position)
        .all()
    )
    component_ids = {link.form_component_id for link in links}
    components_by_id = {
        c.id: c for c in models.FormComponent.query.filter(models.FormComponent.id.in_(component_ids)).all()
    } if component_ids else {}

    links_by_step: dict[int, list] = {}
    for link in links:
        links_by_step.setdefault(link.wizard_step_id, []).append(link)

    schema = FormComponentSchema()
    result = {}
    for step_id in step_ids:
        step = steps_by_id.get(step_id)
        if not step:
            continue
        components = []
        for link in links_by_step.get(step_id, []):
            child = components_by_id.get(link.form_component_id)
            if not child:
                continue
            section_data = schema.dump(child)
            section_data['component_id'] = child.id
            section_data['order_position'] = link.order_position
            section_data['is_required'] = link.is_required
            section_data['conditional_logic'] = link.conditional_logic
            components.append(section_data)
        result[str(step_id)] = {
            'section_id': step.id,
            'section_code': step.code,
            'section_name': step.name,
            'components': components,
        }

    return jsonify({'application_type_id': id, 'steps': result})


@commercial_app_bp.route('/coverage-templates', methods=['POST'])
def create_application_type():
    """Create new application type with optional template file upload."""
    from werkzeug.utils import secure_filename
    import os
    
    try:
        current_app.logger.info(f"=== CREATE APPLICATION TYPE ===")
        current_app.logger.info(f"Content-Type: {request.content_type}")
        current_app.logger.info(f"Files: {list(request.files.keys())}")
        current_app.logger.info(f"Form: {list(request.form.keys())}")
        
        # Check if this is multipart form data (file upload)
        if request.content_type and 'multipart/form-data' in request.content_type:
            # Get form fields
            name = request.form.get('name')
            code = request.form.get('code')
            description = request.form.get('description', '')
            category = request.form.get('category', '')
            is_default = request.form.get('is_default', 'false').lower() == 'true'
            enabled_components = json.loads(request.form.get('enabled_components', '[]'))
            
            current_app.logger.info(f"Name: {name}, Code: {code}")
            
            if not name or not code:
                return jsonify({'error': 'name and code are required'}), 400

            # Make code unique by appending _2, _3, etc. if it already exists
            unique_code = code
            suffix = 2
            while models.CoverageTemplate.query.filter_by(code=unique_code).first():
                unique_code = f"{code}_{suffix}"
                suffix += 1
            code = unique_code

            # Create application type
            app_type = models.CoverageTemplate(
                name=name,
                code=code,
                description=description,
                category=category or None,
                is_default=is_default,
                enabled_components=enabled_components,
                section_config={"steps": []},
                is_active=True
            )
            
            # Handle template file if provided
            if 'template_file' in request.files:
                file = request.files['template_file']
                current_app.logger.info(f"Template file found: {file.filename}")
                
                if file and file.filename:
                    # Suffix the filename with the app code to prevent collisions
                    from pathlib import Path as _Path
                    _orig = secure_filename(file.filename)
                    _stem, _suf = _Path(_orig).stem, _Path(_orig).suffix
                    filename = f"{_stem}_{secure_filename(code)}{_suf}"
                    from pathlib import Path
                    from app.utils.document_service import DocumentService
                    template_dir = Path('instance/document_templates')
                    DocumentService.ensure_directory(template_dir)
                    file_path = template_dir / filename
                    
                    current_app.logger.info(f"Saving file to: {file_path}")
                    file.save(str(file_path))

                    # Get file size
                    file_size = os.path.getsize(str(file_path))
                    current_app.logger.info(f"File saved, size: {file_size}")

                    _ext = Path(filename).suffix.lower()
                    _is_pdf = _ext == '.pdf'
                    _mime = 'application/pdf' if _is_pdf else 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
                    _ttype = 'pdf_form' if _is_pdf else 'docx'

                    # Create CommAppDocumentTemplate record
                    doc_template = models.CommAppDocumentTemplate(
                        name=f"{name} Template",
                        description=f"Template for {name}",
                        file_path=str(file_path),
                        file_size=file_size,
                        mime_type=_mime,
                        template_type=_ttype,
                        category='commercial_application',
                        is_active=True
                    )
                    current_app.logger.info(f"Created CommAppDocumentTemplate: {doc_template}")
                    
                    db.session.add(doc_template)
                    db.session.flush()  # Get the ID
                    
                    current_app.logger.info(f"Template ID: {doc_template.id}")
                    
                    # Link to application type
                    app_type.template_id = doc_template.id
            else:
                current_app.logger.info("No template_file in request.files")
            
            db.session.add(app_type)
            db.session.flush()
            _enforce_single_default(app_type)
            db.session.commit()
            
            current_app.logger.info(f"Application type created with ID: {app_type.id}, template_id: {app_type.template_id}")
            
            schema = CoverageTemplateSchema()
            return jsonify(schema.dump(app_type)), 201
        else:
            # JSON request (no file upload)
            schema = CoverageTemplateSchema()
            app_type = schema.load(request.get_json())
            if not app_type.section_config:
                app_type.section_config = {"steps": []}
            if app_type.enabled_components is None:
                app_type.enabled_components = []
            db.session.add(app_type)
            db.session.flush()
            _enforce_single_default(app_type)
            db.session.commit()
            return jsonify(schema.dump(app_type)), 201
    
    except ValidationError as err:
        current_app.logger.error(f"ValidationError: {err.messages}")
        db.session.rollback()
        return jsonify({'errors': err.messages}), 400
    except Exception as e:
        current_app.logger.error(f"Exception: {str(e)}", exc_info=True)
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500


@commercial_app_bp.route('/coverage-templates/<int:id>', methods=['PUT'])
def update_application_type(id):
    """Update application type."""
    app_type = models.CoverageTemplate.query.get_or_404(id)
    schema = CoverageTemplateSchema()
    
    try:
        schema.load(request.get_json(), instance=app_type, partial=True)
        _enforce_single_default(app_type)
        db.session.commit()
        
        return jsonify(schema.dump(app_type))
    
    except ValidationError as err:
        return jsonify({'errors': err.messages}), 400


@commercial_app_bp.route('/coverage-templates/<int:id>', methods=['DELETE'])
def delete_application_type(id):
    """Soft delete application type."""
    app_type = models.CoverageTemplate.query.get_or_404(id)
    app_type.is_active = False
    db.session.commit()
    
    return jsonify({'message': 'Application type deactivated successfully'})


@commercial_app_bp.route('/coverage-templates/<int:id>/placeholder-reference', methods=['GET'])
def generate_placeholder_reference(id):
    """Generate a Word document showing all placeholders for an application type."""
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from io import BytesIO
    
    app_type = models.CoverageTemplate.query.get_or_404(id)
    
    # Create new Word document
    doc = Document()
    
    # Set default font for entire document to Times New Roman 10pt
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    
    # Add title
    title = doc.add_heading(f'Placeholder Reference: {app_type.name}', level=1)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in title.runs:
        run.font.name = 'Times New Roman'
        run.font.size = Pt(14)
        run.font.color.rgb = RGBColor(0, 0, 0)
    
    # Add description
    desc = doc.add_paragraph(f'This document lists all available placeholders for the {app_type.name} application type.')
    desc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in desc.runs:
        run.font.name = 'Times New Roman'
        run.font.size = Pt(10)
        run.font.color.rgb = RGBColor(0, 0, 0)
    doc.add_paragraph()  # Empty line
    
    # Collect all sections and fields
    section_config = app_type.section_config or {}
    steps = section_config.get('steps', [])
    
    if not steps:
        doc.add_paragraph('No sections configured for this application type.')
    else:
        # Collect unique section IDs from wizard config (uses 'components' not 'sections')
        section_ids = set()
        for step in steps:
            # The key is 'components' which contains section IDs
            step_components = step.get('components', [])
            if isinstance(step_components, list):
                section_ids.update(step_components)
        
        # Load section details
        sections = models.FormComponent.query.filter(
            models.FormComponent.id.in_(section_ids)
        ).all()
        
        # Sort sections by the order they appear in wizard steps
        section_order = []
        for step in steps:
            step_components = step.get('components', [])
            if isinstance(step_components, list):
                section_order.extend([sid for sid in step_components if sid not in section_order])
        
        # Create a lookup dictionary for sections
        section_dict = {s.id: s for s in sections}
        
        # Process sections in order they appear in wizard
        ordered_sections = [section_dict[sid] for sid in section_order if sid in section_dict]
        
        # Process each section
        for section in ordered_sections:
            # Add section heading
            doc.add_heading(section.name, level=2)
            # Format section heading
            for paragraph in doc.paragraphs[-1:]:
                for run in paragraph.runs:
                    run.font.name = 'Times New Roman'
                    run.font.size = Pt(12)
                    run.font.color.rgb = RGBColor(0, 0, 0)
            
            if section.description:
                desc_para = doc.add_paragraph(section.description)
                desc_para.italic = True
                for run in desc_para.runs:
                    run.font.name = 'Times New Roman'
                    run.font.size = Pt(10)
                    run.font.color.rgb = RGBColor(0, 0, 0)
            
            # Get fields from field_schema
            field_schema = section.field_schema
            
            # Handle both dict and list formats
            if isinstance(field_schema, dict):
                fields = field_schema.get('fields', [])
            else:
                fields = field_schema or []
            
            if not fields:
                doc.add_paragraph('No fields defined for this section.')
                doc.add_paragraph()  # Empty line
                continue
            
            # Check if this is a repeater section
            is_repeater = section.section_type == 'repeater' or (isinstance(field_schema, dict) and field_schema.get('type') == 'repeater')
            
            # For repeaters, determine max rows (default to common patterns: 3, 6, or 10)
            max_rows = 3  # default
            if is_repeater and isinstance(field_schema, dict):
                max_rows = field_schema.get('max_rows', 3)
            
            # Create table for this section's fields
            table = doc.add_table(rows=1, cols=3)
            table.style = 'Light Grid Accent 1'
            
            # Header row
            header_cells = table.rows[0].cells
            header_cells[0].text = 'Field Label'
            header_cells[1].text = 'Word Placeholder'
            header_cells[2].text = 'Field Type'
            
            # Make header bold
            for cell in header_cells:
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.bold = True
                        run.font.name = 'Times New Roman'
                        run.font.size = Pt(10)
                        run.font.color.rgb = RGBColor(0, 0, 0)
            
            # Add field rows
            for field in fields:
                field_name = field.get('name', '')
                field_label = field.get('label', field_name)
                field_type = field.get('type', 'text')
                
                if not field_name:
                    continue
                
                # For radio fields, generate separate checkbox placeholders for each option
                if field_type == 'radio':
                    options = field.get('options', [])
                    if not options:
                        continue
                    
                    for option in options:
                        # Normalize option to lowercase and replace spaces/special chars with underscore
                        option_normalized = option.lower().replace(' ', '_').replace('-', '_')
                        # Remove field name prefix if it starts with chk_ (to avoid duplication)
                        base_name = field_name.replace('chk_', '') if field_name.startswith('chk_') else field_name
                        option_placeholder_name = f'chk_{base_name}_{option_normalized}'
                        placeholder = f'{{{{{option_placeholder_name}}}}}'
                        
                        row_cells = table.add_row().cells
                        row_cells[0].text = f'{field_label} - {option}'
                        row_cells[1].text = placeholder
                        row_cells[2].text = 'radio (checkbox)'
                        
                        # Format all cells with Times New Roman 10pt black
                        for cell in row_cells:
                            for paragraph in cell.paragraphs:
                                for run in paragraph.runs:
                                    run.font.name = 'Times New Roman'
                                    run.font.size = Pt(10)
                                    run.font.color.rgb = RGBColor(0, 0, 0)
                    
                    continue  # Skip normal field processing for radio
                
                # For repeater fields, generate numbered placeholders
                if is_repeater:
                    for i in range(1, max_rows + 1):
                        numbered_name = f'{field_name}_{i}'
                        numbered_label = f'{field_label} (Row {i})'
                        placeholder = f'{{{{{numbered_name}}}}}'
                        
                        row_cells = table.add_row().cells
                        row_cells[0].text = numbered_label
                        row_cells[1].text = placeholder
                        row_cells[2].text = f'{field_type} (repeater)'
                        
                        # Format all cells with Times New Roman 10pt black
                        for cell in row_cells:
                            for paragraph in cell.paragraphs:
                                for run in paragraph.runs:
                                    run.font.name = 'Times New Roman'
                                    run.font.size = Pt(10)
                                    run.font.color.rgb = RGBColor(0, 0, 0)
                else:
                    # Regular field - single placeholder
                    placeholder = f'{{{{{field_name}}}}}'
                    
                    row_cells = table.add_row().cells
                    row_cells[0].text = field_label
                    row_cells[1].text = placeholder
                    row_cells[2].text = field_type
                    
                    # Format all cells with Times New Roman 10pt black
                    for cell in row_cells:
                        for paragraph in cell.paragraphs:
                            for run in paragraph.runs:
                                run.font.name = 'Times New Roman'
                                run.font.size = Pt(10)
                                run.font.color.rgb = RGBColor(0, 0, 0)
            
            doc.add_paragraph()  # Empty line between sections
    
    # Add footer with generation info
    doc.add_paragraph()
    footer = doc.add_paragraph(f'Generated for {app_type.code}')
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in footer.runs:
        run.font.name = 'Times New Roman'
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(0, 0, 0)
        run.italic = True
    
    # Save to BytesIO
    buffer = BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    
    # Return file
    from flask import send_file
    return send_file(
        buffer,
        as_attachment=True,
        download_name=f'{app_type.code}_placeholder_reference.docx',
        mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    )


# ============================================================================
# VALIDATION & PROCESSING UTILITIES
# ============================================================================

@commercial_app_bp.route('/validate/section/<string:section_code>', methods=['POST'])
def validate_section_data(section_code):
    """
    Validate form data against section schema.
    
    Request Body: Form data for the section
    
    Returns:
        200: Validation result with errors if any
    """
    try:
        processor = SectionProcessor(section_code)
        data = request.get_json() or {}
        
        is_valid, errors = processor.validate_data(data)
        
        return jsonify({
            'is_valid': is_valid,
            'errors': errors,
            'section_code': section_code,
            'section_name': processor.name
        })
    
    except ValueError as e:
        return jsonify({'error': str(e)}), 404


@commercial_app_bp.route('/validate/coverage-template/<int:application_type_id>', methods=['POST'])
def validate_application_data(application_type_id):
    """
    Validate complete application data.
    
    Request Body: Complete form data with section keys
    
    Returns:
        200: Validation result with errors by section
    """
    try:
        processor = ApplicationProcessor(application_type_id)
        data = request.get_json() or {}
        
        is_valid, errors_by_section = processor.validate_application(data)
        
        return jsonify({
            'is_valid': is_valid,
            'errors_by_section': errors_by_section,
            'application_type_id': application_type_id
        })
    
    except ValueError as e:
        return jsonify({'error': str(e)}), 404
