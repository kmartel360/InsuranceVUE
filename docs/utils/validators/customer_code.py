"""Customer code validation."""
import re


def is_valid_customer_code(code: str) -> bool:
    """
    Validate customer_code format: expect a 6-digit numeric string.
    
    Args:
        code: Customer code string to validate
        
    Returns:
        True if valid (6 digits), False otherwise
        
    Examples:
        >>> is_valid_customer_code("123456")
        True
        >>> is_valid_customer_code("12345")
        False
        >>> is_valid_customer_code("abcdef")
        False
        >>> is_valid_customer_code(None)
        False
    """
    try:
        if not code or not isinstance(code, str):
            return False
        return bool(re.match(r"^\d{6}$", code.strip()))
    except Exception:
        return False
