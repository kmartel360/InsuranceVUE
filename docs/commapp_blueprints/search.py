"""Search endpoints for global text search across entities."""
from flask import Blueprint, request, jsonify
from models import db, Client, Term, TodoItem
from sqlalchemy import or_


def create_search_blueprint():
    """Create and configure the search blueprint."""
    bp = Blueprint('search', __name__, url_prefix='/api/search')
    
    @bp.route('', methods=['GET'])
    def global_search():
        """Global text search across multiple entity types.
        
        Query Parameters:
            q (str): Search query string (required)
            entities (str): Comma-separated list of entity types to search
                           Options: clients, terms, todos
                           Default: all entities
            limit (int): Maximum results per entity type (default: 20, max: 100)
        
        Returns:
            JSON with search results grouped by entity type
        
        Example:
            GET /api/search?q=john+smith&entities=clients,todos&limit=10
        """
        # Get query parameter
        query = request.args.get('q', '').strip()
        if not query:
            return jsonify({"error": "Missing required parameter: q"}), 400
        
        # Parse entities parameter
        entities_param = request.args.get('entities', 'clients,terms,todos')
        requested_entities = set(e.strip() for e in entities_param.split(',') if e.strip())
        
        # Get limit parameter
        limit = min(int(request.args.get('limit', 20)), 100)
        
        results = {
            "query": query,
            "results": {},
            "total_results": 0
        }
        
        # Search clients
        if 'clients' in requested_entities:
            client_results = _search_clients(query, limit)
            results["results"]["clients"] = client_results
            results["total_results"] += len(client_results)
        
        # Search terms
        if 'terms' in requested_entities:
            term_results = _search_terms(query, limit)
            results["results"]["terms"] = term_results
            results["total_results"] += len(term_results)
        
        # Search todos
        if 'todos' in requested_entities:
            todo_results = _search_todos(query, limit)
            results["results"]["todos"] = todo_results
            results["total_results"] += len(todo_results)
        
        return jsonify(results)
    
    return bp


def _search_clients(query: str, limit: int) -> list:
    """Search clients by name, customer_code, email, phone, or company_name."""
    search_term = f"%{query}%"
    
    clients = Client.query.filter(
        or_(
            Client.name.ilike(search_term),
            Client.customer_code.ilike(search_term),
            Client.email.ilike(search_term),
            Client.phone.ilike(search_term),
            Client.company_name.ilike(search_term),
            Client.first_name.ilike(search_term),
            Client.last_name.ilike(search_term),
            Client.first_name_2.ilike(search_term),
            Client.last_name_2.ilike(search_term)
        )
    ).limit(limit).all()
    
    return [{
        "id": c.id,
        "customer_code": c.customer_code,
        "name": c.name,
        "customer_type": getattr(c, "customer_type", None),
        "email": getattr(c, "email", None),
        "phone": getattr(c, "phone", None),
        "company_name": getattr(c, "company_name", None),
        "first_name": getattr(c, "first_name", None),
        "last_name": getattr(c, "last_name", None),
        "first_name_2": getattr(c, "first_name_2", None),
        "last_name_2": getattr(c, "last_name_2", None),
        "active": bool(getattr(c, "active", True)),
        "match_type": "client"
    } for c in clients]


def _search_terms(query: str, limit: int) -> list:
    """Search terms by policy_number or client info."""
    search_term = f"%{query}%"
    
    # Search by policy number
    terms = Term.query.filter(
        Term.policy_number.ilike(search_term)
    ).limit(limit).all()
    
    results = []
    for t in terms:
        # Get client info for context
        client = Client.query.get(t.client_id) if t.client_id else None
        
        results.append({
            "id": t.id,
            "policy_number": t.policy_number,
            "line_of_business": t.lob.name if t.lob else None,
            "start_date": t.start_date.isoformat() if t.start_date else None,
            "expiry_date": t.expiry_date.isoformat() if t.expiry_date else None,
            "premium": float(t.premium) if t.premium else None,
            "client_id": t.client_id,
            "client_name": client.name if client else None,
            "client_customer_code": client.customer_code if client else None,
            "match_type": "term"
        })
    
    return results


def _search_todos(query: str, limit: int) -> list:
    """Search todos by note content or client info."""
    search_term = f"%{query}%"
    
    todos = TodoItem.query.filter(
        or_(
            TodoItem.note.ilike(search_term),
            TodoItem.client_customer_code.ilike(search_term)
        )
    ).limit(limit).all()
    
    results = []
    for t in todos:
        results.append({
            "id": t.id,
            "note": t.note,
            "client_customer_code": getattr(t, "client_customer_code", None),
            "follow_up_date": t.follow_up_date.isoformat() if t.follow_up_date else None,
            "completed": t.completed,
            "completed_at": t.completed_at.isoformat() if t.completed_at else None,
            "match_type": "todo"
        })
    
    return results
