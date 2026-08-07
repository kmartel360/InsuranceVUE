"""
Template Management API for Modular Commercial Document System
Phase 2 - Backend Services

Provides REST API endpoints for:
1. Commercial Document Templates (CRUD + placeholder extraction)
2. Component Library (CRUD + usage tracking)
3. Application Sections (CRUD + component management)
4. Section Components (Junction table management)
5. Coverage Types (CRUD + dependency management)
6. Application Types (CRUD + wizard configuration)

Reference: docs/MODULAR_DOCUMENT_SYSTEM_DESIGN.md
"""

from flask import Blueprint, jsonify, request, current_app
import logging
logger = logging.getLogger(__name__)
from werkzeug.utils import secure_filename
from marshmallow import ValidationError
import os
import json
from pathlib import Path

from app.extensions import db
from app.api.schemas import (
    CommAppDocumentTemplateSchema,
    FormComponentSchema,
    WizardStepSchema,
    StepComponentsSchema,
    CoverageTypeSchema,
    ApplicationTypeSchema,
    CommAppDocumentTemplateListSchema,
    FormComponentListSchema,
    WizardStepListSchema,
    CoverageTypeListSchema,
    ApplicationTypeListSchema
)
import models
from app.services.template_engine import TemplateEngine, extract_placeholders_from_file
from app.services.section_processor import SectionProcessor, ApplicationProcessor


# Create blueprint
template_mgmt_bp = Blueprint('template_management', __name__, url_prefix='/api/template-management')


@template_mgmt_bp.before_request
def _guard_writes():
    """Require admin for all mutating requests; reads require only authentication."""
    from flask import g, request as _req
    from app.api.utils import require_admin, require_auth
    if _req.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
        return require_admin()
    return require_auth()


# ============================================================================
# COMMERCIAL DOCUMENT TEMPLATES
# ============================================================================

@template_mgmt_bp.route('/templates', methods=['GET'])
def list_templates():
    """
    List all commercial document templates.
    
    Query Parameters:
    - category: Filter by category (commercial_application, certificate, letter)
    - is_active: Filter by active status (true/false)
    - page: Page number (default: 1)
    - limit: Items per page (default: 50)
    
    Returns:
        200: List of templates with pagination
    """
    category = request.args.get('category')
    is_active = request.args.get('is_active')
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 50, type=int)
    
    query = models.CommAppDocumentTemplate.query
    
    if category:
        query = query.filter_by(category=category)
    
    if is_active is not None:
        query = query.filter_by(is_active=is_active.lower() == 'true')
    
    total = query.count()
    templates = query.order_by(
        models.CommAppDocumentTemplate.uploaded_at.desc()
    ).offset((page - 1) * limit).limit(limit).all()
    
    schema = CommAppDocumentTemplateListSchema()
    return jsonify(schema.dump({
        'templates': templates,
        'total': total,
        'page': page,
        'limit': limit
    }))


@template_mgmt_bp.route('/templates/<int:id>', methods=['GET'])
def get_template(id):
    """Get single template by ID."""
    template = models.CommAppDocumentTemplate.query.get_or_404(id)
    schema = CommAppDocumentTemplateSchema()
    return jsonify(schema.dump(template))


@template_mgmt_bp.route('/templates', methods=['POST'])
def upload_template():
    """
    Upload new Word template.
    
    Request:
        multipart/form-data with:
        - file: Word document (.docx)
        - name: Template name
        - description: Template description
        - category: Template category
    
    Returns:
        201: Created template with extracted placeholders
        400: Validation error
    """
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    allowed_extensions = ('.docx', '.pdf')
    if not file.filename.lower().endswith(allowed_extensions):
        return jsonify({'error': 'Only .docx or .pdf files are supported'}), 400
    
    is_pdf = file.filename.lower().endswith('.pdf')
    
    # Get form data
    name = request.form.get('name')
    description = request.form.get('description', '')
    category = request.form.get('category', 'commercial_application')
    
    if not name:
        return jsonify({'error': 'Template name is required'}), 400
    
    # Save file
    filename = secure_filename(file.filename)
    upload_folder = current_app.config.get('TEMPLATE_FOLDER', 'instance/document_templates')
    
    from pathlib import Path
    from app.utils.document_service import DocumentService
    DocumentService.ensure_directory(Path(upload_folder))
    
    file_path = os.path.join(upload_folder, filename)
    file.save(file_path)
    
    file_size = os.path.getsize(file_path)
    
    try:
        if is_pdf:
            from app.utils.documents.template_service import TemplateService
            acroform_fields = TemplateService.extract_pdf_fields(file_path)
            placeholders = acroform_fields
            placeholder_count = len(acroform_fields)
            template_type = 'pdf_form'
            mime = 'application/pdf'
        else:
            # Extract placeholders
            placeholders = extract_placeholders_from_file(file_path)
            placeholder_count = len(placeholders)
            template_type = 'docx'
            mime = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        
        # Create template record
        template = models.CommAppDocumentTemplate(
            name=name,
            description=description,
            category=category,
            file_path=file_path,
            file_size=file_size,
            mime_type=mime,
            placeholders=placeholders,
            placeholder_count=placeholder_count,
            template_type=template_type,
            uploaded_by=request.headers.get('X-User-Email', 'system'),
            is_active=True
        )
        
        db.session.add(template)
        db.session.commit()
        
        schema = CommAppDocumentTemplateSchema()
        return jsonify(schema.dump(template)), 201
    
    except Exception as e:
        # Clean up file on error
        if os.path.exists(file_path):
            os.remove(file_path)
        return jsonify({'error': f'Failed to process template: {str(e)}'}), 500


@template_mgmt_bp.route('/templates/<int:id>', methods=['PUT'])
def update_template(id):
    """Update template metadata."""
    template = models.CommAppDocumentTemplate.query.get_or_404(id)
    schema = CommAppDocumentTemplateSchema()
    
    try:
        data = request.get_json()
        schema.load(data, instance=template, partial=True)
        db.session.commit()
        
        return jsonify(schema.dump(template))
    
    except ValidationError as err:
        return jsonify({'errors': err.messages}), 400


@template_mgmt_bp.route('/templates/<int:id>/placeholders', methods=['POST'])
def refresh_placeholders(id):
    """
    Re-extract placeholders from template file.
    
    Returns:
        200: Updated template with new placeholders
    """
    template = models.CommAppDocumentTemplate.query.get_or_404(id)
    
    try:
        engine = TemplateEngine(template=template)
        count, placeholders = engine.update_template_placeholders()
        
        schema = CommAppDocumentTemplateSchema()
        return jsonify({
            'template': schema.dump(template),
            'extracted_count': count,
            'placeholders': placeholders
        })
    
    except Exception as e:
        return jsonify({'error': 'An unexpected error occurred'}), 500


@template_mgmt_bp.route('/templates/<int:id>', methods=['DELETE'])
def delete_template(id):
    """Soft delete template (set is_active=False)."""
    template = models.CommAppDocumentTemplate.query.get_or_404(id)
    template.is_active = False
    db.session.commit()
    
    return jsonify({'message': 'Template deactivated successfully'})


# ============================================================================
# SECTION LIBRARY (Reusable Form Sections)
# ============================================================================

@template_mgmt_bp.route('/section-library', methods=['GET'])
def list_sections_library():
    """
    List all components in the library.
    
    Query Parameters:
    - section_type: Filter by type (form, table, repeater, conditional)
    - is_active: Filter by active status
    - page, limit: Pagination
    """
    section_type = request.args.get('section_type')
    is_active = request.args.get('is_active')
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 50, type=int)
    
    query = models.FormComponent.query
    
    if section_type:
        query = query.filter_by(section_type=section_type)
    
    if is_active is not None:
        query = query.filter_by(is_active=is_active.lower() == 'true')
    
    total = query.count()
    components = query.order_by(models.FormComponent.code).offset((page - 1) * limit).limit(limit).all()
    
    schema = FormComponentListSchema()
    return jsonify(schema.dump({
        'components': components,
        'total': total,
        'page': page,
        'limit': limit
    }))


@template_mgmt_bp.route('/section-library/<int:id>', methods=['GET'])
def get_section_from_library(id):
    """Get single component by ID."""
    component = models.FormComponent.query.get_or_404(id)
    schema = FormComponentSchema()
    return jsonify(schema.dump(component))


@template_mgmt_bp.route('/section-library', methods=['POST'])
def create_section_in_library():
    """Create new component."""
    schema = FormComponentSchema()
    
    try:
        component = schema.load(request.get_json())
        db.session.add(component)
        db.session.commit()
        
        return jsonify(schema.dump(component)), 201
    
    except ValidationError as err:
        return jsonify({'errors': err.messages}), 400


@template_mgmt_bp.route('/section-library/<int:id>', methods=['PUT'])
def update_section_in_library(id):
    """Update component."""
    component = models.FormComponent.query.get_or_404(id)
    schema = FormComponentSchema()
    
    try:
        schema.load(request.get_json(), instance=component, partial=True)
        db.session.commit()
        
        return jsonify(schema.dump(component))
    
    except ValidationError as err:
        return jsonify({'errors': err.messages}), 400


@template_mgmt_bp.route('/section-library/<int:id>', methods=['DELETE'])
def delete_section_from_library(id):
    """Soft delete component."""
    component = models.FormComponent.query.get_or_404(id)
    component.is_active = False
    db.session.commit()
    
    return jsonify({'message': 'Component deactivated successfully'})


@template_mgmt_bp.route('/section-library/<int:id>/usage', methods=['GET'])
def get_section_usage(id):
    """Get usage information for a component."""
    component = models.FormComponent.query.get_or_404(id)
    
    # Find all sections using this component
    section_links = models.StepComponents.query.filter_by(form_component_id=id).all()
    sections = []
    
    for link in section_links:
        section = models.WizardStep.query.get(link.wizard_step_id)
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
# APPLICATION COMPONENTS (Wizard Steps)
# ============================================================================

@template_mgmt_bp.route('/components', methods=['GET'])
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


@template_mgmt_bp.route('/components/<int:id>', methods=['GET'])
def get_section(id):
    """Get single section by ID."""
    section = models.WizardStep.query.get_or_404(id)
    schema = WizardStepSchema()
    return jsonify(schema.dump(section))


@template_mgmt_bp.route('/components/<int:id>/components', methods=['GET'])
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


@template_mgmt_bp.route('/components', methods=['POST'])
def create_component():
    """Create new section."""
    schema = WizardStepSchema()
    
    try:
        section = schema.load(request.get_json())
        db.session.add(section)
        db.session.commit()
        
        return jsonify(schema.dump(section)), 201
    
    except ValidationError as err:
        return jsonify({'errors': err.messages}), 400


@template_mgmt_bp.route('/components/<int:id>', methods=['PUT'])
def update_component(id):
    """Update section."""
    section = models.WizardStep.query.get_or_404(id)
    schema = WizardStepSchema()
    
    try:
        schema.load(request.get_json(), instance=section, partial=True)
        db.session.commit()
        
        return jsonify(schema.dump(section))
    
    except ValidationError as err:
        return jsonify({'errors': err.messages}), 400


@template_mgmt_bp.route('/components/<int:id>', methods=['DELETE'])
def delete_component(id):
    """Soft delete section."""
    section = models.WizardStep.query.get_or_404(id)
    section.is_active = False
    db.session.commit()
    
    return jsonify({'message': 'Section deactivated successfully'})


@template_mgmt_bp.route('/components/<int:component_id>/sections/<int:section_id>', methods=['POST'])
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


@template_mgmt_bp.route('/components/<int:component_id>/sections/<int:section_id>', methods=['DELETE'])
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

@template_mgmt_bp.route('/coverages', methods=['GET'])
def list_coverages():
    """List all coverage types."""
    category = request.args.get('category')
    is_active = request.args.get('is_active')
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 50, type=int)
    
    query = models.CoverageType.query
    
    if category:
        query = query.filter_by(category=category)
    
    if is_active is not None:
        query = query.filter_by(is_active=is_active.lower() == 'true')
    
    total = query.count()
    coverages = query.order_by(models.CoverageType.order_priority).offset((page - 1) * limit).limit(limit).all()
    
    schema = CoverageTypeListSchema()
    return jsonify(schema.dump({
        'coverages': coverages,
        'total': total,
        'page': page,
        'limit': limit
    }))


@template_mgmt_bp.route('/coverages/<int:id>', methods=['GET'])
def get_coverage(id):
    """Get single coverage type by ID."""
    coverage = models.CoverageType.query.get_or_404(id)
    schema = CoverageTypeSchema()
    return jsonify(schema.dump(coverage))


@template_mgmt_bp.route('/coverages', methods=['POST'])
def create_coverage():
    """Create new coverage type."""
    schema = CoverageTypeSchema()
    
    try:
        coverage = schema.load(request.get_json())
        db.session.add(coverage)
        db.session.commit()
        
        return jsonify(schema.dump(coverage)), 201
    
    except ValidationError as err:
        return jsonify({'errors': err.messages}), 400


@template_mgmt_bp.route('/coverages/<int:id>', methods=['PUT'])
def update_coverage(id):
    """Update coverage type."""
    coverage = models.CoverageType.query.get_or_404(id)
    schema = CoverageTypeSchema()
    
    try:
        schema.load(request.get_json(), instance=coverage, partial=True)
        db.session.commit()
        
        return jsonify(schema.dump(coverage))
    
    except ValidationError as err:
        return jsonify({'errors': err.messages}), 400


@template_mgmt_bp.route('/coverages/<int:id>', methods=['DELETE'])
def delete_coverage(id):
    """Soft delete coverage type."""
    coverage = models.CoverageType.query.get_or_404(id)
    coverage.is_active = False
    db.session.commit()
    
    return jsonify({'message': 'Coverage type deactivated successfully'})


# ============================================================================
# APPLICATION TYPES
# ============================================================================

@template_mgmt_bp.route('/application-types', methods=['GET'])
def list_application_types():
    """List all application types."""
    is_active = request.args.get('is_active')
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 50, type=int)
    
    query = models.ApplicationType.query
    
    if is_active is not None:
        query = query.filter_by(is_active=is_active.lower() == 'true')
    
    total = query.count()
    app_types = query.order_by(models.ApplicationType.name).offset((page - 1) * limit).limit(limit).all()
    
    schema = ApplicationTypeListSchema()
    return jsonify(schema.dump({
        'application_types': app_types,
        'total': total,
        'page': page,
        'limit': limit
    }))


@template_mgmt_bp.route('/application-types/<int:id>', methods=['GET'])
def get_application_type(id):
    """Get single application type by ID."""
    app_type = models.ApplicationType.query.get_or_404(id)
    schema = ApplicationTypeSchema()
    return jsonify(schema.dump(app_type))


@template_mgmt_bp.route('/application-types/code/<string:code>', methods=['GET'])
def get_application_type_by_code(code):
    """Get application type by code."""
    app_type = models.ApplicationType.query.filter_by(code=code, is_active=True).first_or_404()
    schema = ApplicationTypeSchema()
    return jsonify(schema.dump(app_type))


@template_mgmt_bp.route('/application-types', methods=['POST'])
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
            enabled_components = json.loads(request.form.get('enabled_components', '[]'))
            
            current_app.logger.info(f"Name: {name}, Code: {code}")
            
            if not name or not code:
                return jsonify({'error': 'name and code are required'}), 400
            
            # Create application type
            app_type = models.ApplicationType(
                name=name,
                code=code,
                description=description,
                enabled_components=enabled_components,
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
            db.session.commit()
            
            current_app.logger.info(f"Application type created with ID: {app_type.id}, template_id: {app_type.template_id}")
            
            schema = ApplicationTypeSchema()
            return jsonify(schema.dump(app_type)), 201
        else:
            # JSON request (no file upload)
            schema = ApplicationTypeSchema()
            app_type = schema.load(request.get_json())
            db.session.add(app_type)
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


@template_mgmt_bp.route('/application-types/<int:id>', methods=['PUT'])
def update_application_type(id):
    """Update application type."""
    app_type = models.ApplicationType.query.get_or_404(id)
    schema = ApplicationTypeSchema()
    
    try:
        schema.load(request.get_json(), instance=app_type, partial=True)
        db.session.commit()
        
        return jsonify(schema.dump(app_type))
    
    except ValidationError as err:
        return jsonify({'errors': err.messages}), 400


@template_mgmt_bp.route('/application-types/<int:id>', methods=['DELETE'])
def delete_application_type(id):
    """Soft delete application type."""
    app_type = models.ApplicationType.query.get_or_404(id)
    app_type.is_active = False
    db.session.commit()
    
    return jsonify({'message': 'Application type deactivated successfully'})


@template_mgmt_bp.route('/application-types/<int:id>/placeholder-reference', methods=['GET'])
def generate_placeholder_reference(id):
    """Generate a Word document showing all placeholders for an application type."""
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from io import BytesIO
    
    app_type = models.ApplicationType.query.get_or_404(id)
    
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
    wizard_config = app_type.wizard_config or {}
    steps = wizard_config.get('steps', [])
    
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

@template_mgmt_bp.route('/validate/section/<string:section_code>', methods=['POST'])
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


@template_mgmt_bp.route('/validate/application/<int:application_type_id>', methods=['POST'])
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


@template_mgmt_bp.route('/section-schema/<string:section_code>', methods=['GET'])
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


