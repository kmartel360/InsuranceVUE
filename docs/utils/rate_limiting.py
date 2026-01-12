"""
Utility for applying rate limiting to blueprint routes.
Provides decorators for common rate limit patterns.
"""

from functools import wraps
from flask import current_app, jsonify


def rate_limit(limit_string):
    """
    Decorator to apply rate limiting to a route.
    
    Args:
        limit_string: Rate limit format (e.g., "5 per minute", "100 per hour")
    
    Example:
        @rate_limit("5 per minute")
        def login():
            ...
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            limiter = getattr(current_app, 'limiter', None)
            if limiter:
                # Apply rate limit
                try:
                    limiter.limit(limit_string)(f)(*args, **kwargs)
                except Exception as e:
                    # If rate limit exceeded
                    if "exceeded" in str(e).lower():
                        return jsonify({
                            "message": "rate_limit_exceeded",
                            "error": "Too many requests. Please try again later."
                        }), 429
                    raise
            return f(*args, **kwargs)
        return decorated_function
    return decorator


# Common rate limit decorators
def login_rate_limit(f):
    """5 attempts per minute"""
    return rate_limit("5 per minute")(f)


def password_reset_rate_limit(f):
    """3 attempts per hour"""
    return rate_limit("3 per hour")(f)


def api_rate_limit(f):
    """100 requests per minute"""
    return rate_limit("100 per minute")(f)
