"""Currency formatting utilities."""
from decimal import Decimal
from typing import Union


def format_currency(amount: Union[Decimal, float, int, None]) -> str:
    """
    Format amount as currency string.
    
    Args:
        amount: Amount to format (Decimal, float, int, or None)
        
    Returns:
        Formatted string (e.g., "$1,234.56")
        
    Examples:
        >>> format_currency(1234.56)
        '$1,234.56'
        >>> format_currency(None)
        '$0.00'
        >>> format_currency(Decimal("999.99"))
        '$999.99'
    """
    try:
        return f"${amount:,.2f}"
    except Exception:
        try:
            return "${:.2f}".format(float(amount or 0))
        except Exception:
            return "$0.00"
