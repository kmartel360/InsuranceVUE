"""
Optimistic locking support for preventing concurrent update conflicts.

Implements version-based locking where each record has a version number.
On update, the version must match the current version in the database.
"""

from functools import wraps
from flask import jsonify, request
from sqlalchemy.exc import SQLAlchemyError


class OptimisticLockError(Exception):
    """Raised when optimistic lock check fails (version mismatch)"""
    def __init__(self, message="Version conflict detected", current_version=None, provided_version=None):
        self.message = message
        self.current_version = current_version
        self.provided_version = provided_version
        super().__init__(self.message)


def check_version(entity, expected_version):
    """
    Check if entity version matches expected version.
    
    Args:
        entity: SQLAlchemy model instance with _version attribute
        expected_version: Expected version number
    
    Raises:
        OptimisticLockError: If version mismatch detected
    """
    if not hasattr(entity, '_version'):
        # Entity doesn't support versioning
        return
    
    current_version = entity._version or 1
    
    if expected_version is None:
        # No version provided, skip check
        return
    
    if int(expected_version) != current_version:
        raise OptimisticLockError(
            message=f"Version conflict: expected {expected_version}, current {current_version}",
            current_version=current_version,
            provided_version=expected_version
        )


def increment_version(entity):
    """
    Increment entity version number.
    
    Should be called before committing changes.
    """
    if hasattr(entity, '_version'):
        current = entity._version or 1
        entity._version = current + 1


def with_optimistic_lock(model_class, id_param='id', version_param='_version'):
    """
    Decorator for endpoints that update entities with optimistic locking.
    
    Usage:
        @app.route('/api/clients/<int:id>', methods=['PUT'])
        @with_optimistic_lock(Client)
        def update_client(id):
            # Entity is available as g.entity
            # Version check already performed
            # Update entity fields...
            db.session.commit()  # Version is auto-incremented
    
    Args:
        model_class: SQLAlchemy model class
        id_param: Name of ID parameter in route
        version_param: Name of version field in request body
    """
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            from flask import g
            
            # Get entity ID from route parameters
            entity_id = kwargs.get(id_param)
            if entity_id is None:
                return jsonify({'error': f'Missing {id_param} parameter'}), 400
            
            # Fetch entity
            entity = model_class.query.get(entity_id)
            if not entity:
                return jsonify({'error': f'{model_class.__name__} not found'}), 404
            
            # Get expected version from request
            data = request.get_json() or {}
            expected_version = data.get(version_param)
            
            # Check version
            try:
                check_version(entity, expected_version)
            except OptimisticLockError as e:
                return jsonify({
                    'error': 'version_conflict',
                    'message': e.message,
                    'current_version': e.current_version,
                    'provided_version': e.provided_version
                }), 409  # Conflict
            
            # Store entity in g for use in handler
            g.entity = entity
            g.original_version = entity._version if hasattr(entity, '_version') else None
            
            # Call handler
            result = f(*args, **kwargs)
            
            # Auto-increment version after handler (before commit)
            # Handler should call db.session.commit()
            if hasattr(entity, '_version'):
                increment_version(entity)
            
            return result
        
        return wrapped
    return decorator


def add_version_to_response(entity_dict, entity):
    """
    Add version field to entity dictionary response.
    
    Usage:
        client_dict = client.to_dict()
        add_version_to_response(client_dict, client)
    """
    if hasattr(entity, '_version'):
        entity_dict['_version'] = entity._version or 1


def ensure_version_column(db, model_class):
    """
    Ensure _version column exists on model table.
    
    Call this during app initialization or schema migration.
    
    Args:
        db: SQLAlchemy db instance
        model_class: Model class to add version column to
    """
    from sqlalchemy import Column, Integer, inspect
    
    table_name = model_class.__tablename__
    inspector = inspect(db.engine)
    columns = [col['name'] for col in inspector.get_columns(table_name)]
    
    if '_version' not in columns:
        # Add column using raw SQL (safer for existing data)
        try:
            db.engine.execute(f'ALTER TABLE {table_name} ADD COLUMN _version INTEGER DEFAULT 1')
            db.session.commit()
            print(f'Added _version column to {table_name}')
        except SQLAlchemyError as e:
            db.session.rollback()
            print(f'Error adding _version column to {table_name}: {e}')


def init_optimistic_locking(db, models):
    """
    Initialize optimistic locking for specified models.
    
    Call during app startup:
        from utils.optimistic_locking import init_optimistic_locking
        init_optimistic_locking(db, [Client, Term])
    
    Args:
        db: SQLAlchemy db instance
        models: List of model classes to enable versioning for
    """
    for model in models:
        ensure_version_column(db, model)
