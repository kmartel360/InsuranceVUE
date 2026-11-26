"""Audit logging utilities for tracking changes."""
from datetime import datetime
import json


def get_operator():
    """
    Get the current operator/user from request context.

    Always derives identity from the verified JWT user stored in observability
    request contextvars (FastAPI & Flask) or Flask ``g``.
    X-Operator / X-User headers are NOT trusted — callers could spoof them
    to falsify audit trails.

    Returns:
        String identifier for the current user
    """
    from app.observability import get_actor_email

    actor_email = get_actor_email()
    if actor_email:
        return actor_email

    # Fallback for Flask contexts that set g.current_user directly
    try:
        from flask import g
        if hasattr(g, 'current_user') and g.current_user:
            return g.current_user.email
    except Exception:
        pass

    # Default to 'anonymous' for unauthenticated requests (public endpoints)
    return 'anonymous'


def create_audit_log(db, operation, entity_type, entity_id, changes=None, note=None):
    """
    Create an audit log entry.
    
    Args:
        db: SQLAlchemy db instance
        operation: Operation type (create, update, delete, merge)
        entity_type: Type of entity (client, policy, etc.)
        entity_id: ID of the entity
        changes: Dict of changes made
        note: Additional notes
        
    Returns:
        AuditLog instance
    """
    from models import AuditLog
    
    operator = get_operator()
    
    audit = AuditLog(
        operator=operator,
        operation=operation,
        entity_type=entity_type,
        entity_id=str(entity_id),
        changes=json.dumps(changes) if changes else None,
        note=note,
        timestamp=datetime.utcnow()
    )
    
    db.session.add(audit)
    return audit


def log_merge(db, target_id, merged_id, affected_records, note=None):
    """
    Log a merge operation.
    
    Args:
        db: SQLAlchemy db instance
        target_id: ID of the target entity
        merged_id: ID of the merged entity
        affected_records: Dict of affected records by type
        note: Additional notes
        
    Returns:
        AuditLog instance
    """
    changes = {
        'target_id': target_id,
        'merged_id': merged_id,
        'affected_records': affected_records
    }
    
    return create_audit_log(
        db,
        operation='merge',
        entity_type='client',
        entity_id=target_id,
        changes=changes,
        note=note or f"Merged {merged_id} into {target_id}"
    )
