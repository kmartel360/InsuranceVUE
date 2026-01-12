"""
Date parsing and manipulation helpers.

Provides functions for parsing date strings, calculating month windows,
and performing date arithmetic with proper handling of edge cases.
"""
from datetime import date, datetime
from typing import Optional, Tuple


def parse_date(date_str) -> Optional[date]:
    """
    Parse ISO format (YYYY-MM-DD) to date object.
    
    Falls back to various common date formats including:
    - MM/DD/YYYY
    - YYYY-MM (assumes day 1)
    - YYYY/MM/DD
    - DD/MM/YYYY
    
    Also handles pandas.Timestamp or datetime-like objects.
    
    Args:
        date_str: Date string or datetime-like object
        
    Returns:
        date object or None if parsing fails
        
    Examples:
        >>> parse_date("2024-03-15")
        date(2024, 3, 15)
        >>> parse_date("2024-03")
        date(2024, 3, 1)
        >>> parse_date("03/15/2024")
        date(2024, 3, 15)
    """
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        # Try a variety of common formats and timestamp-like objects
        fmts = ["%m/%d/%Y", "%Y-%m", "%Y/%m/%d", "%d/%m/%Y"]
        for f in fmts:
            try:
                dt = datetime.strptime(date_str, f)
                # If format was year-month, set day to 1
                if f == "%Y-%m":
                    return date(dt.year, dt.month, 1)
                return dt.date()
            except Exception:
                continue
        try:
            # handle pandas.Timestamp or datetime-like objects
            if hasattr(date_str, "date"):
                return date_str.date()
        except Exception:
            pass
        return None


def month_window(year: int, month: int) -> Tuple[date, date]:
    """
    Get start and end dates for a given month.
    
    Args:
        year: Year (e.g. 2024)
        month: Month (1-12)
        
    Returns:
        Tuple of (month_start, month_end) where month_end is the first day of next month
        
    Examples:
        >>> month_window(2024, 3)
        (date(2024, 3, 1), date(2024, 4, 1))
        >>> month_window(2024, 12)
        (date(2024, 12, 1), date(2025, 1, 1))
    """
    start = date(year, month, 1)
    if month == 12:
        end = date(year + 1, 1, 1)
    else:
        end = date(year, month + 1, 1)
    return start, end


def add_months(d: date, months: int) -> date:
    """
    Add specified number of months to a date.
    
    Handles leap years and month boundaries correctly.
    If the resulting day doesn't exist in the target month,
    uses the last valid day of that month.
    
    Args:
        d: Starting date
        months: Number of months to add (can be negative)
        
    Returns:
        New date with months added
        
    Examples:
        >>> add_months(date(2024, 1, 31), 1)
        date(2024, 2, 29)  # Leap year
        >>> add_months(date(2024, 3, 31), -1)
        date(2024, 2, 29)
        >>> add_months(date(2024, 1, 15), 12)
        date(2025, 1, 15)
    """
    # Calculate target month and year
    month = d.month - 1 + months
    year = d.year + month // 12
    month = month % 12 + 1
    
    # Handle day overflow (e.g., Jan 31 + 1 month = Feb 28/29)
    # Get last day of target month
    if month == 12:
        next_month_start = date(year + 1, 1, 1)
    else:
        next_month_start = date(year, month + 1, 1)
    
    # Calculate days in target month
    from datetime import timedelta
    last_day = (next_month_start - timedelta(days=1)).day
    
    # Use minimum of original day and last day of target month
    day = min(d.day, last_day)
    
    return date(year, month, day)
