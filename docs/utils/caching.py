"""
Response caching utilities for Flask endpoints.

Provides decorators and utilities for caching API responses to improve performance.
Uses Flask-Caching with simple in-memory cache backend.

Usage:
    from utils.caching import cache, cached_endpoint
    
    @app.route('/api/settings/lines-of-business')
    @cached_endpoint(timeout=3600)  # Cache for 1 hour
    def get_lines_of_business():
        return jsonify(...)
"""

from functools import wraps
from flask import request, jsonify
from flask_caching import Cache
import hashlib
import json


# Global cache instance (initialized in init_cache)
cache = None


def init_cache(app, config=None):
    """
    Initialize Flask-Caching with the application.
    
    Args:
        app: Flask application instance
        config: Cache configuration dict (optional)
    
    Default config:
        - CACHE_TYPE: 'SimpleCache' (in-memory)
        - CACHE_DEFAULT_TIMEOUT: 300 (5 minutes)
    """
    global cache
    
    if config is None:
        config = {
            'CACHE_TYPE': 'SimpleCache',  # In-memory cache
            'CACHE_DEFAULT_TIMEOUT': 300,
            'CACHE_THRESHOLD': 500,  # Max items in cache
        }
    
    # Allow overriding via environment variables
    import os
    if os.getenv('CACHE_TYPE'):
        config['CACHE_TYPE'] = os.getenv('CACHE_TYPE')
    if os.getenv('CACHE_DEFAULT_TIMEOUT'):
        config['CACHE_DEFAULT_TIMEOUT'] = int(os.getenv('CACHE_DEFAULT_TIMEOUT'))
    
    cache = Cache(app, config=config)
    return cache


def cached_endpoint(timeout=300, query_params=None, make_cache_key=None):
    """
    Decorator to cache endpoint responses.
    
    Args:
        timeout: Cache timeout in seconds (default: 300 = 5 minutes)
        query_params: List of query param names to include in cache key (default: all)
        make_cache_key: Custom function to generate cache key
    
    Example:
        @app.route('/api/settings/lines-of-business')
        @cached_endpoint(timeout=3600)  # Cache for 1 hour
        def get_lines_of_business():
            return jsonify(LineOfBusiness.query.all())
        
        @app.route('/api/clients')
        @cached_endpoint(timeout=60, query_params=['page', 'limit'])
        def get_clients():
            # Cache based on page and limit only
            return jsonify(...)
    """
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            if cache is None:
                # Caching not initialized, call function directly
                return f(*args, **kwargs)
            
            # Generate cache key
            if make_cache_key:
                cache_key = make_cache_key(*args, **kwargs)
            else:
                cache_key = _generate_cache_key(f.__name__, query_params)
            
            # Try to get cached response
            cached_response = cache.get(cache_key)
            if cached_response is not None:
                return cached_response
            
            # Call function and cache result
            response = f(*args, **kwargs)
            cache.set(cache_key, response, timeout=timeout)
            
            return response
        
        return wrapped
    return decorator


def _generate_cache_key(endpoint_name, query_params=None):
    """
    Generate cache key from endpoint name and query parameters.
    
    Args:
        endpoint_name: Name of the endpoint function
        query_params: List of query param names to include (None = all)
    
    Returns:
        Cache key string
    """
    key_parts = [endpoint_name]
    
    # Add query parameters to key
    if query_params is None:
        # Include all query params (sorted for consistency)
        params = dict(sorted(request.args.items()))
    else:
        # Include only specified params
        params = {k: request.args.get(k) for k in query_params if request.args.get(k)}
    
    if params:
        # Create deterministic string from params
        params_str = json.dumps(params, sort_keys=True)
        key_parts.append(hashlib.md5(params_str.encode()).hexdigest())
    
    return ':'.join(key_parts)


def invalidate_cache(key_pattern=None):
    """
    Invalidate cached responses.
    
    Args:
        key_pattern: Pattern to match cache keys (None = clear all)
    
    Example:
        # Clear all cache
        invalidate_cache()
        
        # Clear specific endpoint
        invalidate_cache('get_lines_of_business')
    """
    if cache is None:
        return
    
    if key_pattern is None:
        cache.clear()
    else:
        # Flask-Caching's SimpleCache doesn't support pattern matching
        # For more advanced cache invalidation, use Redis backend
        cache.clear()


def cache_on_model_change(model_names):
    """
    Decorator to invalidate cache when specified models are modified.
    
    Args:
        model_names: List of model class names that trigger cache invalidation
    
    Example:
        @app.route('/api/clients', methods=['POST'])
        @cache_on_model_change(['Client'])
        def create_client():
            # ... create client ...
            # Cache is automatically invalidated after successful response
            return jsonify(...)
    """
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            # Call function
            response = f(*args, **kwargs)
            
            # Invalidate cache if successful (2xx status)
            if hasattr(response, 'status_code') and 200 <= response.status_code < 300:
                invalidate_cache()
            
            return response
        
        return wrapped
    return decorator


# Convenience decorators for common cache durations
def cache_1min(f):
    """Cache for 1 minute"""
    return cached_endpoint(timeout=60)(f)


def cache_5min(f):
    """Cache for 5 minutes"""
    return cached_endpoint(timeout=300)(f)


def cache_30min(f):
    """Cache for 30 minutes"""
    return cached_endpoint(timeout=1800)(f)


def cache_1hour(f):
    """Cache for 1 hour"""
    return cached_endpoint(timeout=3600)(f)


def cache_1day(f):
    """Cache for 24 hours"""
    return cached_endpoint(timeout=86400)(f)


# Memoization decorator for expensive computations
def memoize(timeout=300):
    """
    Memoize function results based on arguments.
    
    Useful for expensive computations that are called multiple times with same args.
    
    Example:
        @memoize(timeout=3600)
        def calculate_commission_totals(year, month):
            # Expensive calculation
            return totals
    """
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            if cache is None:
                return f(*args, **kwargs)
            
            # Create cache key from function name and arguments
            key_parts = [f.__name__]
            if args:
                key_parts.append(str(args))
            if kwargs:
                key_parts.append(json.dumps(kwargs, sort_keys=True))
            
            cache_key = ':'.join(key_parts)
            cache_key_hash = hashlib.md5(cache_key.encode()).hexdigest()
            
            # Try cache
            result = cache.get(cache_key_hash)
            if result is not None:
                return result
            
            # Compute and cache
            result = f(*args, **kwargs)
            cache.set(cache_key_hash, result, timeout=timeout)
            
            return result
        
        return wrapped
    return decorator
