"""
Template Management API

Endpoints for managing document templates:
- Upload templates
- Configure field mappings
- Generate documents
- List and manage templates
"""

import json
from flask import Blueprint, request, jsonify, g, send_file
from werkzeug.exceptions import BadRequest

from app.extensions import db
from models import DocumentTemplate, DocumentGenerationLog, Document
from app.utils.template_service import TemplateService
from app.utils.field_resolver import FieldResolver


template_bp = Blueprint('template', __name__, url_prefix='/api')


# ============================================================================
# Template Management Endpoints
# ============================================================================

@template_bp.route('/document-templates', methods=['GET', 'OPTIONS'])
def list_templates():
    """
    List all document templates with optional filtering.
    
    Query Parameters:
        - category: Filter by category
        - is_active: Filter by active status (true/false)
        - search: Search in name/description
        - page: Page number (default 1)
        - per_page: Items per page (default 25)
    
    Returns:
        JSON with templates array and pagination info
    """
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        # Get filters
        category = request.args.get('category')
        is_active = request.args.get('is_active')
        search = request.args.get('search')
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 25, type=int)
        
        # Build query
        query = DocumentTemplate.query
        
        if category:
            query = query.filter_by(category=category)
        
        if is_active is not None:
            active_bool = is_active.lower() in ('true', '1', 'yes')
            query = query.filter_by(is_active=active_bool)
        
        if search:
            search_pattern = f"%{search}%"
            query = query.filter(
                db.or_(
                    DocumentTemplate.name.ilike(search_pattern),
                    DocumentTemplate.description.ilike(search_pattern)
                )
            )
        
        # Order by name
        query = query.order_by(DocumentTemplate.name)
        
        # Paginate
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        
        # Format results
        templates = []
        for template in pagination.items:
            # Count generations
            generation_count = DocumentGenerationLog.query.filter_by(
                template_id=template.id,
                success=True
            ).count()
            
            # Get last generation date
            last_generation = DocumentGenerationLog.query.filter_by(
                template_id=template.id,
                success=True
            ).order_by(DocumentGenerationLog.generated_at.desc()).first()
            
            # Parse field mappings to count fields
            try:
                mappings = json.loads(template.field_mappings)
                field_count = len(mappings.get('database_fields', []))
                extracted_vars = mappings.get('extracted_variables', [])
            except:
                field_count = 0
                extracted_vars = []
            
            templates.append({
                'id': template.id,
                'name': template.name,
                'description': template.description,
                'category': template.category,
                'template_filename': template.template_filename,
                'file_size': template.file_size,
                'uploaded_at': template.uploaded_at.isoformat() if template.uploaded_at else None,
                'uploaded_by': template.uploaded_by,
                'is_active': template.is_active,
                'requires_policy': template.requires_policy,
                'version': template.version,
                'field_count': field_count,
                'extracted_variables': extracted_vars,
                'generation_count': generation_count,
                'last_generated_at': last_generation.generated_at.isoformat() if last_generation else None,
                'created_at': template.created_at.isoformat() if template.created_at else None,
                'updated_at': template.updated_at.isoformat() if template.updated_at else None,
            })
        
        return jsonify({
            'templates': templates,
            'total': pagination.total,
            'page': pagination.page,
            'per_page': pagination.per_page,
            'pages': pagination.pages
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@template_bp.route('/document-templates/upload', methods=['POST', 'OPTIONS'])
def upload_template():
    """
    Upload a new document template.
    
    Form Data:
        - file: .docx template file (required)
        - name: Template name (required)
        - description: Template description (optional)
        - category: Category (optional)
        - requires_policy: Boolean (optional)
    
    Returns:
        JSON with template details including extracted variables
    """
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        # Get file
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        
        # Get metadata from form
        name = request.form.get('name')
        if not name:
            return jsonify({'error': 'Template name is required'}), 400
        
        metadata = {
            'name': name,
            'description': request.form.get('description'),
            'category': request.form.get('category', 'general'),
            'requires_policy': request.form.get('requires_policy', 'false').lower() == 'true',
            'uploaded_by': g.current_user.email if hasattr(g, 'current_user') else None
        }
        
        # Save template
        template = TemplateService.save_template(file, metadata)
        
        # Parse extracted variables
        try:
            mappings = json.loads(template.field_mappings)
            extracted_vars = mappings.get('extracted_variables', [])
        except:
            extracted_vars = []
        
        return jsonify({
            'message': 'Template uploaded successfully',
            'template': {
                'id': template.id,
                'name': template.name,
                'description': template.description,
                'category': template.category,
                'template_filename': template.template_filename,
                'file_size': template.file_size,
                'extracted_variables': extracted_vars,
                'is_active': template.is_active,
                'requires_policy': template.requires_policy,
                'version': template.version,
                'uploaded_at': template.uploaded_at.isoformat(),
                'uploaded_by': template.uploaded_by
            }
        }), 201
        
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        return jsonify({'error': f'Upload failed: {str(e)}'}), 500


@template_bp.route('/document-templates/<int:template_id>', methods=['GET', 'OPTIONS'])
def get_template(template_id):
    """Get template details including field mappings."""
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        template = DocumentTemplate.query.get(template_id)
        if not template:
            return jsonify({'error': 'Template not found'}), 404
        
        # Parse field mappings
        try:
            field_mappings = json.loads(template.field_mappings)
            custom_fields = json.loads(template.custom_fields) if template.custom_fields else {"fields": []}
        except:
            field_mappings = {"database_fields": [], "extracted_variables": []}
            custom_fields = {"fields": []}
        
        return jsonify({
            'id': template.id,
            'name': template.name,
            'description': template.description,
            'category': template.category,
            'template_filename': template.template_filename,
            'template_path': template.template_path,
            'file_size': template.file_size,
            'uploaded_at': template.uploaded_at.isoformat() if template.uploaded_at else None,
            'uploaded_by': template.uploaded_by,
            'field_mappings': field_mappings,
            'custom_fields': custom_fields,
            'is_active': template.is_active,
            'requires_policy': template.requires_policy,
            'default_filename_pattern': template.default_filename_pattern,
            'version': template.version,
            'created_at': template.created_at.isoformat() if template.created_at else None,
            'updated_at': template.updated_at.isoformat() if template.updated_at else None,
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@template_bp.route('/document-templates/<int:template_id>', methods=['PUT', 'OPTIONS'])
def update_template(template_id):
    """
    Update template metadata.
    
    JSON Body:
        - name: New name (optional)
        - description: New description (optional)
        - category: New category (optional)
        - is_active: Boolean (optional)
        - requires_policy: Boolean (optional)
        - default_filename_pattern: String (optional)
    """
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        template = DocumentTemplate.query.get(template_id)
        if not template:
            return jsonify({'error': 'Template not found'}), 404
        
        data = request.get_json()
        
        # Update fields
        if 'name' in data:
            # Check uniqueness
            existing = DocumentTemplate.query.filter(
                DocumentTemplate.name == data['name'],
                DocumentTemplate.id != template_id
            ).first()
            if existing:
                return jsonify({'error': f"Template with name '{data['name']}' already exists"}), 400
            template.name = data['name']
        
        if 'description' in data:
            template.description = data['description']
        
        if 'category' in data:
            template.category = data['category']
        
        if 'is_active' in data:
            template.is_active = data['is_active']
        
        if 'requires_policy' in data:
            template.requires_policy = data['requires_policy']
        
        if 'default_filename_pattern' in data:
            template.default_filename_pattern = data['default_filename_pattern']
        
        template.version += 1
        
        db.session.commit()
        
        return jsonify({
            'message': 'Template updated successfully',
            'template': {
                'id': template.id,
                'name': template.name,
                'description': template.description,
                'category': template.category,
                'is_active': template.is_active,
                'requires_policy': template.requires_policy,
                'version': template.version
            }
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@template_bp.route('/document-templates/<int:template_id>', methods=['DELETE', 'OPTIONS'])
def delete_template(template_id):
    """Soft delete template (set is_active=False)."""
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        template = DocumentTemplate.query.get(template_id)
        if not template:
            return jsonify({'error': 'Template not found'}), 404
        
        # Soft delete
        template.is_active = False
        db.session.commit()
        
        return jsonify({'message': 'Template deactivated successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


# ============================================================================
# Field Mapping Endpoints
# ============================================================================

@template_bp.route('/document-templates/<int:template_id>/field-mappings', methods=['POST', 'OPTIONS'])
def update_field_mappings(template_id):
    """
    Update field mappings for a template.
    
    JSON Body:
        - database_fields: Array of field mappings
          [{"variable_name": "client_name", "source_table": "client", "source_field": "name"}]
        - custom_fields: Array of custom field definitions
          [{"name": "certificate_holder", "type": "text", "label": "Holder", "required": true}]
    """
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        template = DocumentTemplate.query.get(template_id)
        if not template:
            return jsonify({'error': 'Template not found'}), 404
        
        data = request.get_json()
        
        # Validate field mappings
        if 'database_fields' in data:
            for mapping in data['database_fields']:
                table = mapping.get('source_table')
                field = mapping.get('source_field')
                if table and field:
                    is_valid, error = FieldResolver.validate_mapping(table, field)
                    if not is_valid:
                        return jsonify({'error': error}), 400
        
        # Get existing extracted variables
        try:
            existing_mappings = json.loads(template.field_mappings)
            extracted_vars = existing_mappings.get('extracted_variables', [])
        except:
            extracted_vars = []
        
        # Update field mappings
        new_mappings = {
            'database_fields': data.get('database_fields', []),
            'extracted_variables': extracted_vars
        }
        template.field_mappings = json.dumps(new_mappings)
        
        # Update custom fields
        if 'custom_fields' in data:
            template.custom_fields = json.dumps({'fields': data['custom_fields']})
        
        template.version += 1
        
        db.session.commit()
        
        return jsonify({
            'message': 'Field mappings updated successfully',
            'version': template.version
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@template_bp.route('/template-fields/available-tables', methods=['GET', 'OPTIONS'])
def get_available_tables():
    """Get list of available database tables for field mapping."""
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        tables = FieldResolver.get_available_tables()
        return jsonify({'tables': tables}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@template_bp.route('/template-fields/table/<string:table_name>/fields', methods=['GET', 'OPTIONS'])
def get_table_fields(table_name):
    """Get list of fields for a specific table."""
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        fields = FieldResolver.get_table_fields(table_name)
        return jsonify({'fields': fields}), 200
    except ValueError as e:
        return jsonify({'error': str(e)}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============================================================================
# Document Generation Endpoint
# ============================================================================

@template_bp.route('/document-templates/<int:template_id>/generate', methods=['POST', 'OPTIONS'])
def generate_document(template_id):
    """
    Generate a document from template.
    
    JSON Body:
        - client_code: Client customer code (optional)
        - policy_id: Policy ID (optional)
        - custom_values: Dictionary of custom field values (optional)
    
    Returns:
        JSON with generated document details and download link
    """
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        data = request.get_json() or {}
        
        client_code = data.get('client_code')
        policy_id = data.get('policy_id')
        custom_values = data.get('custom_values', {})
        
        generated_by = g.current_user.email if hasattr(g, 'current_user') else None
        
        # Generate document
        document = TemplateService.generate_document(
            template_id=template_id,
            client_code=client_code,
            policy_id=policy_id,
            custom_values=custom_values,
            generated_by=generated_by
        )
        
        return jsonify({
            'message': 'Document generated successfully',
            'document': {
                'id': document.id,
                'filename': document.filename,
                'file_path': document.file_path,
                'file_size': document.file_size,
                'download_url': f'/api/documents/{document.id}/download',
                'client_customer_code': document.client_customer_code,
                'policy_id': document.policy_id,
                'uploaded_at': document.uploaded_at.isoformat() if document.uploaded_at else None
            }
        }), 201
        
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        return jsonify({'error': f'Generation failed: {str(e)}'}), 500


# ============================================================================
# Generation History
# ============================================================================

@template_bp.route('/document-templates/<int:template_id>/generations', methods=['GET', 'OPTIONS'])
def get_generation_history(template_id):
    """Get generation history for a template."""
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 25, type=int)
        
        query = DocumentGenerationLog.query.filter_by(template_id=template_id).order_by(
            DocumentGenerationLog.generated_at.desc()
        )
        
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        
        logs = []
        for log in pagination.items:
            logs.append({
                'id': log.id,
                'generated_at': log.generated_at.isoformat(),
                'generated_by': log.generated_by,
                'success': log.success,
                'error_message': log.error_message,
                'client_customer_code': log.client_customer_code,
                'policy_id': log.policy_id,
                'document_id': log.document_id
            })
        
        return jsonify({
            'logs': logs,
            'total': pagination.total,
            'page': pagination.page,
            'per_page': pagination.per_page,
            'pages': pagination.pages
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
