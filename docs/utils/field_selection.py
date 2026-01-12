"""Field selection (sparse fieldsets) decorator for API endpoints."""
from functools import wraps
from flask import request, jsonify
from typing import Any, Dict, List, Set, Callable


def select_fields(allowed_fields: List[str]):
    """Decorator to enable field selection (sparse fieldsets) on API responses.
    
    Args:
        allowed_fields: List of field names that can be requested.
                       Use dot notation for nested fields (e.g., 'policies.terms').
    
    Usage:
        @app.route('/api/clients')
        @select_fields(['id', 'name', 'customer_code', 'email', 'policies.policy_number'])
        def get_clients():
            clients = Client.query.all()
            return jsonify([c.to_dict() for c in clients])
    
    Query Parameters:
        fields: Comma-separated list of field names to include in response.
                Example: ?fields=id,name,email
        
    Example Requests:
        GET /api/clients?fields=id,name,customer_code
        GET /api/clients?fields=id,name,policies.policy_number,policies.premium
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Get original response
            response = func(*args, **kwargs)
            
            # Check if fields parameter is present
            fields_param = request.args.get('fields')
            if not fields_param:
                return response
            
            # Parse requested fields
            requested_fields = set(f.strip() for f in fields_param.split(','))
            
            # Validate requested fields
            invalid_fields = requested_fields - set(allowed_fields)
            if invalid_fields:
                return jsonify({
                    "error": "Invalid field names",
                    "invalid_fields": list(invalid_fields),
                    "allowed_fields": allowed_fields
                }), 400
            
            # Process response
            if hasattr(response, 'get_json'):
                data = response.get_json()
            else:
                data = response
            
            # Apply field filtering
            filtered_data = _filter_fields(data, requested_fields)
            
            return jsonify(filtered_data)
        
        return wrapper
    return decorator


def _filter_fields(data: Any, requested_fields: Set[str]) -> Any:
    """Recursively filter data to include only requested fields.
    
    Args:
        data: Data to filter (can be dict, list, or primitive)
        requested_fields: Set of field names to include
    
    Returns:
        Filtered data with only requested fields
    """
    if isinstance(data, dict):
        # Handle paginated response format
        if 'data' in data and 'pagination' in data:
            return {
                'data': _filter_fields(data['data'], requested_fields),
                'pagination': data['pagination'],
                'meta': data.get('meta', {})
            }
        
        # Filter dict fields
        filtered = {}
        for key, value in data.items():
            # Check if this field is requested (top-level)
            if key in requested_fields:
                filtered[key] = value
            # Check if any nested field is requested
            elif any(f.startswith(f"{key}.") for f in requested_fields):
                # Get nested field names
                nested_fields = set(
                    f[len(key)+1:] for f in requested_fields if f.startswith(f"{key}.")
                )
                filtered[key] = _filter_fields(value, nested_fields)
        
        return filtered
    
    elif isinstance(data, list):
        # Filter each item in list
        return [_filter_fields(item, requested_fields) for item in data]
    
    else:
        # Return primitive values as-is
        return data


def parse_fields(fields_param: str, allowed_fields: List[str]) -> tuple[Set[str], List[str]]:
    """Parse and validate fields parameter.
    
    Args:
        fields_param: Comma-separated field names from query parameter
        allowed_fields: List of allowed field names
    
    Returns:
        Tuple of (valid_fields, invalid_fields)
    """
    if not fields_param:
        return set(), []
    
    requested_fields = set(f.strip() for f in fields_param.split(','))
    allowed_set = set(allowed_fields)
    
    valid_fields = requested_fields & allowed_set
    invalid_fields = list(requested_fields - allowed_set)
    
    return valid_fields, invalid_fields
