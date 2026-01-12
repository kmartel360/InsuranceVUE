"""
Data integrity blueprint providing advanced filtering and duplicate detection.

Endpoints:
- POST /api/data-integrity/check-duplicate - Check for duplicate clients
- GET /api/clients (enhanced) - Advanced filtering support
- GET /api/terms (enhanced) - Advanced filtering support
"""

from flask import Blueprint, request, jsonify
from models import Client, Term, db
from utils.duplicate_detector import find_duplicate_clients


def create_data_integrity_blueprint():
    """Create and configure the data integrity blueprint"""
    bp = Blueprint('data_integrity', __name__, url_prefix='/api/data-integrity')
    
    @bp.route('/check-duplicate', methods=['POST'])
    def check_duplicate_client():
        """
        Check if client data matches existing clients (duplicate detection).
        
        Request body:
        {
            "name": "John Smith",
            "customer_code": "CS123",
            "email": "john@example.com",
            "phone": "555-1234",
            "fields": ["name", "email", "phone"],  // optional, defaults to all
            "threshold": 0.75  // optional, minimum similarity score
        }
        
        Response:
        {
            "is_duplicate": true,
            "confidence": "high",  // "high" | "medium" | "low"
            "matches": [
                {
                    "client_id": 123,
                    "client_name": "John Smith",
                    "customer_code": "CS123",
                    "score": 0.95,
                    "field_scores": {
                        "name": 1.0,
                        "email": 1.0,
                        "phone": 0.85
                    }
                }
            ]
        }
        """
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Request body required'}), 400
        
        # Extract client data
        client_data = {
            'name': data.get('name', ''),
            'customer_code': data.get('customer_code', ''),
            'email': data.get('email', ''),
            'phone': data.get('phone', ''),
            'company_name': data.get('company_name', ''),
            'first_name': data.get('first_name', ''),
            'last_name': data.get('last_name', ''),
        }
        
        # Get options
        fields = data.get('fields')  # None = use defaults
        threshold = data.get('threshold', 0.60)  # Lower threshold to show more potential matches
        
        # Validate threshold
        try:
            threshold = float(threshold)
            if not 0 <= threshold <= 1:
                raise ValueError()
        except (TypeError, ValueError):
            return jsonify({'error': 'Invalid threshold (must be 0.0 to 1.0)'}), 400
        
        # Check for duplicates
        try:
            result = find_duplicate_clients(
                client_data,
                Client,
                fields=fields,
                threshold=threshold
            )
            return jsonify(result), 200
        except Exception as e:
            return jsonify({'error': f'Duplicate check failed: {str(e)}'}), 500
    
    @bp.route('/merge-suggestion', methods=['POST'])
    def suggest_merge():
        """
        Suggest which client records could be merged.
        
        Request body:
        {
            "client_ids": [123, 456],  // IDs of clients to analyze
            "threshold": 0.75  // optional
        }
        
        Response:
        {
            "can_merge": true,
            "similarity_score": 0.92,
            "conflicts": [],  // List of conflicting fields
            "suggested_values": {  // Recommended values for merged record
                "name": "John Smith",
                "email": "john@example.com"
            }
        }
        """
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Request body required'}), 400
        
        client_ids = data.get('client_ids', [])
        if len(client_ids) != 2:
            return jsonify({'error': 'Exactly 2 client IDs required'}), 400
        
        # Fetch clients
        client1 = Client.query.get(client_ids[0])
        client2 = Client.query.get(client_ids[1])
        
        if not client1 or not client2:
            return jsonify({'error': 'One or both clients not found'}), 404
        
        # Compare clients
        from utils.duplicate_detector import DuplicateDetector
        detector = DuplicateDetector()
        
        client1_data = {
            'id': client1.id,
            'name': client1.name or '',
            'customer_code': client1.customer_code or '',
            'email': client1.email or '',
            'phone': client1.phone or '',
            'company_name': client1.company_name or '',
        }
        
        client2_data = {
            'id': client2.id,
            'name': client2.name or '',
            'customer_code': client2.customer_code or '',
            'email': client2.email or '',
            'phone': client2.phone or '',
            'company_name': client2.company_name or '',
        }
        
        comparison = detector._compare_clients(
            client1_data,
            client2_data,
            ['name', 'email', 'phone', 'customer_code', 'company_name']
        )
        
        # Determine conflicts and suggested values
        conflicts = []
        suggested_values = {}
        
        for field in ['name', 'email', 'phone', 'customer_code', 'company_name']:
            val1 = getattr(client1, field, None) or ''
            val2 = getattr(client2, field, None) or ''
            
            if val1 and val2 and val1 != val2:
                conflicts.append({
                    'field': field,
                    'client1_value': val1,
                    'client2_value': val2
                })
                # Suggest longer/more complete value
                suggested_values[field] = val1 if len(val1) >= len(val2) else val2
            elif val1:
                suggested_values[field] = val1
            elif val2:
                suggested_values[field] = val2
        
        threshold = data.get('threshold', 0.75)
        can_merge = comparison['score'] >= threshold
        
        return jsonify({
            'can_merge': can_merge,
            'similarity_score': comparison['score'],
            'field_scores': comparison['field_scores'],
            'conflicts': conflicts,
            'suggested_values': suggested_values
        }), 200
    
    return bp
