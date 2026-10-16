"""Advanced filtering utilities for API endpoints."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from flask import request
from sqlalchemy import and_, or_


class QueryFilter:
    """Advanced query filtering with operator support."""
    
    # Supported operators
    OPERATORS = {
        'eq': lambda field, value: field == value,
        'ne': lambda field, value: field != value,
        'gt': lambda field, value: field > value,
        'gte': lambda field, value: field >= value,
        'lt': lambda field, value: field < value,
        'lte': lambda field, value: field <= value,
        'contains': lambda field, value: field.contains(value),
        'icontains': lambda field, value: field.ilike(f'%{value}%'),
        'startswith': lambda field, value: field.startswith(value),
        'endswith': lambda field, value: field.endswith(value),
        'istartswith': lambda field, value: field.ilike(f'{value}%'),
        'iendswith': lambda field, value: field.ilike(f'%{value}'),
        'in': lambda field, value: field.in_(value if isinstance(value, list) else [value]),
        'notin': lambda field, value: ~field.in_(value if isinstance(value, list) else [value]),
        'isnull': lambda field, value: field.is_(None) if value else field.isnot(None),
    }
    
    def __init__(self, model, allowed_fields=None):
        """
        Initialize QueryFilter.
        
        Args:
            model: SQLAlchemy model class
            allowed_fields: List of allowed field names for filtering
        """
        self.model = model
        self.allowed_fields = allowed_fields or []
        
    def parse_filters(self, filter_params=None):
        """
        Parse filter parameters from request args.
        
        Format: filter[field_operator]=value
        Examples:
            filter[name_contains]=John
            filter[active_eq]=true
            filter[created_at_gte]=2024-01-01
            
        Args:
            filter_params: Dict of filter parameters (defaults to request.args)
            
        Returns:
            List of SQLAlchemy filter expressions
        """
        if filter_params is None:
            filter_params = request.args
            
        filters = []
        
        for key, value in filter_params.items():
            if not key.startswith('filter[') or not key.endswith(']'):
                continue
                
            # Extract field and operator
            filter_str = key[7:-1]  # Remove 'filter[' and ']'
            
            # Split by last underscore to get field and operator
            parts = filter_str.rsplit('_', 1)
            if len(parts) == 2:
                field_name, operator = parts
            else:
                field_name = parts[0]
                operator = 'eq'  # Default operator
                
            # Validate field (silently skip invalid fields)
            if self.allowed_fields and field_name not in self.allowed_fields:
                continue
                
            if not hasattr(self.model, field_name):
                continue
                
            # Validate operator (silently skip invalid operators)
            if operator not in self.OPERATORS:
                continue
                
            # Get the model field
            field = getattr(self.model, field_name)
            
            # Convert value to appropriate type
            converted_value = self._convert_value(value, field)
            
            # Apply operator
            try:
                filter_expr = self.OPERATORS[operator](field, converted_value)
                filters.append(filter_expr)
            except Exception:
                # Silently skip filters that fail to apply
                continue
                
        return filters
    
    def _convert_value(self, value, field=None):
        """Convert string value to appropriate Python type."""
        if value is None:
            return None
            
        # Handle boolean values
        if value.lower() in ('true', '1', 'yes'):
            return True
        if value.lower() in ('false', '0', 'no'):
            return False
            
        # Handle None/null values
        if value.lower() in ('null', 'none'):
            return None
            
        # Handle comma-separated lists for 'in' operator
        if ',' in value:
            return [self._coerce_scalar(v.strip(), field) for v in value.split(',')]
            
        return self._coerce_scalar(value, field)

    def _coerce_scalar(self, value, field):
        """
        Coerce a single string value to the column's Python type (date/int/float) when known.
        Without this, the DB driver binds plain strings as VARCHAR, which Postgres (via psycopg3)
        won't implicitly compare against date/numeric columns (date < character varying errors).
        """
        python_type = None
        if field is not None:
            try:
                python_type = field.type.python_type
            except (AttributeError, NotImplementedError):
                python_type = None

        if python_type in (date, datetime):
            try:
                parsed = datetime.fromisoformat(value)
            except ValueError:
                return value
            return parsed if python_type is datetime else parsed.date()

        if python_type is int:
            try:
                return int(value)
            except ValueError:
                return value

        if python_type is float:
            try:
                return float(value)
            except ValueError:
                return value

        if python_type is Decimal:
            try:
                return Decimal(value)
            except InvalidOperation:
                return value

        return value


def apply_filters(query, model, allowed_fields=None):
    """
    Apply filters from request args to a query.
    
    Args:
        query: SQLAlchemy query object
        model: SQLAlchemy model class
        allowed_fields: List of allowed field names
        
    Returns:
        Query with filters applied
    """
    filter_obj = QueryFilter(model, allowed_fields)
    filters = filter_obj.parse_filters()
    
    if filters:
        query = query.filter(and_(*filters))
        
    return query
