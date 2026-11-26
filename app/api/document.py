"""DEPRECATED(modernization): Unregistered from ``app/api/__init__.py`` and replaced
by ``app/routers/documents.py`` + ``app/schemas/documents.py`` (Track C, Slice C3).
Retained temporarily for historical reference until final Flask removal.

Document management API endpoints.
"""
from flask import jsonify, request, send_file, g
from werkzeug.exceptions import BadRequest
from werkzeug.utils import secure_filename
from datetime import date
from marshmallow import ValidationError
import os
import logging
from app.extensions import db, limiter
from app.utils.document_service import DocumentService
from app.utils.audit import create_audit_log
from . import api_bp
from .schemas import (
    DocumentCategoryInputSchema, DocumentCategoryUpdateSchema,
    ReorderCategoriesSchema, MergeDocumentsSchema,
    DocumentUpdateSchema, DocumentReassignSchema, DocumentImportSchema,
    ClientDocumentUploadSchema,
)
from models import Document, DocumentCategory, Client, PolicyTerm, PolicyRewriteQuote

logger = logging.getLogger(__name__)

_doc_cat_create_schema  = DocumentCategoryInputSchema()
_doc_cat_update_schema  = DocumentCategoryUpdateSchema()
_reorder_schema         = ReorderCategoriesSchema()
_merge_schema           = MergeDocumentsSchema()
_doc_update_schema      = DocumentUpdateSchema()
_doc_reassign_schema    = DocumentReassignSchema()
_doc_import_schema      = DocumentImportSchema()
_doc_upload_schema      = ClientDocumentUploadSchema()


def _rewrite_document_in_scope(document):
    rewrite_links = (
        document.policy_rewrite_quote_id,
        document.policy_rewrite_revision_id,
        document.policy_rewrite_cancellation_id,
        document.policy_rewrite_document_template_id,
    )
    if not any(rewrite_links):
        return True
    if not document.policy_rewrite_quote_id:
        return False

    from app.auth import get_current_user
    from .utils import account_in_scope

    quote = PolicyRewriteQuote.query.filter_by(
        id=document.policy_rewrite_quote_id,
        client_customer_code=document.client_customer_code,
    ).one_or_none()
    account = Client.query.filter_by(customer_code=document.client_customer_code).one_or_none()
    return quote is not None and account_in_scope(get_current_user(), account)


def _document_not_found():
    return jsonify({'error': 'Document not found'}), 404


# Allowed upload extensions — only known safe document/image formats.
_ALLOWED_EXTENSIONS = {
    '.pdf', '.docx', '.doc', '.xlsx', '.xls',
    '.jpg', '.jpeg', '.png', '.gif', '.tiff', '.tif',
    '.txt', '.csv',
}

def _validate_upload(file) -> tuple[str, str]:
    """
    Validate an uploaded file and return (safe_filename, extension).
    Raises ValueError with a user-safe message on invalid input.
    """
    if not file or not file.filename:
        raise ValueError('No file selected')
    safe_name = secure_filename(file.filename)
    if not safe_name:
        raise ValueError('Invalid filename')
    _root, ext = os.path.splitext(safe_name)
    if ext.lower() not in _ALLOWED_EXTENSIONS:
        raise ValueError(
            f'File type "{ext}" is not allowed. '
            f'Allowed types: {", ".join(sorted(_ALLOWED_EXTENSIONS))}'
        )
    return safe_name, ext.lower()


# =============================================================================
# DOCUMENTS LIST
# =============================================================================

@api_bp.route('/documents', methods=['GET'])
@limiter.limit('300 per hour')
def list_all_documents():
    """
    Get all documents across all clients (for dashboard recent documents).
    
    Query Parameters:
    - page: Page number (default: 1)
    - per_page: Items per page (default: 10)
    - sort: Sort field (default: upload_date)
    - order: Sort order (asc/desc, default: desc)
    
    Returns:
        Paginated list of documents
    """
    try:
        page = int(request.args.get('page', 1))
        per_page = min(int(request.args.get('per_page', 10)), 500)
        sort_field = request.args.get('sort', 'upload_date')
        sort_order = request.args.get('order', 'desc')
        
        # Build query
        query = Document.query.filter(Document.policy_rewrite_quote_id.is_(None))
        
        # Apply sorting
        if sort_field == 'upload_date':
            order_by = Document.uploaded_at.desc() if sort_order == 'desc' else Document.uploaded_at.asc()
        elif sort_field == 'filename':
            order_by = Document.filename.desc() if sort_order == 'desc' else Document.filename.asc()
        else:
            order_by = Document.id.desc()
        
        query = query.order_by(order_by)
        
        # Paginate
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        
        documents = []
        for doc in pagination.items:
            doc_dict = {
                'id': doc.id,
                'filename': doc.filename,
                'file_type': doc.mime_type,
                'upload_date': doc.uploaded_at.isoformat() if doc.uploaded_at else None,
                'client_customer_code': doc.client_customer_code,
                'category_id': doc.document_category_id
            }
            documents.append(doc_dict)
        
        return jsonify({
            'data': documents,
            'total': pagination.total,
            'page': page,
            'per_page': per_page,
            'pages': pagination.pages
        }), 200
    
    except Exception as e:
        logger.exception('Failed to get documents')
        return jsonify({'error': 'An unexpected error occurred'}), 500


# =============================================================================
# DOCUMENT CATEGORIES
# =============================================================================

@api_bp.route('/document-categories', methods=['GET'])
def get_document_categories():
    """
    Get all document categories.
    
    Query Parameters:
    - active_only: true/false (default: true)
    - category_type: Filter by type (client_document, tax_document, general)
    
    Returns:
        List of document categories with id, name, description, sort_order
    """
    try:
        active_only = request.args.get('active_only', 'true').lower() == 'true'
        category_type = request.args.get('category_type')
        
        categories = DocumentService.get_all_categories(
            active_only=active_only,
            category_type=category_type
        )
        
        return jsonify({
            'data': [cat.to_dict() for cat in categories],
            'total': len(categories)
        }), 200
    
    except Exception as e:
        logger.exception('Failed to get document categories')
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/document-categories', methods=['POST'])
def create_document_category():
    """
    Create a new document category.
    
    JSON Body:
    - name: Category name (required, unique)
    - description: Category description (optional)
    - category_type: Type of category (client_document, tax_document, general) (default: client_document)
    - requires_policy: Whether policy_id is required when using this category (default: false)
    - sort_order: Display order (optional, auto-assigned if not provided)
    - is_active: Active status (default: true)
    
    Returns:
        Created category
    """
    user = getattr(g, 'current_user', None)
    if not user or not (user.is_admin or any(r.name.lower() == 'admin' for r in user.roles)):
        return jsonify({'error': 'Admin access required'}), 403

    try:
        data = _doc_cat_create_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    try:
        if DocumentCategory.query.filter_by(name=data['name']).first():
            return jsonify({'error': f'Category "{data["name"]}" already exists'}), 409

        if data['sort_order'] is None:
            max_order = db.session.query(db.func.max(DocumentCategory.sort_order)).scalar() or 0
            data['sort_order'] = max_order + 1

        category = DocumentCategory(
            name=data['name'],
            description=data['description'],
            category_type=data['category_type'],
            requires_policy=data['requires_policy'],
            sort_order=data['sort_order'],
            is_active=data['is_active'],
        )
        db.session.add(category)
        db.session.commit()
        return jsonify({'message': 'Category created successfully', 'category': category.to_dict()}), 201

    except Exception:
        logger.exception('Error creating document category')
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/document-categories/<int:category_id>', methods=['PUT'])
def update_document_category(category_id):
    """
    Update a document category.
    
    JSON Body:
    - name: New category name (optional)
    - description: New description (optional)
    - sort_order: New sort order (optional)
    - is_active: New active status (optional)
    
    Returns:
        Updated category
    """
    try:
        category = DocumentCategory.query.get(category_id)
        if not category:
            return jsonify({'error': 'Category not found'}), 404

        try:
            data = _doc_cat_update_schema.load(request.get_json() or {})
        except ValidationError as err:
            return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

        if 'name' in data and data['name'] != category.name:
            if DocumentCategory.query.filter_by(name=data['name']).first():
                return jsonify({'error': f'Category "{data["name"]}" already exists'}), 409

        for field, value in data.items():
            setattr(category, field, value)

        db.session.commit()
        return jsonify({'message': 'Category updated successfully', 'category': category.to_dict()}), 200

    except Exception:
        logger.exception('Error updating document category %s', category_id)
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/document-categories/<int:category_id>', methods=['DELETE'])
def delete_document_category(category_id):
    """
    Delete a document category (soft delete - sets is_active to false).
    Cannot delete if documents are using this category.
    
    Returns:
        Success message
    """
    try:
        category = DocumentCategory.query.get(category_id)
        if not category:
            return jsonify({'error': 'Category not found'}), 404
        
        # Check if any documents are using this category
        document_count = Document.query.filter_by(document_category_id=category_id).count()
        if document_count > 0:
            return jsonify({
                'error': f'Cannot delete category "{category.name}" - {document_count} document(s) are using it. Deactivate instead.',
                'document_count': document_count
            }), 409
        
        # Hard delete if no documents using it
        db.session.delete(category)
        db.session.commit()
        
        return jsonify({
            'message': f'Category "{category.name}" deleted successfully'
        }), 200
    
    except Exception as e:
        logger.exception('Error deleting document category %s', category_id)
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/document-categories/reorder', methods=['POST', 'OPTIONS'])
def reorder_categories():
    """
    Batch update sort order for categories.
    
    JSON Body:
    {
        "categories": [
            {"id": 1, "sort_order": 1},
            {"id": 2, "sort_order": 2},
            ...
        ]
    }
    
    Returns:
        Success message
    """
    # Handle preflight OPTIONS request
    if request.method == 'OPTIONS':
        return '', 204

    try:
        data = _reorder_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    try:
        for item in data['categories']:
            cat = DocumentCategory.query.get(item['id'])
            if cat:
                cat.sort_order = item['sort_order']
        db.session.commit()
        return jsonify({
            'message': f"Updated sort order for {len(data['categories'])} categories",
            'updated_count': len(data['categories']),
        }), 200

    except Exception:
        logger.exception('Failed to reorder document categories')
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/document-categories/<int:category_id>/toggle-active', methods=['POST'])
def toggle_category_active(category_id):
    """
    Toggle a category's active status (deactivate/reactivate).
    
    Returns:
        Updated category
    """
    try:
        category = DocumentCategory.query.get(category_id)
        if not category:
            return jsonify({'error': 'Category not found'}), 404
        
        # Toggle active status
        category.is_active = not category.is_active
        db.session.commit()
        
        status = 'activated' if category.is_active else 'deactivated'
        
        return jsonify({
            'message': f'Category "{category.name}" {status} successfully',
            'category': category.to_dict()
        }), 200
    
    except Exception as e:
        logger.exception('Failed to toggle category active status')
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500


# =============================================================================
# CLIENT DOCUMENTS
# =============================================================================

@api_bp.route('/accounts/<customer_code>/documents', methods=['GET'])
def get_client_documents(customer_code):
    """
    Get all documents for a client.
    
    Query Parameters:
    - category_id: Filter by category
    - policy_id: Filter by policy
    
    Returns:
        List of documents with metadata
    """
    try:
        # Verify client exists
        client = Client.query.filter_by(customer_code=customer_code).first()
        if not client:
            return jsonify({'error': f'Client {customer_code} not found'}), 404
        
        # Get query parameters
        category_id = request.args.get('category_id', type=int)
        policy_id = request.args.get('policy_id', type=int)
        
        # Get documents
        documents = DocumentService.get_client_documents(
            client_customer_code=customer_code,
            category_id=category_id,
            policy_id=policy_id
        )
        documents = [doc for doc in documents if not doc.policy_rewrite_quote_id]
        
        return jsonify({
            'data': [doc.to_dict() for doc in documents],
            'total': len(documents),
            'client_customer_code': customer_code
        }), 200
    
    except Exception as e:
        logger.exception('Failed to get client documents')
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/accounts/<customer_code>/documents', methods=['POST'])
@limiter.limit('60 per hour')
def upload_client_document(customer_code):
    """
    Upload a document for a client.
    
    Form Data:
    - file: File to upload (required)
    - document_category_id: Category ID (required)
    - policy_id: Policy ID (optional)
    - notes: Notes about the document (optional)
    
    Returns:
        Created document metadata with download URL
    """
    try:
        # Verify client exists
        client = Client.query.filter_by(customer_code=customer_code).first()
        if not client:
            return jsonify({'error': f'Client {customer_code} not found'}), 404
        
        # Get file from request
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        try:
            _validate_upload(file)
        except ValueError as ve:
            return jsonify({'error': str(ve)}), 400

        # Get form data
        try:
            form_data = _doc_upload_schema.load(request.form.to_dict())
        except ValidationError as err:
            return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
        document_category_id = form_data['document_category_id']

        # Verify category exists
        category = DocumentCategory.query.get(document_category_id)
        if not category:
            return jsonify({'error': f'Category {document_category_id} not found'}), 404
        
        policy_id = form_data['policy_id']
        notes = form_data['notes']
        
        # Get uploaded_by from auth (for now, use 'admin')
        uploaded_by = 'admin'  # TODO: Get from current_user when auth is implemented
        
        # Save document
        document = DocumentService.save_client_document(
            file=file,
            client_customer_code=customer_code,
            document_category_id=document_category_id,
            policy_id=policy_id,
            notes=notes,
            uploaded_by=uploaded_by
        )
        
        # Create audit log
        create_audit_log(
            db=db,
            operation='upload',
            entity_type='document',
            entity_id=document.id,
            changes={
                'filename': document.filename,
                'category': category.name,
                'policy_id': policy_id,
                'client': customer_code
            },
            note=f'Document uploaded: {document.filename}'
        )
        
        # Create activity for document upload
        from models import ClientActivity
        from app.auth import get_current_user
        
        current_user = None
        try:
            current_user = get_current_user()
        except:
            pass
        
        # Get activity params
        activity_status = request.form.get('activity_status', 'closed')
        activity_priority = request.form.get('activity_priority', 'low')
        activity_description = request.form.get('activity_description', '')
        activity_follow_up_date = request.form.get('activity_follow_up_date')
        
        # Construct description - use provided description or default
        description = activity_description if activity_description else 'Document Uploaded'

        # Parse follow_up_date if present
        from datetime import datetime
        follow_up_date = None
        if activity_follow_up_date:
            try:
                # Handle YYYY-MM-DD format
                follow_up_date = datetime.strptime(activity_follow_up_date, '%Y-%m-%d').date()
            except ValueError:
                pass

        activity = ClientActivity(
            activity_type='document_uploaded',
            source='system',
            title=f'Document Uploaded: {document.filename}',
            description=description,
            status=activity_status,
            priority=activity_priority,
            follow_up_date=follow_up_date,
            client_customer_code=customer_code,
            related_policy_id=policy_id,
            related_document_id=document.id,
            created_by_user_id=current_user.id if current_user else None
        )
        db.session.add(activity)
        db.session.commit()
        
        return jsonify({
            'message': 'Document uploaded successfully',
            'document': document.to_dict(),
            'download_url': f'/api/documents/{document.id}/download'
        }), 201
    
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    
    except Exception as e:
        logger.exception('Failed to upload client document')
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500


# =============================================================================
# DOCUMENT OPERATIONS
# =============================================================================

@api_bp.route('/documents/<int:document_id>', methods=['GET'])
def get_document(document_id):
    """
    Get document metadata by ID.
    
    Returns:
        Document metadata
    """
    try:
        document = DocumentService.get_document(document_id)
        if not _rewrite_document_in_scope(document):
            return _document_not_found()
        return jsonify(document.to_dict()), 200
    
    except ValueError as e:
        return jsonify({'error': str(e)}), 404
    
    except Exception as e:
        logger.exception('Failed to get document metadata')
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/documents/<int:document_id>/view', methods=['GET'])
def view_document(document_id):
    """
    View document inline (for browser display).
    For DOCX files, automatically converts to PDF for viewing.
    
    Returns:
        File stream with inline content-disposition
    """
    try:
        document = DocumentService.get_document(document_id)
        if not _rewrite_document_in_scope(document):
            return _document_not_found()
        
        # Resolve file path relative to project root
        from pathlib import Path
        project_root = Path(__file__).parent.parent.parent
        safe_base = (project_root / 'docs').resolve()
        if document.policy_rewrite_quote_id:
            safe_base = DocumentService._get_upload_dir().resolve()

        # Check if we have a pre-generated PDF version
        if document.pdf_version_path:
            pdf_path = (project_root / document.pdf_version_path).resolve()
            try:
                pdf_path.relative_to(safe_base)
            except ValueError:
                return jsonify({'error': 'Access denied'}), 403
            if pdf_path.exists():
                return send_file(
                    str(pdf_path),
                    as_attachment=False,
                    download_name=document.pdf_version_filename,
                    mimetype='application/pdf'
                )
        
        # Use original file
        file_path = (project_root / document.file_path).resolve()
        try:
            file_path.relative_to(safe_base)
        except ValueError:
            return jsonify({'error': 'Access denied'}), 403
        
        if not file_path.exists():
            return jsonify({'error': 'File not found'}), 404
        
        # Check if it's a DOCX file - convert to PDF for viewing
        mime_type = document.mime_type or ''
        filename = document.filename.lower()
        
        if 'wordprocessingml' in mime_type.lower() or filename.endswith(('.docx', '.doc')):
            # Convert DOCX to PDF for viewing
            import tempfile
            from app.utils.template_service import TemplateService
            
            # Create temporary PDF file
            temp_pdf = tempfile.NamedTemporaryFile(mode='wb', suffix='.pdf', delete=False)
            temp_pdf.close()
            
            # Convert using platform-appropriate method
            success = TemplateService.convert_docx_to_pdf(str(file_path), temp_pdf.name)
            
            if success:
                # Send converted PDF
                import os
                try:
                    response = send_file(
                        temp_pdf.name,
                        as_attachment=False,
                        download_name=document.filename.rsplit('.', 1)[0] + '.pdf',
                        mimetype='application/pdf'
                    )
                    # Clean up temp file after sending
                    @response.call_on_close
                    def cleanup():
                        try:
                            os.remove(temp_pdf.name)
                        except Exception as e:
                            logger.warning("Failed to cleanup temp file: %s", e)
                    return response
                except Exception as e:
                    os.remove(temp_pdf.name)
                    raise e
            else:
                os.remove(temp_pdf.name)
                return jsonify({
                    'error': 'Unable to convert Word document to PDF. '
                             'Please download the file to view it.'
                }), 500
        
        # For other file types, send directly
        return send_file(
            str(file_path),
            as_attachment=False,  # Display inline
            download_name=document.filename,
            mimetype=document.mime_type
        )
    
    except ValueError as e:
        return jsonify({'error': str(e)}), 404
    
    except Exception as e:
        logger.exception('Failed to view document')
        return jsonify({'error': 'An unexpected error occurred'}), 500


def _path_is_under(child: 'Path', parent: 'Path') -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


@api_bp.route('/documents/<int:document_id>/download', methods=['GET'])
def download_document(document_id):
    """
    Download document file.
    
    Returns:
        File stream with appropriate headers
    """
    try:
        document = DocumentService.get_document(document_id)
        if not _rewrite_document_in_scope(document):
            return _document_not_found()
        
        # Resolve file path relative to project root
        from pathlib import Path
        project_root = Path(__file__).parent.parent.parent
        # Allow files under docs/ (client uploads) and instance/ (generated documents)
        allowed_bases = [
            (project_root / 'docs').resolve(),
            (project_root / 'instance').resolve(),
        ]
        if document.policy_rewrite_quote_id:
            allowed_bases = [DocumentService._get_upload_dir().resolve()]
        file_path = (project_root / document.file_path).resolve()

        if not any(_path_is_under(file_path, base) for base in allowed_bases):
            return jsonify({'error': 'Access denied'}), 403
        
        if not file_path.exists():
            return jsonify({'error': 'File not found'}), 404
        
        # Send file
        return send_file(
            str(file_path),
            as_attachment=True,
            download_name=document.filename,
            mimetype=document.mime_type
        )
    
    except ValueError as e:
        return jsonify({'error': str(e)}), 404
    
    except Exception as e:
        logger.exception('Failed to download document')
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/documents/<int:document_id>', methods=['PUT'])
def update_document(document_id):
    """
    Update document metadata (not the file itself).
    
    JSON Body:
    - document_category_id: New category ID (optional)
    - notes: New notes (optional)
    - policy_id: New policy ID for reassignment (optional)
    
    Returns:
        Updated document metadata
    """
    try:
        from marshmallow import ValidationError
        document = Document.query.get(document_id)
        if document is None or not _rewrite_document_in_scope(document):
            return _document_not_found()
        try:
            data = _doc_update_schema.load(request.get_json() or {})
        except ValidationError as err:
            return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

        if document.policy_rewrite_quote_id and data.get('policy_id') is not None:
            return jsonify({'error': 'Generated rewrite documents retain their policy revision link'}), 409

        document = DocumentService.update_document_metadata(
            document_id=document_id,
            document_category_id=data.get('document_category_id'),
            notes=data.get('notes'),
            policy_id=data.get('policy_id')
        )
        
        # Create audit log
        create_audit_log(
            db=db,
            operation='update',
            entity_type='document',
            entity_id=document.id,
            changes={
                'category_id': data.get('document_category_id'),
                'policy_id': data.get('policy_id'),
                'notes': data.get('notes')
            },
            note=f'Document updated: {document.filename}'
        )
        
        return jsonify({
            'message': 'Document updated successfully',
            'document': document.to_dict()
        }), 200
    
    except ValueError as e:
        return jsonify({'error': str(e)}), 404
    
    except Exception as e:
        logger.exception('Failed to update document metadata')
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/documents/<int:document_id>', methods=['DELETE'])
def delete_document(document_id):
    """
    Delete document from database and filesystem.
    
    Returns:
        Success message
    """
    try:
        # Get document info before deletion
        document = Document.query.get(document_id)
        if document is None or not _rewrite_document_in_scope(document):
            return _document_not_found()
        
        filename = document.filename
        client_code = document.client_customer_code
        
        # Delete document
        DocumentService.delete_document(document_id)
        
        # Create audit log
        create_audit_log(
            db=db,
            operation='delete',
            entity_type='document',
            entity_id=document_id,
            changes={'filename': filename},
            note=f'Document deleted: {filename} (Client: {client_code})'
        )
        
        return jsonify({
            'message': 'Document deleted successfully'
        }), 200
    
    except ValueError as e:
        return jsonify({'error': str(e)}), 404
    
    except Exception as e:
        logger.exception('Failed to delete document')
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500


# =============================================================================
# DOCUMENT REASSIGNMENT (Policy-specific endpoint)
# =============================================================================

@api_bp.route('/documents/<int:document_id>/reassign', methods=['POST'])
def reassign_document_to_policy(document_id):
    """
    Reassign a document from general folder to a specific policy (or vice versa).
    
    JSON Body:
    - policy_id: Policy ID to assign to (null/0 for general folder)
    
    Returns:
        Updated document with new file path
    """
    try:
        from marshmallow import ValidationError
        document = Document.query.get(document_id)
        if document is None or not _rewrite_document_in_scope(document):
            return _document_not_found()
        try:
            data = _doc_reassign_schema.load(request.get_json() or {})
        except ValidationError as err:
            return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

        if document.policy_rewrite_quote_id:
            return jsonify({'error': 'Generated rewrite documents retain their policy revision link'}), 409

        policy_id = data.get('policy_id')
        # Convert 0 to None for general folder
        if policy_id == 0:
            policy_id = None
        
        document = DocumentService.update_document_metadata(
            document_id=document_id,
            policy_id=policy_id
        )
        
        return jsonify({
            'message': 'Document reassigned successfully',
            'document': document.to_dict(),
            'new_path': document.file_path
        }), 200
    
    except ValueError as e:
        return jsonify({'error': str(e)}), 404
    
    except Exception as e:
        logger.exception('Failed to reassign document')
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500


# =============================================================================
# BUSINESS/TAX DOCUMENTS
# =============================================================================

@api_bp.route('/business/documents', methods=['GET', 'POST', 'OPTIONS'])
def business_documents():
    """
    Handle business/tax documents - GET to list, POST to upload.
    """
    # Handle OPTIONS preflight
    if request.method == 'OPTIONS':
        response = jsonify({'status': 'ok'})
        response.headers.add('Access-Control-Allow-Origin', request.headers.get('Origin', '*'))
        response.headers.add('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        response.headers.add('Access-Control-Allow-Headers', 'Content-Type, Authorization, X-Operator')
        return response, 200
    
    if request.method == 'POST':
        # Upload a business/tax receipt
        try:
            from flask import g
            user_id = getattr(g, 'current_user_id', None)
            if not user_id:
                return jsonify({'error': 'Authentication required'}), 401
            
            # Get file
            if 'file' not in request.files:
                return jsonify({'error': 'No file provided'}), 400
            
            file = request.files['file']
            if not file or file.filename == '':
                return jsonify({'error': 'No file selected'}), 400

            try:
                _validate_upload(file)
            except ValueError as ve:
                return jsonify({'error': str(ve)}), 400
            
            # Get form data
            document_category_id = request.form.get('document_category_id')
            tax_category_id = request.form.get('tax_category_id')
            expense_date = request.form.get('expense_date')
            expense_amount = request.form.get('expense_amount')
            notes = request.form.get('notes', '')
            uploaded_by = request.form.get('uploaded_by', 'System')
            
            # Validation
            if not all([document_category_id, tax_category_id, expense_date, expense_amount]):
                return jsonify({'error': 'Missing required fields'}), 400
            
            # Save business document
            document = DocumentService.save_business_receipt(
                file=file,
                user_id=user_id,
                document_category_id=int(document_category_id),
                tax_category_id=int(tax_category_id),
                expense_date=expense_date,
                expense_amount=float(expense_amount),
                notes=notes,
                uploaded_by=uploaded_by
            )
            
            # Audit log
            create_audit_log(
                db=db,
                operation='upload_business_document',
                entity_type='Document',
                entity_id=document.id,
                changes={'filename': document.filename, 'expense_amount': expense_amount},
                note=f'Uploaded business receipt: {document.filename}'
            )
            
            return jsonify({
                'message': 'Business document uploaded successfully',
                'document': document.to_dict()
            }), 201
        
        except ValueError as e:
            return jsonify({'error': str(e)}), 400
        
        except Exception as e:
            logger.exception('Failed to upload business document')
            db.session.rollback()
            return jsonify({'error': 'An unexpected error occurred'}), 500
    
    else:  # GET request
        # Get business/tax documents for current user
        try:
            from flask import g
            user_id = getattr(g, 'current_user_id', None)
            if not user_id:
                return jsonify({'error': 'Authentication required'}), 401
            
            # Get query parameters
            tax_year = request.args.get('tax_year', type=int)
            tax_category_id = request.args.get('tax_category_id', type=int)
            page = request.args.get('page', 1, type=int)
            per_page = min(request.args.get('per_page', 50, type=int), 500)
            
            # Query documents
            query = Document.query.filter_by(
                user_id=user_id,
                document_type='business'
            )
            
            # Apply filters
            if tax_year:
                from sqlalchemy import extract
                query = query.filter(extract('year', Document.expense_date) == tax_year)
            
            if tax_category_id:
                query = query.filter_by(tax_category_id=tax_category_id)
            
            # Order by expense date descending
            query = query.order_by(Document.expense_date.desc())
            
            # Paginate
            pagination = query.paginate(page=page, per_page=per_page, error_out=False)
            
            return jsonify({
                'data': [doc.to_dict() for doc in pagination.items],
                'total': pagination.total,
                'page': page,
                'per_page': per_page,
                'total_pages': pagination.pages
            }), 200
        
        except Exception as e:
            logger.exception('Failed to get business documents')
            return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/business/tax-summary', methods=['GET', 'OPTIONS'])
def get_tax_summary():
    """
    Get tax summary grouped by category for a specific year.
    
    Query Parameters:
    - tax_year: Year to summarize (required)
    
    Returns:
        Tax summary with totals per category
    """
    # Handle OPTIONS preflight
    if request.method == 'OPTIONS':
        response = jsonify({'status': 'ok'})
        response.headers.add('Access-Control-Allow-Origin', request.headers.get('Origin', '*'))
        response.headers.add('Access-Control-Allow-Methods', 'GET, OPTIONS')
        response.headers.add('Access-Control-Allow-Headers', 'Content-Type, Authorization, X-Operator')
        return response, 200
    
    try:
        from flask import g
        from sqlalchemy import extract, func
        
        user_id = getattr(g, 'current_user_id', None)
        if not user_id:
            return jsonify({'error': 'Authentication required'}), 401
        
        tax_year = request.args.get('tax_year', type=int)
        if not tax_year:
            return jsonify({'error': 'tax_year parameter required'}), 400
        
        # Query documents grouped by tax category
        from models import TaxCategory
        
        summary_query = db.session.query(
            TaxCategory.id.label('tax_category_id'),
            TaxCategory.label.label('tax_category_name'),
            TaxCategory.value.label('category_value'),
            TaxCategory.category_group.label('category_group'),
            func.count(Document.id).label('receipt_count'),
            func.sum(Document.expense_amount).label('total_amount')
        ).join(
            Document, Document.tax_category_id == TaxCategory.id
        ).filter(
            Document.user_id == user_id,
            Document.document_type == 'business',
            extract('year', Document.expense_date) == tax_year
        ).group_by(
            TaxCategory.id,
            TaxCategory.label,
            TaxCategory.value,
            TaxCategory.category_group
        ).all()
        
        # Build response
        categories = []
        grand_total = 0.0
        total_receipts = 0
        
        for row in summary_query:
            amount = float(row.total_amount) if row.total_amount else 0.0
            grand_total += amount
            total_receipts += row.receipt_count
            
            categories.append({
                'tax_category': {
                    'id': row.tax_category_id,
                    'label': row.tax_category_name,
                    'value': row.category_value,
                    'category_group': row.category_group
                },
                'receipt_count': row.receipt_count,
                'total_amount': amount
            })
        
        return jsonify({
            'tax_year': tax_year,
            'categories': categories,
            'grand_total': grand_total,
            'total_receipts': total_receipts
        }), 200
    
    except Exception as e:
        logger.exception('Failed to get tax summary')
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/business/tax-export-data', methods=['GET', 'OPTIONS'])
def get_tax_export_data():
    """
    Get combined data for tax export: budget items + documents.
    
    Query Parameters:
    - tax_year: Year to export (required)
    
    Returns:
        Combined list of budget items and documents for CSV export
    """
    # Handle OPTIONS preflight
    if request.method == 'OPTIONS':
        response = jsonify({'status': 'ok'})
        response.headers.add('Access-Control-Allow-Origin', request.headers.get('Origin', '*'))
        response.headers.add('Access-Control-Allow-Methods', 'GET, OPTIONS')
        response.headers.add('Access-Control-Allow-Headers', 'Content-Type, Authorization, X-Operator')
        return response, 200
    
    try:
        from flask import g
        from models import TaxCategory, Budget, BudgetMonth
        
        user_id = getattr(g, 'current_user_id', None)
        if not user_id:
            return jsonify({'error': 'Authentication required'}), 401
        
        tax_year = request.args.get('tax_year', type=int)
        if not tax_year:
            return jsonify({'error': 'tax_year parameter required'}), 400
        
        # Get all tax deductible budget items for the year
        budgets = Budget.query.filter_by(
            user_id=user_id,
            year=tax_year,
            is_deductible=True
        ).all()
        
        # Aggregate budget items by category (not by month)
        budget_aggregates = {}
        for budget in budgets:
            # Calculate total for this budget across all months
            total_amount = sum(float(m.amount) for m in budget.monthly_amounts if m.amount > 0)
            
            if total_amount > 0:
                key = f"{budget.category}_{budget.tax_category_id}"
                
                if key not in budget_aggregates:
                    budget_aggregates[key] = {
                        'type': 'budget',
                        'tax_category_id': budget.tax_category_id,
                        'tax_category_label': budget.tax_category.label if budget.tax_category else 'Uncategorized',
                        'tax_category_value': budget.tax_category.value if budget.tax_category else '',
                        'category_group': budget.tax_category.category_group if budget.tax_category else '',
                        'date': f'{tax_year}-12-31',  # Use end of year for sorting
                        'description': f'{budget.category} - {budget.description or "Annual Budget"}',
                        'amount': 0.0,
                        'notes': 'Aggregated annual budget',
                        'source': 'Budget Entry (Annual Total)'
                    }
                
                budget_aggregates[key]['amount'] += total_amount
        
        budget_items = list(budget_aggregates.values())
        
        # Get all business documents for the year
        from sqlalchemy import extract
        documents = Document.query.filter(
            Document.user_id == user_id,
            Document.document_type == 'business',
            extract('year', Document.expense_date) == tax_year
        ).all()
        
        document_items = []
        for doc in documents:
            tax_cat = TaxCategory.query.get(doc.tax_category_id) if doc.tax_category_id else None
            document_items.append({
                'type': 'document',
                'tax_category_id': doc.tax_category_id,
                'tax_category_label': tax_cat.label if tax_cat else 'Uncategorized',
                'tax_category_value': tax_cat.value if tax_cat else '',
                'category_group': tax_cat.category_group if tax_cat else '',
                'date': doc.expense_date.isoformat() if doc.expense_date else '',
                'description': doc.filename,
                'amount': float(doc.expense_amount) if doc.expense_amount else 0,
                'notes': doc.notes or '',
                'source': 'Receipt/Document'
            })
        
        # Combine and sort by date
        all_items = budget_items + document_items
        all_items.sort(key=lambda x: x['date'])
        
        # Calculate totals by category
        category_totals = {}
        grand_total = 0.0
        
        for item in all_items:
            cat_label = item['tax_category_label']
            if cat_label not in category_totals:
                category_totals[cat_label] = {
                    'label': cat_label,
                    'value': item['tax_category_value'],
                    'category_group': item['category_group'],
                    'budget_count': 0,
                    'document_count': 0,
                    'total_amount': 0.0
                }
            
            category_totals[cat_label]['total_amount'] += item['amount']
            grand_total += item['amount']
            
            if item['type'] == 'budget':
                category_totals[cat_label]['budget_count'] += 1
            else:
                category_totals[cat_label]['document_count'] += 1
        
        return jsonify({
            'tax_year': tax_year,
            'items': all_items,
            'category_totals': list(category_totals.values()),
            'grand_total': grand_total,
            'total_items': len(all_items)
        }), 200
    
    except Exception as e:
        logger.exception('Failed to get tax export data')
        return jsonify({'error': 'An unexpected error occurred'}), 500


# =============================================================================
# DOCUMENT IMPORT (Scan for untracked files)
# =============================================================================

@api_bp.route('/accounts/<customer_code>/documents/scan', methods=['GET'])
def scan_client_documents(customer_code):
    """
    Scan client's document directory for files not in database.
    
    Returns:
        List of untracked files that can be imported
    """
    try:
        from pathlib import Path
        import os
        
        # Verify client exists
        client = Client.query.filter_by(customer_code=customer_code).first()
        if not client:
            return jsonify({'error': 'Client not found'}), 404
        
        # Get client name for directory - use client.name field directly
        client_name = client.name or client.customer_code
        
        # Use DocumentService sanitization for consistency
        from app.utils.document_service import DocumentService
        client_name_part = DocumentService.sanitize_client_name(client_name)
        
        # Possible directory names (old and new format)
        dir_names = [
            f"{customer_code}_{client_name_part}",
            customer_code
        ]
        
        project_root = Path(__file__).parent.parent.parent
        base_dir = project_root / 'docs' / 'clientdocuments'
        
        untracked_files = []
        
        # Get all tracked files for this client
        tracked_docs = Document.query.filter_by(
            client_customer_code=customer_code,
            document_type='client'
        ).all()
        # Normalize paths for comparison (use forward slashes)
        # Use both file_path and a normalized version to handle any inconsistencies
        tracked_paths = set()
        for doc in tracked_docs:
            # Add the exact file_path from database
            tracked_paths.add(str(doc.file_path).replace('\\', '/'))
            # Also add absolute path version in case of path resolution differences
            abs_path = (project_root / doc.file_path).resolve()
            try:
                tracked_paths.add(str(abs_path.relative_to(project_root)).replace('\\', '/'))
            except ValueError:
                pass  # Skip if path is not relative to project_root
        
        # Debug logging
        logger.debug("Scanning for client %s (name=%s sanitized=%s)", customer_code, client_name, client_name_part)
        logger.debug("Looking in directories: %s | base_dir: %s | tracked_files: %d", dir_names, base_dir, len(tracked_paths))
        if tracked_paths:
            logger.debug("Sample tracked paths: %s", list(tracked_paths)[:3])
        
        # Scan all possible directories
        for dir_name in dir_names:
            client_dir = base_dir / dir_name
            
            logger.debug("Checking directory: %s (exists=%s)", client_dir, client_dir.exists())
            
            if not client_dir.exists():
                continue
            
            # Scan recursively for files
            for root, dirs, files in os.walk(client_dir):
                root_path = Path(root)
                
                logger.debug("Scanning directory: %s (%d files)", root_path, len(files))
                
                # Determine policy_id from directory structure
                policy_id = None
                relative_to_client = root_path.relative_to(client_dir)
                parts = relative_to_client.parts
                
                if parts and parts[0] == 'general':
                    policy_id = None
                elif parts:
                    # Try to find policy by policy_number (new system) or policy_id (old system)
                    policy_folder = parts[0]
                    
                    logger.debug("Policy folder detected: %s", policy_folder)
                    
                    # First try as policy_number
                    policy = PolicyTerm.query.filter_by(
                        client_customer_code=customer_code,
                        policy_number=policy_folder
                    ).first()
                    
                    # If not found and it's a digit, try as old policy_id
                    if not policy and policy_folder.isdigit():
                        policy = PolicyTerm.query.get(int(policy_folder))
                    
                    if policy:
                        policy_id = policy.id
                        logger.debug("Matched to policy ID: %d", policy_id)
                    else:
                        logger.debug("No policy match found for folder: %s", policy_folder)
                
                for filename in files:
                    file_path = root_path / filename
                    
                    # Try to get relative path from project root
                    try:
                        relative_path = file_path.relative_to(project_root)
                        relative_path_str = str(relative_path).replace('\\', '/')
                    except ValueError:
                        # If file is outside project root (e.g., on different drive), use absolute path
                        relative_path_str = str(file_path).replace('\\', '/')
                    
                    logger.debug("Checking file: %s | relative: %s | tracked: %s", filename, relative_path_str, relative_path_str in tracked_paths)
                    
                    # Check if file is tracked
                    if relative_path_str not in tracked_paths:
                        file_size = os.path.getsize(file_path)
                        
                        # Guess mime type
                        ext = filename.lower().split('.')[-1]
                        mime_map = {
                            'pdf': 'application/pdf',
                            'doc': 'application/msword',
                            'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                            'jpg': 'image/jpeg',
                            'jpeg': 'image/jpeg',
                            'png': 'image/png',
                            'gif': 'image/gif',
                        }
                        mime_type = mime_map.get(ext, 'application/octet-stream')
                        
                        logger.debug("  -> UNTRACKED: %s", filename)
                        
                        untracked_files.append({
                            'filename': filename,
                            'file_path': relative_path_str,
                            'file_size': file_size,
                            'mime_type': mime_type,
                            'policy_id': policy_id,
                            'suggested_category': None
                        })
        
        logger.debug("Total untracked files found: %d", len(untracked_files))
        
        return jsonify({
            'success': True,
            'count': len(untracked_files),
            'files': untracked_files
        }), 200
    
    except Exception as e:
        logger.exception('Failed to scan client documents')
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/accounts/<customer_code>/documents/import', methods=['POST'])
def import_client_documents(customer_code):
    """
    Import (register) manually saved documents into database.
    
    JSON Body:
    {
        "files": [
            {
                "file_path": "docs/clientdocuments/123456_Client/general/document.pdf",
                "filename": "document.pdf",
                "document_category_id": 1,
                "policy_id": null,
                "notes": "Imported from filesystem"
            }
        ]
    }
    
    Returns:
        Count of imported documents
    """
    try:
        from pathlib import Path
        import os
        
        # Verify client exists
        client = Client.query.filter_by(customer_code=customer_code).first()
        if not client:
            return jsonify({'error': 'Client not found'}), 404
        
        from marshmallow import ValidationError
        try:
            data = _doc_import_schema.load(request.get_json() or {})
        except ValidationError as err:
            return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

        files_to_import = data.get('files', [])
        
        imported_count = 0
        errors = []
        project_root = Path(__file__).parent.parent.parent
        
        for file_info in files_to_import:
            try:
                file_path = file_info.get('file_path')
                filename = file_info.get('filename')
                category_id = file_info.get('document_category_id')
                policy_id = file_info.get('policy_id')
                notes = file_info.get('notes', 'Imported from filesystem')
                
                if not file_path or not filename or not category_id:
                    errors.append(f"Missing required fields for {filename}")
                    continue
                
                # Verify file exists
                full_path = project_root / file_path
                if not full_path.exists():
                    errors.append(f"File not found: {filename}")
                    continue
                
                # Check if already imported
                existing = Document.query.filter_by(file_path=file_path).first()
                if existing:
                    errors.append(f"Already imported: {filename}")
                    continue
                
                # Get file size
                file_size = os.path.getsize(full_path)
                
                # Create stored filename (use original filename)
                stored_filename = filename
                
                # Determine mime type
                mime_type = file_info.get('mime_type', 'application/octet-stream')
                
                # Create document record
                document = Document(
                    document_type='client',
                    client_customer_code=customer_code,
                    policy_id=policy_id,
                    document_category_id=category_id,
                    filename=filename,
                    stored_filename=stored_filename,
                    file_path=file_path,
                    file_size=file_size,
                    mime_type=mime_type,
                    uploaded_by='system_import',
                    uploaded_at=date.today(),
                    notes=notes
                )
                
                db.session.add(document)
                imported_count += 1
                
            except Exception as e:
                errors.append(f"Error importing {filename}: {str(e)}")
        
        db.session.commit()
        
        # Create audit log
        create_audit_log(
            db=db,
            operation='import',
            entity_type='document',
            entity_id=None,
            changes={'count': imported_count},
            note=f'Imported {imported_count} documents for client {customer_code}'
        )
        
        return jsonify({
            'success': True,
            'imported': imported_count,
            'errors': errors
        }), 200 if imported_count > 0 else 400
    
    except Exception as e:
        logger.exception('Failed to import client documents')
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500


# =============================================================================
# DOCUMENT MERGE
# =============================================================================

def _convert_image_to_pdf(image_path, output_pdf_path):
    """
    Convert an image (JPG/PNG) to PDF.
    
    Args:
        image_path: Path to source image file
        output_pdf_path: Path to output PDF file
        
    Returns:
        True if conversion succeeded, False otherwise
    """
    try:
        import img2pdf
        from PIL import Image
        
        # Open image to check format and size
        img = Image.open(image_path)
        temp_path = None
        
        # Convert RGBA to RGB if necessary (PDFs don't support transparency)
        if img.mode in ('RGBA', 'LA', 'P'):
            rgb_img = Image.new('RGB', img.size, (255, 255, 255))
            rgb_img.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
            temp_path = str(image_path) + '_temp.jpg'
            rgb_img.save(temp_path, 'JPEG', quality=95)
            img.close()
            # Use temp path as string for img2pdf
            pdf_bytes = img2pdf.convert(temp_path)
        else:
            img.close()
            # Convert original image path to string for img2pdf
            pdf_bytes = img2pdf.convert(str(image_path))
        
        # Write PDF to file
        with open(output_pdf_path, 'wb') as f:
            f.write(pdf_bytes)
        
        # Clean up temp file if created
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
        
        return True
    except Exception as e:
        logger.error("Image to PDF conversion failed: %s", e)
        return False


def _convert_docx_to_pdf(docx_path, output_pdf_path):
    """
    Convert DOCX to PDF using platform-appropriate method.
    Uses Word on Windows, LibreOffice on Linux/Docker.
    
    Args:
        docx_path: Path to source .docx file
        output_pdf_path: Path to output .pdf file
        
    Returns:
        True if conversion succeeded, False otherwise
    """
    try:
        import platform
        import subprocess
        
        is_windows = platform.system() == 'Windows'
        
        if is_windows:
            # Windows: Use docx2pdf (requires Microsoft Word)
            try:
                from docx2pdf import convert
                convert(docx_path, output_pdf_path)
                return True
            except Exception as e:
                logger.error("docx2pdf conversion failed: %s", e)
                return False
        else:
            # Linux/Docker: Use LibreOffice
            try:
                output_dir = os.path.dirname(output_pdf_path)
                user_profile = os.environ.get('HOME', '/tmp') + '/.config/libreoffice/4/user'
                result = subprocess.run(
                    [
                        'soffice',
                        '--headless',
                        '--norestore',
                        '--nofirststartwizard',
                        f'-env:UserInstallation=file://{user_profile}',
                        '--convert-to', 'pdf',
                        '--outdir', output_dir,
                        docx_path
                    ],
                    capture_output=True,
                    text=True,
                    timeout=60
                )
                
                if result.returncode == 0:
                    # LibreOffice outputs with same basename, need to rename
                    base_name = os.path.basename(docx_path).replace('.docx', '.pdf')
                    temp_pdf = os.path.join(output_dir, base_name)
                    if os.path.exists(temp_pdf) and temp_pdf != output_pdf_path:
                        os.rename(temp_pdf, output_pdf_path)
                    return os.path.exists(output_pdf_path)
                else:
                    logger.error("LibreOffice conversion failed: %s", result.stderr)
                    return False
            except FileNotFoundError:
                logger.error("LibreOffice not found")
                return False
            except subprocess.TimeoutExpired:
                logger.error("PDF conversion timed out")
                return False
            except Exception as e:
                logger.error("LibreOffice conversion error: %s", e)
                return False
    except Exception as e:
        logger.error("DOCX to PDF conversion error: %s", e)
        return False


@api_bp.route('/documents/merge', methods=['POST'])
def merge_documents():
    """
    Merge multiple documents (PDF, JPG, PNG, DOCX) into a single PDF.
    
    Automatically converts images (JPG/PNG) and Word documents (DOCX) to PDF before merging.
    
    Request Body:
    {
        "document_ids": [1, 2, 3],  // Array of document IDs in desired order
        "output_filename": "Merged_Document.pdf",  // Optional custom filename
        "client_customer_code": "123456",  // Target client for merged document
        "policy_id": 1,  // Optional policy ID
        "category_id": 1,  // Document category
        "notes": "Merged from 3 documents"  // Optional notes
    }
    
    Supported formats: PDF, JPG, JPEG, PNG, DOCX
    
    Returns:
        Document record of merged PDF
    """
    temp_files = []  # Track temporary files for cleanup

    try:
        data = _merge_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    try:
        from pypdf import PdfWriter, PdfReader
        from pathlib import Path
        from datetime import date
        import uuid
        import tempfile

        document_ids         = data['document_ids']
        output_filename      = data['output_filename']
        client_customer_code = data['client_customer_code']
        policy_id            = data['policy_id']
        category_id          = data['category_id']
        notes                = data['notes']
        uploaded_by          = data['uploaded_by']

        if not output_filename.lower().endswith('.pdf'):
            output_filename += '.pdf'

        documents = []
        base_dir = Path(__file__).parent.parent.parent
        supported_types = ['pdf', 'jpg', 'jpeg', 'png', 'docx', 'doc']
        
        for doc_id in document_ids:
            doc = Document.query.get(doc_id)
            if not doc or not _rewrite_document_in_scope(doc):
                return jsonify({'error': f'Document {doc_id} not found'}), 404
            if doc.policy_rewrite_quote_id:
                return jsonify({'error': 'Generated rewrite documents cannot be merged into legacy documents'}), 409
            
            # Verify file exists
            file_path = base_dir / doc.file_path
            if not file_path.exists():
                return jsonify({'error': f'File not found for document {doc_id}: {doc.file_path}'}), 404
            
            # Check if file type is supported
            if not doc.mime_type:
                return jsonify({'error': f'Document {doc_id} has no MIME type'}), 400
            
            mime_lower = doc.mime_type.lower()
            file_ext = doc.filename.lower().split('.')[-1] if '.' in doc.filename else ''
            
            is_supported = any([
                'pdf' in mime_lower,
                'image' in mime_lower and file_ext in ['jpg', 'jpeg', 'png'],
                'wordprocessingml' in mime_lower or file_ext in ['docx', 'doc']
            ])
            
            if not is_supported:
                return jsonify({
                    'error': f'Document {doc_id} type not supported. '
                             f'Supported: PDF, JPG, PNG, DOCX. Got: {doc.mime_type}'
                }), 400
            
            documents.append({
                'doc': doc,
                'path': file_path,
                'mime_type': mime_lower,
                'extension': file_ext
            })
        
        # Create merger (pypdf removed PdfMerger; PdfWriter.append() is the replacement)
        merger = PdfWriter()
        
        # Process each document in the specified order
        for i, item in enumerate(documents):
            try:
                pdf_to_add = None
                needs_conversion = False
                
                # Determine if conversion is needed
                if 'pdf' in item['mime_type']:
                    # Already PDF, use directly
                    pdf_to_add = str(item['path'])
                elif 'image' in item['mime_type'] or item['extension'] in ['jpg', 'jpeg', 'png']:
                    # Convert image to PDF
                    needs_conversion = True
                    temp_pdf = tempfile.NamedTemporaryFile(mode='wb', suffix='.pdf', delete=False)
                    temp_pdf.close()
                    temp_files.append(temp_pdf.name)
                    
                    if _convert_image_to_pdf(str(item['path']), temp_pdf.name):
                        pdf_to_add = temp_pdf.name
                    else:
                        raise Exception(f"Failed to convert image {item['doc'].filename} to PDF")
                elif 'wordprocessingml' in item['mime_type'] or item['extension'] in ['docx', 'doc']:
                    # Convert DOCX to PDF
                    needs_conversion = True
                    temp_pdf = tempfile.NamedTemporaryFile(mode='wb', suffix='.pdf', delete=False)
                    temp_pdf.close()
                    temp_files.append(temp_pdf.name)
                    
                    if _convert_docx_to_pdf(str(item['path']), temp_pdf.name):
                        pdf_to_add = temp_pdf.name
                    else:
                        raise Exception(
                            f"Failed to convert Word document {item['doc'].filename} to PDF. "
                            "Ensure Microsoft Word (Windows) or LibreOffice (Linux) is installed."
                        )
                else:
                    raise Exception(f"Unsupported file type: {item['mime_type']}")
                
                # Add the PDF to the merger
                if pdf_to_add:
                    merger.append(pdf_to_add)
                    
            except Exception as e:
                merger.close()
                # Clean up temp files
                for temp_file in temp_files:
                    try:
                        if os.path.exists(temp_file):
                            os.remove(temp_file)
                    except:
                        pass
                return jsonify({'error': f'Failed to process {item["doc"].filename}: {str(e)}'}), 400
        
        # Get client name for directory
        client = Client.query.filter_by(customer_code=client_customer_code).first()
        if not client:
            merger.close()
            return jsonify({'error': 'Client not found'}), 404
        
        # Use client.name field directly
        client_name = client.name or client.customer_code
        
        # Get policy number if policy_id provided
        from models import PolicyTerm
        policy_number = None
        if policy_id:
            policy = PolicyTerm.query.get(policy_id)
            if policy:
                policy_number = policy.policy_number
        
        # Use centralized path building and directory creation
        from app.utils.document_service import DocumentService
        output_dir = DocumentService.build_client_directory_path(
            client_customer_code=client_customer_code,
            client_name=client_name,
            policy_number=policy_number
        )
        DocumentService.ensure_directory(output_dir)
        
        # Add UUID suffix to prevent collisions
        name_without_ext = output_filename.rsplit('.', 1)[0]
        unique_suffix = str(uuid.uuid4())[:8]
        stored_filename = f"{name_without_ext}_{unique_suffix}.pdf"
        
        output_path = output_dir / stored_filename
        
        # Write merged PDF
        try:
            with open(output_path, 'wb') as output_file:
                merger.write(output_file)
            merger.close()
            DocumentService.set_file_permissions(output_path)
        except Exception as e:
            merger.close()
            # Clean up temp files
            for temp_file in temp_files:
                try:
                    if os.path.exists(temp_file):
                        os.remove(temp_file)
                except:
                    pass
            return jsonify({'error': f'Failed to write merged PDF: {str(e)}'}), 500
        finally:
            # Clean up temporary conversion files
            for temp_file in temp_files:
                try:
                    if os.path.exists(temp_file):
                        os.remove(temp_file)
                except Exception as e:
                    logger.warning("Failed to delete temp file %s: %s", temp_file, e)
        # Get file size
        file_size = output_path.stat().st_size
        
        # Create relative path
        relative_path = output_path.relative_to(base_dir)
        
        # Get or create default category
        if not category_id:
            # Try to find "General Documents" category
            category = DocumentCategory.query.filter_by(name='General Documents').first()
            if not category:
                # Try "Other" as fallback
                category = DocumentCategory.query.filter_by(name='Other').first()
            if not category:
                # Create a default category if none exists
                category = DocumentCategory(
                    name='General Documents',
                    description='General client documents',
                    category_type='client_document',
                    is_active=True,
                    sort_order=999
                )
                db.session.add(category)
                db.session.flush()
            category_id = category.id
        
        # Validate category_id is set
        if not category_id:
            raise ValueError("Unable to determine document category. Please specify category_id.")
        
        # Build notes
        merge_notes = f"Merged from {len(documents)} documents"
        if notes:
            merge_notes = f"{notes}. {merge_notes}"
        
        # Create document record
        merged_doc = Document(
            document_type='client',
            client_customer_code=client_customer_code,
            policy_id=policy_id,
            document_category_id=category_id,
            filename=output_filename,
            stored_filename=stored_filename,
            file_path=str(relative_path),
            file_size=file_size,
            mime_type='application/pdf',
            uploaded_by=uploaded_by,
            uploaded_at=date.today(),
            notes=merge_notes
        )
        
        db.session.add(merged_doc)
        db.session.commit()
        
        # Create audit log
        try:
            create_audit_log(
                db=db,
                operation='merge_documents',
                entity_type='document',
                entity_id=merged_doc.id,
                changes={
                    'source_document_ids': document_ids,
                    'output_filename': output_filename,
                    'client_customer_code': client_customer_code
                },
                note=f'Merged {len(documents)} documents into {output_filename}'
            )
        except Exception as e:
            logger.warning("Failed to create audit log: %s", e)
        
        return jsonify({
            'success': True,
            'document': {
                'id': merged_doc.id,
                'filename': merged_doc.filename,
                'file_path': merged_doc.file_path,
                'file_size': merged_doc.file_size,
                'uploaded_at': merged_doc.uploaded_at.isoformat() if merged_doc.uploaded_at else None
            },
            'message': f'Successfully merged {len(documents)} documents'
        }), 201
    
    except ImportError as e:
        # Clean up temp files
        for temp_file in temp_files:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except:
                pass
        return jsonify({
            'error': f'Required library not installed: {str(e)}. '
                     'Run: pip install pypdf img2pdf pillow'
        }), 500
    except Exception as e:
        logger.exception('Failed to merge documents')
        db.session.rollback()
        # Clean up temp files on any error
        for temp_file in temp_files:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except Exception:
                pass
        return jsonify({'error': 'An unexpected error occurred'}), 500
