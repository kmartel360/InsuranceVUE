"""Date formatting utilities."""
from datetime import date
from typing import Optional


def format_date(d: Optional[date], fmt: str = "%Y-%m-%d") -> Optional[str]:
    """
    Format date object as string.
    
    Args:
        d: Date object or None
        fmt: strftime format string (default: YYYY-MM-DD)
        
    Returns:
        Formatted date string or None if input is None
        
    Examples:
        >>> format_date(date(2024, 3, 15))
        '2024-03-15'
        >>> format_date(date(2024, 3, 15), "%m/%d/%Y")
        '03/15/2024'
        >>> format_date(None)
        None
    """
    try:
        if not d:
            return None
        return d.strftime(fmt)
    except Exception:
        try:
            return str(d)
        except Exception:
            return None
