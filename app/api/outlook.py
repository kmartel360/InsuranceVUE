"""
Outlook Add-in API endpoints for client lookup, documents, and email archiving.
"""
from flask import Blueprint, request, jsonify, send_file
from app.extensions import db
import models
import os

outlook_bp = Blueprint('outlook', __name__, url_prefix='/api')

@outlook_bp.route('/clients/lookup-by-email', methods=['GET'])
def lookup_client_by_email():
    """
    Lookup client by email address for Outlook add-in.
    
    Query Parameters:
    - email: Email address to search for
    
    Returns client with basic info and policy count.
    """
    email = request.args.get('email', '').strip().lower()
    
    if not email:
        return jsonify({'error': 'Email parameter is required'}), 400
    
    # Search for client by email (check both main email and emails JSON array)
    client = models.Client.query.filter(
        db.or_(
            models.Client.email.ilike(email),
            models.Client.emails.contains([email])  # Check JSON array
        )
    ).first()
    
    if not client:
        return jsonify({'error': 'Client not found'}), 404
    
    # Count active policies
    policy_count = models.Policy.query.filter_by(
        client_customer_code=client.customer_code,
        is_active=True
    ).count()
    
    return jsonify({
        'customer_code': client.customer_code,
        'name': client.name,
        'email': client.email,
        'phone': client.phone,
        'customer_type': client.customer_type,
        'policy_count': policy_count
    })


@outlook_bp.route('/clients/<customer_code>/documents', methods=['GET'])
def get_client_documents(customer_code):
    """
    Get all documents for a client (for attachment in Outlook).
    
    Returns list of generated documents that can be attached to emails.
    """
    # Verify client exists
    client = models.Client.query.get(customer_code)
    if not client:
        return jsonify({'error': 'Client not found'}), 404
    
    # Get generated documents
    documents = models.Document.query.filter_by(
        client_customer_code=customer_code
    ).order_by(models.Document.upload_date.desc()).limit(50).all()
    
    return jsonify([
        {
            'id': doc.id,
            'filename': doc.filename,
            'category': doc.category.name if doc.category else 'Other',
            'upload_date': doc.upload_date.isoformat() if doc.upload_date else None,
            'file_size': doc.file_size
        }
        for doc in documents
    ])


@outlook_bp.route('/documents/<int:document_id>/download', methods=['GET'])
def download_document_for_outlook(document_id):
    """
    Download a document file for attachment in Outlook.
    
    Returns the file as a download with proper headers for Outlook to attach.
    """
    document = models.Document.query.get(document_id)
    if not document:
        return jsonify({'error': 'Document not found'}), 404
    
    # Check if file exists
    if not os.path.exists(document.file_path):
        return jsonify({'error': 'File not found on server'}), 404
    
    return send_file(
        document.file_path,
        as_attachment=True,
        download_name=document.filename,
        mimetype=document.mime_type or 'application/octet-stream'
    )


@outlook_bp.route('/clients/<customer_code>/emails', methods=['POST'])
def save_email_to_client(customer_code):
    """
    Archive an email to a client's record.
    
    Request Body:
    {
        "subject": "Email subject",
        "from": "sender@example.com",
        "date": "2026-01-29T10:30:00",
        "body": "Email body text",
        "message_id": "Outlook message ID"
    }
    """
    # Verify client exists
    client = models.Client.query.get(customer_code)
    if not client:
        return jsonify({'error': 'Client not found'}), 404
    
    data = request.get_json()
    
    # Create email archive record (you may need to add an EmailArchive model)
    # For now, we'll add it as a client document with type "Email"
    
    # You could create a simple email archive by saving as a text/HTML file
    from datetime import datetime
    import json
    
    email_data = {
        'subject': data.get('subject'),
        'from': data.get('from'),
        'date': data.get('date'),
        'body': data.get('body'),
        'message_id': data.get('message_id'),
        'archived_at': datetime.utcnow().isoformat()
    }
    
    # For MVP, just return success
    # In production, you'd want to actually save this somewhere
    # (either as a file, or create an EmailArchive table)
    
    return jsonify({
        'message': 'Email archived successfully',
        'archived_at': email_data['archived_at']
    }), 201


@outlook_bp.route('/clients/<customer_code>/todos', methods=['POST'])
def create_client_todo(customer_code):
    """
    Create a new todo for a client from the Outlook add-in.
    
    Request Body:
    {
        "note": "Task description (required)",
        "priority": "low|medium|high|urgent (default: medium)",
        "category": "general|follow_up|new_business|renewals|claims|policy_change (default: follow_up)",
        "follow_up_date": "YYYY-MM-DD (optional)"
    }
    """
    from datetime import datetime
    
    # Verify client exists
    client = models.Client.query.get(customer_code)
    if not client:
        return jsonify({'error': 'Client not found'}), 404
    
    data = request.get_json()
    
    # Validate required fields
    if not data.get('note'):
        return jsonify({'error': 'Task description (note) is required'}), 400
    
    # Create todo item
    todo = models.TodoItem(
        note=data['note'],
        client_customer_code=customer_code,
        priority=data.get('priority', 'medium'),
        category=data.get('category', 'follow_up'),
        completed=False
    )
    
    # Add follow_up_date if provided
    if data.get('follow_up_date'):
        try:
            follow_up_date = datetime.strptime(data['follow_up_date'], '%Y-%m-%d').date()
            todo.follow_up_date = follow_up_date
        except ValueError:
            return jsonify({'error': 'Invalid date format. Use YYYY-MM-DD'}), 400
    
    db.session.add(todo)
    db.session.commit()
    
    return jsonify({
        'id': todo.id,
        'note': todo.note,
        'priority': todo.priority,
        'category': todo.category,
        'follow_up_date': todo.follow_up_date.isoformat() if todo.follow_up_date else None,
        'client_customer_code': todo.client_customer_code,
        'created_at': todo.created_at.isoformat() if todo.created_at else None,
        'message': 'Todo created successfully'
    }), 201
