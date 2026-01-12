"""Audit logging utilities for tracking changes."""
from datetime import datetime
from flask import request
import json


def get_operator():
    """
    Get the current operator/user from request context.
    
    Returns:
        String identifier for the current user
    """
    # Try to get from headers first
    operator = request.headers.get('X-Operator')
    if operator:
        return operator
        
    operator = request.headers.get('X-User')
    if operator:
        return operator
        
    # Try to get from Flask-Security current_user
    try:
        from flask_security import current_user
        if current_user and current_user.is_authenticated:
            return current_user.email
    except Exception:
        pass
        
    # Default to 'web' for anonymous requests
    return 'web'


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
