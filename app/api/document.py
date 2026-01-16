"""Document management API endpoints."""
from flask import jsonify, request, send_file
from werkzeug.exceptions import BadRequest
from app.extensions import db
from app.utils.document_service import DocumentService
from app.utils.audit import create_audit_log
from . import api_bp
from models import Document, DocumentCategory, Client
import traceback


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
        print(f"Error getting document categories: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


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
    try:
        data = request.get_json()
        
        # Validate required fields
        if not data.get('name'):
            return jsonify({'error': 'Category name is required'}), 400
        
        # Check for duplicate name
        existing = DocumentCategory.query.filter_by(name=data['name']).first()
        if existing:
            return jsonify({'error': f'Category "{data["name"]}" already exists'}), 409
        
        # Auto-assign sort_order if not provided
        if 'sort_order' not in data:
            max_order = db.session.query(db.func.max(DocumentCategory.sort_order)).scalar() or 0
            data['sort_order'] = max_order + 1
        
        # Create category
        category = DocumentCategory(
            name=data['name'],
            description=data.get('description', ''),
            category_type=data.get('category_type', 'client_document'),
            requires_policy=data.get('requires_policy', False),
            sort_order=data.get('sort_order', 0),
            is_active=data.get('is_active', True)
        )
        
        db.session.add(category)
        db.session.commit()
        
        return jsonify({
            'message': 'Category created successfully',
            'category': category.to_dict()
        }), 201
    
    except Exception as e:
        print(f"Error creating category: {e}")
        traceback.print_exc()
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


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
        
        data = request.get_json()
        
        # Check for duplicate name if changing name
        if 'name' in data and data['name'] != category.name:
            existing = DocumentCategory.query.filter_by(name=data['name']).first()
            if existing:
                return jsonify({'error': f'Category "{data["name"]}" already exists'}), 409
        
        # Update fields
        if 'name' in data:
            category.name = data['name']
        if 'description' in data:
            category.description = data['description']
        if 'sort_order' in data:
            category.sort_order = data['sort_order']
        if 'is_active' in data:
            category.is_active = data['is_active']
        
        db.session.commit()
        
        return jsonify({
            'message': 'Category updated successfully',
            'category': category.to_dict()
        }), 200
    
    except Exception as e:
        print(f"Error updating category: {e}")
        traceback.print_exc()
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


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
        print(f"Error deleting category: {e}")
        traceback.print_exc()
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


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
        print(f"Error toggling category: {e}")
        traceback.print_exc()
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


# =============================================================================
# CLIENT DOCUMENTS
# =============================================================================

@api_bp.route('/clients/<customer_code>/documents', methods=['GET'])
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
        
        return jsonify({
            'data': [doc.to_dict() for doc in documents],
            'total': len(documents),
            'client_customer_code': customer_code
        }), 200
    
    except Exception as e:
        print(f"Error getting client documents: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@api_bp.route('/clients/<customer_code>/documents', methods=['POST'])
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
        
        # Get form data
        document_category_id = request.form.get('document_category_id', type=int)
        if not document_category_id:
            return jsonify({'error': 'document_category_id is required'}), 400
        
        # Verify category exists
        category = DocumentCategory.query.get(document_category_id)
        if not category:
            return jsonify({'error': f'Category {document_category_id} not found'}), 404
        
        policy_id = request.form.get('policy_id', type=int)
        notes = request.form.get('notes')
        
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
        
        return jsonify({
            'message': 'Document uploaded successfully',
            'document': document.to_dict(),
            'download_url': f'/api/documents/{document.id}/download'
        }), 201
    
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    
    except Exception as e:
        print(f"Error uploading document: {e}")
        traceback.print_exc()
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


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
        return jsonify(document.to_dict()), 200
    
    except ValueError as e:
        return jsonify({'error': str(e)}), 404
    
    except Exception as e:
        print(f"Error getting document: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@api_bp.route('/documents/<int:document_id>/download', methods=['GET'])
def download_document(document_id):
    """
    Download document file.
    
    Returns:
        File stream with appropriate headers
    """
    try:
        document = DocumentService.get_document(document_id)
        
        # Resolve file path relative to project root
        from pathlib import Path
        project_root = Path(__file__).parent.parent.parent
        file_path = project_root / document.file_path
        
        if not file_path.exists():
            return jsonify({'error': f'File not found on disk: {file_path}'}), 404
        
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
        print(f"Error downloading document: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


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
        data = request.get_json()
        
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
        print(f"Error updating document: {e}")
        traceback.print_exc()
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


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
        if not document:
            return jsonify({'error': 'Document not found'}), 404
        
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
        print(f"Error deleting document: {e}")
        traceback.print_exc()
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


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
        data = request.get_json()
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
        print(f"Error reassigning document: {e}")
        traceback.print_exc()
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


# =============================================================================
# BUSINESS/TAX DOCUMENTS
# =============================================================================

@api_bp.route('/business/documents', methods=['POST'])
def upload_business_document():
    """
    Upload a business/tax receipt.
    
    Form Data:
    - file: File upload
    - document_category_id: Category ID
    - tax_category_id: Tax category ID
    - expense_date: Date of expense (YYYY-MM-DD)
    - expense_amount: Amount of expense
    - notes: Optional notes
    
    Returns:
        Document metadata
    """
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
        print(f"Error uploading business document: {e}")
        traceback.print_exc()
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@api_bp.route('/business/documents', methods=['GET'])
def get_business_documents():
    """
    Get business/tax documents for current user.
    
    Query Parameters:
    - tax_year: Filter by tax year (e.g., 2026)
    - tax_category_id: Filter by tax category
    - page: Page number (default 1)
    - per_page: Items per page (default 50)
    
    Returns:
        List of business documents
    """
    try:
        from flask import g
        user_id = getattr(g, 'current_user_id', None)
        if not user_id:
            return jsonify({'error': 'Authentication required'}), 401
        
        # Get query parameters
        tax_year = request.args.get('tax_year', type=int)
        tax_category_id = request.args.get('tax_category_id', type=int)
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 50, type=int)
        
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
        print(f"Error getting business documents: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@api_bp.route('/business/tax-summary', methods=['GET'])
def get_tax_summary():
    """
    Get tax summary grouped by category for a specific year.
    
    Query Parameters:
    - tax_year: Year to summarize (required)
    
    Returns:
        Tax summary with totals per category
    """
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
            TaxCategory.category_type.label('category_type'),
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
            TaxCategory.category_type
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
                    'category_type': row.category_type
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
        print(f"Error getting tax summary: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500
