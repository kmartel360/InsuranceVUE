"""
Advanced filtering utilities for API endpoints.

Supports a wide range of filter operators:
- Comparison: _eq, _ne, _gt, _gte, _lt, _lte
- Range: _between, _in, _notin
- String: _contains, _startswith, _endswith, _icontains
- Null checks: _isnull
"""

from sqlalchemy import and_, or_, not_
from flask import request
import re


class FilterBuilder:
    """
    Build SQLAlchemy filter expressions from query parameters.
    
    Example usage:
        filter_builder = FilterBuilder(Client)
        filters = filter_builder.build_filters(request.args)
        query = Client.query.filter(*filters)
    """
    
    # Mapping of filter operators to SQLAlchemy methods
    OPERATORS = {
        'eq': lambda col, val: col == val,
        'ne': lambda col, val: col != val,
        'gt': lambda col, val: col > val,
        'gte': lambda col, val: col >= val,
        'lt': lambda col, val: col < val,
        'lte': lambda col, val: col <= val,
        'between': lambda col, val: col.between(*val) if isinstance(val, (list, tuple)) and len(val) == 2 else None,
        'in': lambda col, val: col.in_(val) if isinstance(val, (list, tuple)) else None,
        'notin': lambda col, val: col.notin_(val) if isinstance(val, (list, tuple)) else None,
        'contains': lambda col, val: col.contains(val),
        'icontains': lambda col, val: col.ilike(f'%{val}%'),
        'startswith': lambda col, val: col.startswith(val),
        'endswith': lambda col, val: col.endswith(val),
        'istartswith': lambda col, val: col.ilike(f'{val}%'),
        'iendswith': lambda col, val: col.ilike(f'%{val}'),
        'isnull': lambda col, val: col.is_(None) if _parse_bool(val) else col.isnot(None),
    }
    
    def __init__(self, model_class, allowed_fields=None):
        """
        Initialize filter builder.
        
        Args:
            model_class: SQLAlchemy model class to filter
            allowed_fields: List of field names that can be filtered (None = allow all)
        """
        self.model_class = model_class
        self.allowed_fields = allowed_fields
    
    def build_filters(self, query_params=None, filter_dict=None):
        """
        Build filter expressions from query parameters or filter dictionary.
        
        Args:
            query_params: Flask request.args (ImmutableMultiDict)
            filter_dict: Dictionary of filters (alternative to query_params)
        
        Returns:
            List of SQLAlchemy filter expressions
        """
        if query_params is None and filter_dict is None:
            query_params = request.args
        
        filters = []
        
        if query_params:
            # Parse query parameters like ?filter[premium_gte]=5000
            for key, value in query_params.items():
                if key.startswith('filter[') and key.endswith(']'):
                    filter_expr = self._parse_filter_param(key, value)
                    if filter_expr is not None:
                        filters.append(filter_expr)
        
        if filter_dict:
            # Parse dictionary like {'premium_gte': 5000, 'province': 'ON'}
            for key, value in filter_dict.items():
                filter_expr = self._parse_filter_key(key, value)
                if filter_expr is not None:
                    filters.append(filter_expr)
        
        return filters
    
    def _parse_filter_param(self, param_key, value):
        """Parse a single filter parameter like filter[premium_gte]=5000"""
        # Extract field name from filter[field_operator]
        match = re.match(r'filter\[(.+)\]', param_key)
        if not match:
            return None
        
        filter_key = match.group(1)
        return self._parse_filter_key(filter_key, value)
    
    def _parse_filter_key(self, filter_key, value):
        """
        Parse a filter key like 'premium_gte' or 'province' into SQLAlchemy expression.
        
        Args:
            filter_key: Field name with optional operator suffix (e.g., 'premium_gte')
            value: Filter value
        
        Returns:
            SQLAlchemy filter expression or None if invalid
        """
        # Check for operator suffix (e.g., _gte, _contains)
        field_name, operator = self._extract_operator(filter_key)
        
        # Validate field is allowed
        if self.allowed_fields and field_name not in self.allowed_fields:
            return None
        
        # Get model column
        if not hasattr(self.model_class, field_name):
            return None
        
        column = getattr(self.model_class, field_name)
        
        # Parse value based on operator
        parsed_value = self._parse_value(value, operator)
        if parsed_value is None and operator not in ('isnull',):
            return None
        
        # Build filter expression
        operator_func = self.OPERATORS.get(operator)
        if not operator_func:
            return None
        
        try:
            return operator_func(column, parsed_value)
        except Exception:
            return None
    
    def _extract_operator(self, filter_key):
        """
        Extract field name and operator from filter key.
        
        Examples:
            'premium_gte' -> ('premium', 'gte')
            'province' -> ('province', 'eq')
            'name_contains' -> ('name', 'contains')
        """
        # Try to find operator suffix
        for op in self.OPERATORS.keys():
            suffix = f'_{op}'
            if filter_key.endswith(suffix):
                field_name = filter_key[:-len(suffix)]
                return field_name, op
        
        # No operator suffix, default to equals
        return filter_key, 'eq'
    
    def _parse_value(self, value, operator):
        """
        Parse filter value based on operator type.
        
        Handles:
        - Boolean strings ('true', 'false', '1', '0')
        - Comma-separated lists for 'in', 'between', etc.
        - Numeric values
        """
        if operator in ('in', 'notin', 'between'):
            # Parse comma-separated list
            if isinstance(value, str):
                parts = [v.strip() for v in value.split(',')]
                return [_parse_scalar(v) for v in parts]
            return value
        
        if operator == 'isnull':
            return _parse_bool(value)
        
        # Parse as scalar value
        return _parse_scalar(value)


def _parse_scalar(value):
    """Parse a single value (try int, float, bool, then string)"""
    if isinstance(value, str):
        # Try boolean
        if value.lower() in ('true', 'false', '1', '0', 'yes', 'no'):
            return _parse_bool(value)
        
        # Try integer
        try:
            return int(value)
        except ValueError:
            pass
        
        # Try float
        try:
            return float(value)
        except ValueError:
            pass
        
        # Keep as string
        return value
    
    return value


def _parse_bool(value):
    """Parse boolean value from string"""
    if isinstance(value, bool):
        return value
    
    if isinstance(value, str):
        return value.lower() in ('true', '1', 'yes', 'on')
    
    return bool(value)


def apply_filters(query, model_class, allowed_fields=None):
    """
    Convenience function to apply filters from request.args to a query.
    
    Example:
        query = Client.query
        query = apply_filters(query, Client, allowed_fields=['name', 'customer_code', 'active'])
    """
    filter_builder = FilterBuilder(model_class, allowed_fields=allowed_fields)
    filters = filter_builder.build_filters()
    
    if filters:
        query = query.filter(and_(*filters))
    
    return query
