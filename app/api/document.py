"""Document management API endpoints."""
from flask import jsonify, request, send_file
from werkzeug.exceptions import BadRequest
from app.extensions import db
from app.utils.document_service import DocumentService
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
    
    Returns:
        List of document categories with id, name, description, sort_order
    """
    try:
        active_only = request.args.get('active_only', 'true').lower() == 'true'
        categories = DocumentService.get_all_categories(active_only=active_only)
        
        return jsonify({
            'data': [cat.to_dict() for cat in categories],
            'total': len(categories)
        }), 200
    
    except Exception as e:
        print(f"Error getting document categories: {e}")
        traceback.print_exc()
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
        
        # Check if file exists
        from pathlib import Path
        file_path = Path(document.file_path)
        if not file_path.exists():
            return jsonify({'error': 'File not found on disk'}), 404
        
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
        DocumentService.delete_document(document_id)
        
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
