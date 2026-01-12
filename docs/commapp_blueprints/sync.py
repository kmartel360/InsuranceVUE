"""Delta sync endpoints for mobile clients."""
from flask import Blueprint, request, jsonify
from datetime import datetime
from models import db, Client, Term, PolicyEvent


def create_sync_blueprint():
    """Create and configure the sync blueprint."""
    bp = Blueprint('sync', __name__, url_prefix='/api/sync')
    
    @bp.route('/changes', methods=['GET'])
    def get_changes():
        """Get all changes since a given timestamp.
        
        Query Parameters:
            since (str): ISO 8601 timestamp (YYYY-MM-DDTHH:MM:SS.sssZ)
            entities (str): Comma-separated list of entities (clients,terms,events)
                           Default: all entities
        
        Returns:
            JSON with created, updated, and deleted records for each entity type.
        
        Example:
            GET /api/sync/changes?since=2024-01-15T10:30:00.000Z&entities=clients,terms
        """
        # Parse 'since' parameter
        since_str = request.args.get('since')
        if not since_str:
            return jsonify({"error": "Missing required parameter: since"}), 400
        
        try:
            # Parse ISO 8601 timestamp
            since_dt = datetime.fromisoformat(since_str.replace('Z', '+00:00'))
        except ValueError:
            return jsonify({"error": "Invalid timestamp format. Use ISO 8601 (YYYY-MM-DDTHH:MM:SS.sssZ)"}), 400
        
        # Parse entities parameter
        entities_param = request.args.get('entities', 'clients,terms,events')
        requested_entities = set(e.strip() for e in entities_param.split(','))
        
        response = {
            "sync_timestamp": datetime.utcnow().isoformat() + "Z",
            "since": since_str,
            "changes": {}
        }
        
        # Sync clients
        if 'clients' in requested_entities:
            # Note: SQLite doesn't have native deleted_at tracking
            # This requires updated_at timestamps on all models
            clients_updated = Client.query.filter(
                Client.updated_at > since_dt
            ).all()
            
            response["changes"]["clients"] = {
                "updated": [_serialize_client(c) for c in clients_updated],
                "deleted": []  # TODO: Implement soft delete tracking
            }
        
        # Sync terms
        if 'terms' in requested_entities:
            terms_updated = Term.query.filter(
                Term.updated_at > since_dt
            ).all()
            
            response["changes"]["terms"] = {
                "updated": [_serialize_term(t) for t in terms_updated],
                "deleted": []  # TODO: Implement soft delete tracking
            }
        
        # Sync policy events
        if 'events' in requested_entities:
            events_updated = PolicyEvent.query.filter(
                PolicyEvent.updated_at > since_dt
            ).all()
            
            response["changes"]["events"] = {
                "updated": [_serialize_event(e) for e in events_updated],
                "deleted": []  # TODO: Implement soft delete tracking
            }
        
        return jsonify(response)
    
    @bp.route('/full', methods=['GET'])
    def full_sync():
        """Get full snapshot of all data (for initial sync).
        
        Query Parameters:
            entities (str): Comma-separated list of entities (clients,terms,events)
                           Default: all entities
        
        Returns:
            JSON with all records for requested entities.
        """
        entities_param = request.args.get('entities', 'clients,terms,events')
        requested_entities = set(e.strip() for e in entities_param.split(','))
        
        response = {
            "sync_timestamp": datetime.utcnow().isoformat() + "Z",
            "full_sync": True,
            "data": {}
        }
        
        if 'clients' in requested_entities:
            clients = Client.query.all()
            response["data"]["clients"] = [_serialize_client(c) for c in clients]
        
        if 'terms' in requested_entities:
            terms = Term.query.all()
            response["data"]["terms"] = [_serialize_term(t) for t in terms]
        
        if 'events' in requested_entities:
            events = PolicyEvent.query.all()
            response["data"]["events"] = [_serialize_event(e) for e in events]
        
        return jsonify(response)
    
    return bp


def _serialize_client(client: Client) -> dict:
    """Serialize a client for sync response."""
    return {
        "id": client.id,
        "customer_code": client.customer_code,
        "name": client.name,
        "customer_type": getattr(client, "customer_type", None),
        "first_name": getattr(client, "first_name", None),
        "last_name": getattr(client, "last_name", None),
        "first_name_2": getattr(client, "first_name_2", None),
        "last_name_2": getattr(client, "last_name_2", None),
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
    """Serialize a term for sync response."""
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


def _serialize_event(event: PolicyEvent) -> dict:
    """Serialize a policy event for sync response."""
    return {
        "id": event.id,
        "term_id": event.policy_id,
        "event_type": event.event_type,
        "event_date": event.event_date.isoformat() if event.event_date else None,
        "description": event.description,
        "amount": float(event.amount) if event.amount else None,
        "created_at": event.created_at.isoformat() + "Z" if getattr(event, "created_at", None) else None,
        "updated_at": event.updated_at.isoformat() + "Z" if getattr(event, "updated_at", None) else None,
    }
