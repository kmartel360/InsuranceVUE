"""Optimistic locking utilities for concurrent update protection."""
from __future__ import annotations

from functools import wraps
from typing import Any

from flask import jsonify
from pydantic import TypeAdapter
from pydantic import ValidationError as PydanticValidationError

from app.validation import DomainValidationError, PositiveStrictInt

_POSITIVE_VERSION: TypeAdapter[int] = TypeAdapter(PositiveStrictInt)


class VersionMismatchError(Exception):
    """Raised when entity version doesn't match expected version."""

    def __init__(self, current_version: Any, provided_version: Any) -> None:
        self.current_version = current_version
        self.provided_version = provided_version
        super().__init__(
            f"Version mismatch: current={current_version}, provided={provided_version}"
        )


def required_version(payload: Any, field: str = "version") -> int:
    """Parse a strict positive version from a command payload."""
    if not isinstance(payload, dict) or field not in payload:
        raise DomainValidationError({field: ["Missing data for required field."]})
    value = payload.get(field)
    if value is None:
        raise DomainValidationError({field: ["Field may not be null."]})
    try:
        return _POSITIVE_VERSION.validate_python(value)
    except PydanticValidationError as exc:
        messages = [str(err.get("msg", "Not a valid integer.")) for err in exc.errors()]
        raise DomainValidationError({field: messages}) from exc


def require_current_version(entity: Any, payload: Any, field: str = "version") -> int:
    expected = required_version(payload, field)
    check_version(entity, expected)
    return expected


def version_conflict_response(error):
    return jsonify({
        'success': False,
        'error': 'Version conflict',
        'message': 'The record changed. Reload and review before retrying.',
        'current_version': error.current_version,
        'provided_version': error.provided_version,
    }), 409


def check_version(entity, expected_version):
    """
    Check if entity version matches expected version.
    
    Args:
        entity: SQLAlchemy model instance with 'version' field
        expected_version: Expected version number
        
    Raises:
        VersionMismatchError: If versions don't match
    """
    if not hasattr(entity, 'version'):
        return  # Entity doesn't support versioning
        
    if entity.version != expected_version:
        raise VersionMismatchError(entity.version, expected_version)


def increment_version(entity):
    """
    Increment entity version field.
    
    Args:
        entity: SQLAlchemy model instance with 'version' field
    """
    if hasattr(entity, 'version'):
        if entity.version is None:
            entity.version = 1
        else:
            entity.version += 1


def with_version_check(func):
    """
    Decorator to automatically check version before update.
    
    Expects 'version' in request JSON body.
    Returns 409 Conflict if version mismatch.
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except VersionMismatchError as e:
            return jsonify({
                'error': 'Version conflict',
                'message': str(e),
                'current_version': e.current_version,
                'provided_version': e.provided_version
            }), 409
            
    return wrapper


def add_version_to_dict(entity, data_dict):
    """
    Add version field to serialized dictionary.
    
    Args:
        entity: SQLAlchemy model instance
        data_dict: Dictionary to add version to
        
    Returns:
        Updated dictionary with version field
    """
    if hasattr(entity, 'version'):
        data_dict['version'] = entity.version
    return data_dict


def database_version_conflict():
    """Handle a mapper predicate failure without committing pending mutations."""
    from flask import current_app

    from app.extensions import db

    db.session.rollback()
    current_app.logger.info("Database version conflict; request mutations rolled back")
    return jsonify({
        'success': False,
        'error': 'Version conflict',
        'message': 'A record changed while this request was saving. Reload and review before retrying.',
    }), 409
