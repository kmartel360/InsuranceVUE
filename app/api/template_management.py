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


def register_blueprint(app):
    pass  # Registered via app/__init__.py
