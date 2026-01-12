"""Bulk operations endpoints for batch data management."""
from flask import Blueprint, request, jsonify
from datetime import datetime
from models import db, Client, Term, PolicyEvent


def create_bulk_blueprint():
    """Create and configure the bulk operations blueprint."""
    bp = Blueprint('bulk', __name__, url_prefix='/api/bulk')
    
    @bp.route('/clients', methods=['POST'])
    def bulk_clients():
        """Create or update multiple clients in a single request.
        
        Request Body:
            {
                "operations": [
                    {
                        "operation": "create" | "update",
                        "data": { client fields },
                        "id": <client_id>  # Required for update
                    }
                ]
            }
        
        Returns:
            {
                "results": [
                    {
                        "success": true,
                        "id": <client_id>,
                        "operation": "create" | "update",
                        "data": { client data }
                    },
                    {
                        "success": false,
                        "operation": "create",
                        "error": "error message",
                        "data": { input data }
                    }
                ],
                "summary": {
                    "total": 10,
                    "successful": 8,
                    "failed": 2
                }
            }
        """
        data = request.get_json()
        if not data or 'operations' not in data:
            return jsonify({"error": "Missing 'operations' array in request body"}), 400
        
        operations = data['operations']
        if not isinstance(operations, list):
            return jsonify({"error": "'operations' must be an array"}), 400
        
        results = []
        successful = 0
        failed = 0
        
        for op in operations:
            try:
                operation = op.get('operation')
                op_data = op.get('data', {})
                
                if operation == 'create':
                    result = _create_client(op_data)
                    if result['success']:
                        successful += 1
                    else:
                        failed += 1
                    results.append(result)
                
                elif operation == 'update':
                    client_id = op.get('id')
                    if not client_id:
                        results.append({
                            "success": False,
                            "operation": "update",
                            "error": "Missing 'id' for update operation",
                            "data": op_data
                        })
                        failed += 1
                        continue
                    
                    result = _update_client(client_id, op_data)
                    if result['success']:
                        successful += 1
                    else:
                        failed += 1
                    results.append(result)
                
                else:
                    results.append({
                        "success": False,
                        "operation": operation,
                        "error": f"Unknown operation: {operation}",
                        "data": op_data
                    })
                    failed += 1
            
            except Exception as e:
                results.append({
                    "success": False,
                    "operation": op.get('operation'),
                    "error": str(e),
                    "data": op.get('data')
                })
                failed += 1
        
        # Commit all changes at once
        try:
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            return jsonify({
                "error": "Failed to commit bulk operation",
                "details": str(e),
                "results": results
            }), 500
        
        return jsonify({
            "results": results,
            "summary": {
                "total": len(operations),
                "successful": successful,
                "failed": failed
            }
        })
    
    @bp.route('/terms', methods=['POST'])
    def bulk_terms():
        """Create or update multiple terms in a single request.
        
        Request Body:
            {
                "operations": [
                    {
                        "operation": "create" | "update",
                        "data": { term fields },
                        "id": <term_id>  # Required for update
                    }
                ]
            }
        """
        data = request.get_json()
        if not data or 'operations' not in data:
            return jsonify({"error": "Missing 'operations' array in request body"}), 400
        
        operations = data['operations']
        if not isinstance(operations, list):
            return jsonify({"error": "'operations' must be an array"}), 400
        
        results = []
        successful = 0
        failed = 0
        
        for op in operations:
            try:
                operation = op.get('operation')
                op_data = op.get('data', {})
                
                if operation == 'create':
                    result = _create_term(op_data)
                    if result['success']:
                        successful += 1
                    else:
                        failed += 1
                    results.append(result)
                
                elif operation == 'update':
                    term_id = op.get('id')
                    if not term_id:
                        results.append({
                            "success": False,
                            "operation": "update",
                            "error": "Missing 'id' for update operation",
                            "data": op_data
                        })
                        failed += 1
                        continue
                    
                    result = _update_term(term_id, op_data)
                    if result['success']:
                        successful += 1
                    else:
                        failed += 1
                    results.append(result)
                
                else:
                    results.append({
                        "success": False,
                        "operation": operation,
                        "error": f"Unknown operation: {operation}",
                        "data": op_data
                    })
                    failed += 1
            
            except Exception as e:
                results.append({
                    "success": False,
                    "operation": op.get('operation'),
                    "error": str(e),
                    "data": op.get('data')
                })
                failed += 1
        
        try:
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            return jsonify({
                "error": "Failed to commit bulk operation",
                "details": str(e),
                "results": results
            }), 500
        
        return jsonify({
            "results": results,
            "summary": {
                "total": len(operations),
                "successful": successful,
                "failed": failed
            }
        })
    
    return bp


def _create_client(data: dict) -> dict:
    """Create a new client."""
    try:
        name = data.get('name')
        if not name:
            return {
                "success": False,
                "operation": "create",
                "error": "Missing required field: name",
                "data": data
            }
        
        customer_code = data.get('customer_code')
        if not customer_code:
            customer_code = Client.generate_customer_code()
        else:
            # Check if customer_code already exists
            existing = Client.query.filter_by(customer_code=customer_code).first()
            if existing:
                return {
                    "success": False,
                    "operation": "create",
                    "error": f"Customer code {customer_code} already exists",
                    "data": data
                }
        
        client = Client(
            name=name,
            customer_code=customer_code,
            customer_type=data.get('customer_type'),
            first_name=data.get('first_name'),
            last_name=data.get('last_name'),
            company_name=data.get('company_name'),
            contact=data.get('contact'),
            phone=data.get('phone'),
            email=data.get('email'),
            address=data.get('address'),
            address1=data.get('address1'),
            address2=data.get('address2'),
            city=data.get('city'),
            province=data.get('province'),
            postal_code=data.get('postal_code'),
            active=data.get('active', True)
        )
        
        db.session.add(client)
        db.session.flush()  # Get ID without committing
        
        return {
            "success": True,
            "operation": "create",
            "id": client.id,
            "data": _serialize_client(client)
        }
    
    except Exception as e:
        return {
            "success": False,
            "operation": "create",
            "error": str(e),
            "data": data
        }


def _update_client(client_id: int, data: dict) -> dict:
    """Update an existing client."""
    try:
        client = Client.query.get(client_id)
        if not client:
            return {
                "success": False,
                "operation": "update",
                "error": f"Client {client_id} not found",
                "data": data
            }
        
        # Update fields
        if 'name' in data:
            client.name = data['name']
        if 'customer_type' in data:
            client.customer_type = data['customer_type']
        if 'first_name' in data:
            client.first_name = data['first_name']
        if 'last_name' in data:
            client.last_name = data['last_name']
        if 'company_name' in data:
            client.company_name = data['company_name']
        if 'contact' in data:
            client.contact = data['contact']
        if 'phone' in data:
            client.phone = data['phone']
        if 'email' in data:
            client.email = data['email']
        if 'address' in data:
            client.address = data['address']
        if 'address1' in data:
            client.address1 = data['address1']
        if 'address2' in data:
            client.address2 = data['address2']
        if 'city' in data:
            client.city = data['city']
        if 'province' in data:
            client.province = data['province']
        if 'postal_code' in data:
            client.postal_code = data['postal_code']
        if 'active' in data:
            client.active = data['active']
        
        # Update timestamp
        client.updated_at = datetime.utcnow()
        
        return {
            "success": True,
            "operation": "update",
            "id": client.id,
            "data": _serialize_client(client)
        }
    
    except Exception as e:
        return {
            "success": False,
            "operation": "update",
            "error": str(e),
            "data": data
        }


def _create_term(data: dict) -> dict:
    """Create a new term."""
    try:
        client_id = data.get('client_id')
        if not client_id:
            return {
                "success": False,
                "operation": "create",
                "error": "Missing required field: client_id",
                "data": data
            }
        
        policy_number = data.get('policy_number')
        if not policy_number:
            return {
                "success": False,
                "operation": "create",
                "error": "Missing required field: policy_number",
                "data": data
            }
        
        term = Term(
            client_id=client_id,
            policy_number=policy_number,
            line_of_business=data.get('line_of_business'),
            insurer=data.get('insurer'),
            start_date=datetime.fromisoformat(data['start_date']) if data.get('start_date') else None,
            expiry_date=datetime.fromisoformat(data['expiry_date']) if data.get('expiry_date') else None,
            premium=data.get('premium'),
            commission_rate=data.get('commission_rate'),
            is_renewal=data.get('is_renewal', False),
            notes=data.get('notes')
        )
        
        db.session.add(term)
        db.session.flush()
        
        return {
            "success": True,
            "operation": "create",
            "id": term.id,
            "data": _serialize_term(term)
        }
    
    except Exception as e:
        return {
            "success": False,
            "operation": "create",
            "error": str(e),
            "data": data
        }


def _update_term(term_id: int, data: dict) -> dict:
    """Update an existing term."""
    try:
        term = Term.query.get(term_id)
        if not term:
            return {
                "success": False,
                "operation": "update",
                "error": f"Term {term_id} not found",
                "data": data
            }
        
        # Update fields
        if 'policy_number' in data:
            term.policy_number = data['policy_number']
        if 'line_of_business' in data:
            term.line_of_business = data['line_of_business']
        if 'insurer' in data:
            term.insurer = data['insurer']
        if 'start_date' in data:
            term.start_date = datetime.fromisoformat(data['start_date'])
        if 'expiry_date' in data:
            term.expiry_date = datetime.fromisoformat(data['expiry_date'])
        if 'premium' in data:
            term.premium = data['premium']
        if 'commission_rate' in data:
            term.commission_rate = data['commission_rate']
        if 'is_renewal' in data:
            term.is_renewal = data['is_renewal']
        if 'notes' in data:
            term.notes = data['notes']
        
        # Update timestamp
        term.updated_at = datetime.utcnow()
        
        return {
            "success": True,
            "operation": "update",
            "id": term.id,
            "data": _serialize_term(term)
        }
    
    except Exception as e:
        return {
            "success": False,
            "operation": "update",
            "error": str(e),
            "data": data
        }


def _serialize_client(client: Client) -> dict:
    """Serialize a client."""
    return {
        "id": client.id,
        "customer_code": client.customer_code,
        "name": client.name,
        "customer_type": getattr(client, "customer_type", None),
        "first_name": getattr(client, "first_name", None),
        "last_name": getattr(client, "last_name", None),
        "company_name": getattr(client, "company_name", None),
        "contact": getattr(client, "contact", None),
        "phone": getattr(client, "phone", None),
        "email": getattr(client, "email", None),
        "address": getattr(client, "address", None),
        "address1": getattr(client, "address1", None),
        "address2": getattr(client, "address2", None),
        "city": getattr(client, "city", None),
        "province": getattr(client, "province", None),
        "postal_code": getattr(client, "postal_code", None),
        "active": bool(getattr(client, "active", True)),
        "created_at": client.created_at.isoformat() + "Z" if getattr(client, "created_at", None) else None,
        "updated_at": client.updated_at.isoformat() + "Z" if getattr(client, "updated_at", None) else None,
    }


def _serialize_term(term: Term) -> dict:
    """Serialize a term."""
    return {
        "id": term.id,
        "client_id": term.client_id,
        "policy_number": term.policy_number,
        "line_of_business": term.line_of_business,
        "insurer": getattr(term, "insurer", None),
        "start_date": term.start_date.isoformat() if term.start_date else None,
        "expiry_date": term.expiry_date.isoformat() if term.expiry_date else None,
        "premium": float(term.premium) if term.premium else None,
        "commission_rate": float(term.commission_rate) if term.commission_rate else None,
        "commission_amount": float(term.commission_amount) if term.commission_amount else None,
        "paid_commission": float(term.paid_commission) if term.paid_commission else None,
        "is_renewal": getattr(term, "is_renewal", False),
        "notes": getattr(term, "notes", None),
        "created_at": term.created_at.isoformat() + "Z" if getattr(term, "created_at", None) else None,
        "updated_at": term.updated_at.isoformat() + "Z" if getattr(term, "updated_at", None) else None,
    }
