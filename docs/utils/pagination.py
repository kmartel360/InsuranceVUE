"""Pagination utilities for API endpoints."""
from typing import Any, Dict, List, Optional
from datetime import datetime
from flask import request
from sqlalchemy.orm import Query


class PaginationResult:
    """Container for paginated query results."""
    
    def __init__(self, items: List[Any], page: int, limit: int, total: int):
        self.items = items
        self.page = page
        self.limit = limit
        self.total = total
        self.pages = (total + limit - 1) // limit if limit > 0 else 0
        self.has_next = page < self.pages
        self.has_prev = page > 1
    
    def to_dict(self, serializer=None) -> Dict[str, Any]:
        """Convert pagination result to dictionary format.
        
        Args:
            serializer: Optional function to serialize each item.
                       If None, assumes items have to_dict() method or are dicts.
        
        Returns:
            Dictionary with data, pagination metadata, and response metadata.
        """
        if serializer:
            data = [serializer(item) for item in self.items]
        elif self.items and hasattr(self.items[0], 'to_dict'):
            data = [item.to_dict() for item in self.items]
        else:
            data = list(self.items)
        
        return {
            "data": data,
            "pagination": {
                "page": self.page,
                "limit": self.limit,
                "total": self.total,
                "pages": self.pages,
                "has_next": self.has_next,
                "has_prev": self.has_prev
            },
            "meta": {
                "timestamp": datetime.utcnow().isoformat() + "Z"
            }
        }


def paginate(
    query: Query,
    page: Optional[int] = None,
    limit: Optional[int] = None,
    max_limit: int = 500,
    default_limit: int = 50
) -> PaginationResult:
    """Paginate a SQLAlchemy query.
    
    Args:
        query: SQLAlchemy query object
        page: Page number (1-indexed). If None, reads from request args.
        limit: Items per page. If None, reads from request args.
        max_limit: Maximum allowed items per page (default: 500)
        default_limit: Default items per page if not specified (default: 50)
    
    Returns:
        PaginationResult object containing paginated items and metadata.
    
    Example:
        >>> from models import Client
        >>> query = Client.query.filter_by(active=True)
        >>> result = paginate(query)
        >>> return jsonify(result.to_dict())
    """
    # Get page and limit from request args if not provided
    if page is None:
        page = request.args.get('page', 1, type=int)
    if limit is None:
        limit = request.args.get('limit', default_limit, type=int)
    
    # Validate and constrain parameters
    page = max(1, page)  # Ensure page is at least 1
    limit = min(max(1, limit), max_limit)  # Constrain limit between 1 and max_limit
    
    # Get total count (before applying offset/limit)
    total = query.count()
    
    # Apply pagination
    offset = (page - 1) * limit
    items = query.offset(offset).limit(limit).all()
    
    return PaginationResult(items, page, limit, total)


def get_sort_params(
    allowed_fields: List[str],
    default_sort: str = 'id',
    default_order: str = 'asc'
) -> tuple[str, str]:
    """Extract and validate sort parameters from request.
    
    Args:
        allowed_fields: List of field names that can be used for sorting
        default_sort: Default sort field if not specified
        default_order: Default sort order ('asc' or 'desc')
    
    Returns:
        Tuple of (sort_field, sort_order)
    
    Example:
        >>> sort_field, sort_order = get_sort_params(['name', 'created_at'])
        >>> query = Client.query.order_by(
        ...     getattr(Client, sort_field).asc() if sort_order == 'asc'
        ...     else getattr(Client, sort_field).desc()
        ... )
    """
    sort = request.args.get('sort', default_sort)
    order = request.args.get('order', default_order).lower()
    
    # Validate sort field
    if sort not in allowed_fields:
        sort = default_sort
    
    # Validate order
    if order not in ('asc', 'desc'):
        order = default_order
    
    return sort, order


def apply_sorting(query: Query, model, sort_field: str, sort_order: str) -> Query:
    """Apply sorting to a query.
    
    Args:
        query: SQLAlchemy query object
        model: SQLAlchemy model class
        sort_field: Field name to sort by
        sort_order: Sort order ('asc' or 'desc')
    
    Returns:
        Query with sorting applied
    """
    if not hasattr(model, sort_field):
        return query
    
    field = getattr(model, sort_field)
    if sort_order == 'desc':
        return query.order_by(field.desc())
    else:
        return query.order_by(field.asc())
