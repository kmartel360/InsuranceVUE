"""Pagination utilities for API endpoints."""
from flask import request
from math import ceil


def _get_default_page_size() -> int:
    """Read pagination.default_page_size from SystemSettings (fallback: 50)."""
    try:
        from app.utils.settings_service import SettingsService
        return int(SettingsService.get('pagination.default_page_size', default=50))
    except Exception:
        return 50


def _get_max_page_size() -> int:
    """Read pagination.max_page_size from SystemSettings (fallback: 100)."""
    try:
        from app.utils.settings_service import SettingsService
        return int(SettingsService.get('pagination.max_page_size', default=100))
    except Exception:
        return 100


class PaginationResult:
    """Result object for paginated queries."""
    
    def __init__(self, items, total, page, limit):
        self.items = items
        self.total = total
        self.page = page
        self.limit = limit
        self.pages = ceil(total / limit) if limit > 0 else 0
        
    def to_dict(self):
        """Convert pagination result to dictionary."""
        return {
            'pagination': {
                'total': self.total,
                'page': self.page,
                'limit': self.limit,
                'pages': self.pages
            }
        }


def paginate(query, page=None, limit=None, max_limit=None, default_limit=None):
    """
    Paginate a SQLAlchemy query.

    Args:
        query: SQLAlchemy query object
        page: Page number (1-indexed)
        limit: Items per page
        max_limit: Maximum allowed limit (defaults to pagination.max_page_size setting)
        default_limit: Default limit if not specified (defaults to pagination.default_page_size setting)

    Returns:
        PaginationResult with items and metadata
    """
    if default_limit is None:
        default_limit = _get_default_page_size()
    if max_limit is None:
        max_limit = _get_max_page_size()
    # Get page and limit from request args if not provided
    if page is None:
        try:
            page = int(request.args.get('page', 1))
        except (TypeError, ValueError):
            page = 1
            
    if limit is None:
        try:
            # Check both 'limit' and 'per_page' parameters
            limit = int(request.args.get('limit') or request.args.get('per_page') or default_limit)
        except (TypeError, ValueError):
            limit = default_limit
    
    # Enforce bounds
    page = max(1, page)
    limit = min(max(1, limit), max_limit)
    
    # Get total count
    total = query.count()
    
    # Get items for current page
    offset = (page - 1) * limit
    items = query.offset(offset).limit(limit).all()
    
    return PaginationResult(items, total, page, limit)


def get_sort_params(allowed_fields=None, default_sort=None, default_order='asc'):
    """
    Extract and validate sort parameters from request.
    
    Args:
        allowed_fields: List of allowed sort fields
        default_sort: Default sort field
        default_order: Default sort order ('asc' or 'desc')
        
    Returns:
        Tuple of (sort_field, sort_order)
    """
    sort_field = request.args.get('sort', default_sort)
    sort_order = request.args.get('order', default_order).lower()
    
    # Validate sort field (silently default if invalid)
    if allowed_fields and sort_field not in allowed_fields:
        sort_field = default_sort
        
    # Validate sort order (silently default if invalid)
    if sort_order not in ('asc', 'desc'):
        sort_order = default_order
        
    return sort_field, sort_order


def apply_sorting(query, model, sort_field, sort_order='asc'):
    """
    Apply sorting to a SQLAlchemy query.
    
    Args:
        query: SQLAlchemy query object
        model: SQLAlchemy model class
        sort_field: Field name to sort by
        sort_order: 'asc' or 'desc'
        
    Returns:
        Query with sorting applied
    """
    if not sort_field or not hasattr(model, sort_field):
        return query
        
    field = getattr(model, sort_field)
    if sort_order == 'desc':
        return query.order_by(field.desc())
    else:
        return query.order_by(field.asc())
