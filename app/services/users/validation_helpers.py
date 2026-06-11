"""
Validation Helpers for Commission System

Provides validation functions for:
- Commission structure percentages
- Date ranges
- Commission rates
- Transaction types
- User permissions
"""
from decimal import Decimal
from datetime import date
from typing import List, Optional, Dict, Any


class ValidationError(Exception):
    """Custom exception for validation errors"""
    pass


def validate_commission_percentages(
    brokerage: Decimal,
    branch: Decimal,
    user: Decimal,
    tolerance: Decimal = Decimal('0.01')
) -> None:
    """
    Validate that commission percentages sum to 100%
    
    Args:
        brokerage: Brokerage percentage (0-100)
        branch: Branch percentage (0-100)
        user: User/agent percentage (0-100)
        tolerance: Acceptable deviation from 100% (default 0.01%)
        
    Raises:
        ValidationError: If percentages don't sum to 100% or are negative
    """
    # Check for negative values
    if brokerage < 0 or branch < 0 or user < 0:
        raise ValidationError(
            f"Commission percentages cannot be negative: "
            f"brokerage={brokerage}, branch={branch}, user={user}"
        )
    
    # Check if sum equals 100% (with tolerance)
    total = brokerage + branch + user
    expected = Decimal('100.00')
    
    if abs(total - expected) > tolerance:
        raise ValidationError(
            f"Commission percentages must sum to 100% (got {total}%): "
            f"brokerage={brokerage}%, branch={branch}%, user={user}%"
        )


def validate_commission_rate(rate: Decimal) -> None:
    """
    Validate commission rate is within acceptable range.

    The upper bound is read from ``commissions.max_rate_percent`` in SystemSettings
    (default 100, stored as a percentage integer). The rate argument is a decimal
    fraction (0.0–1.0), so a setting of 100 maps to a max of 1.0.

    Args:
        rate: Commission rate (0.0 to 1.0, e.g., 0.125 for 12.5%)

    Raises:
        ValidationError: If rate is outside the allowed range
    """
    try:
        from app.utils.settings_service import SettingsService
        max_pct = int(SettingsService.get('commissions.max_rate_percent', default=100))
    except Exception:
        max_pct = 100

    max_rate = Decimal(max_pct) / 100
    if rate < 0 or rate > max_rate:
        raise ValidationError(
            f"Commission rate must be between 0 and {max_rate} (0% to {max_pct}%), got {rate}"
        )


def validate_date_range(
    start_date: date,
    end_date: Optional[date],
    allow_open_ended: bool = True
) -> None:
    """
    Validate date range is logical
    
    Args:
        start_date: Start/effective date
        end_date: End date (can be None for open-ended)
        allow_open_ended: Whether to allow None end_date
        
    Raises:
        ValidationError: If date range is invalid
    """
    if not allow_open_ended and end_date is None:
        raise ValidationError("End date is required (open-ended ranges not allowed)")
    
    if end_date and end_date < start_date:
        raise ValidationError(
            f"End date ({end_date}) cannot be before start date ({start_date})"
        )


def validate_transaction_types(
    transaction_types: str,
    allowed_types: Optional[List[str]] = None
) -> None:
    """
    Validate transaction types CSV string
    
    Args:
        transaction_types: CSV string of transaction types (e.g., "NBS,RWL")
        allowed_types: Optional list of allowed transaction types
        
    Raises:
        ValidationError: If transaction types are invalid
    """
    if not transaction_types or not transaction_types.strip():
        raise ValidationError("Transaction types cannot be empty")
    
    # Parse CSV
    types = [t.strip() for t in transaction_types.split(',')]
    
    # Check for empty values
    if any(not t for t in types):
        raise ValidationError(
            f"Transaction types contain empty values: {transaction_types}"
        )
    
    # Check against allowed list if provided
    if allowed_types:
        invalid = [t for t in types if t not in allowed_types]
        if invalid:
            raise ValidationError(
                f"Invalid transaction types: {', '.join(invalid)}. "
                f"Allowed types: {', '.join(allowed_types)}"
            )


def validate_user_level(user_level: str) -> None:
    """
    Validate user level is recognized
    
    Args:
        user_level: User level string (agent, branch_manager, corporate, etc.)
        
    Raises:
        ValidationError: If user level is not recognized
    """
    allowed_levels = ['agent', 'branch_manager', 'corporate', 'admin']
    
    if user_level not in allowed_levels:
        raise ValidationError(
            f"Invalid user level: {user_level}. "
            f"Allowed levels: {', '.join(allowed_levels)}"
        )


def validate_premium_amount(premium: Decimal) -> None:
    """
    Validate premium amount is positive
    
    Args:
        premium: Premium amount
        
    Raises:
        ValidationError: If premium is negative or zero
    """
    if premium <= 0:
        raise ValidationError(f"Premium must be positive (got {premium})")


def validate_priority(priority: int) -> None:
    """
    Validate priority value is reasonable
    
    Args:
        priority: Priority level (typically 1-10)
        
    Raises:
        ValidationError: If priority is outside reasonable range
    """
    if priority < 1 or priority > 100:
        raise ValidationError(
            f"Priority must be between 1 and 100 (got {priority})"
        )


def validate_office_code(office_code: str) -> None:
    """
    Validate office/branch code format
    
    Args:
        office_code: Office code string (e.g., "MAIN", "TOR01")
        
    Raises:
        ValidationError: If office code format is invalid
    """
    if not office_code or not office_code.strip():
        raise ValidationError("Office code cannot be empty")
    
    # Check length (typically 2-10 characters)
    if len(office_code) < 2 or len(office_code) > 10:
        raise ValidationError(
            f"Office code must be 2-10 characters (got {len(office_code)})"
        )
    
    # Check for alphanumeric only
    if not office_code.replace('_', '').replace('-', '').isalnum():
        raise ValidationError(
            f"Office code can only contain letters, numbers, hyphens, and underscores: {office_code}"
        )


def validate_percentage_range(
    percentage: Decimal,
    min_value: Decimal = Decimal('0'),
    max_value: Decimal = Decimal('100')
) -> None:
    """
    Validate percentage is within specified range
    
    Args:
        percentage: Percentage value (0-100 scale)
        min_value: Minimum allowed percentage
        max_value: Maximum allowed percentage
        
    Raises:
        ValidationError: If percentage is outside range
    """
    if percentage < min_value or percentage > max_value:
        raise ValidationError(
            f"Percentage must be between {min_value}% and {max_value}% (got {percentage}%)"
        )


def validate_structure_applicability(
    structure_dict: Dict[str, Any],
    transaction_type: str,
    check_date: date
) -> bool:
    """
    Validate if a commission structure applies to given criteria
    
    Args:
        structure_dict: Dictionary with structure fields
        transaction_type: Transaction type to check
        check_date: Date to check applicability
        
    Returns:
        True if structure applies, False otherwise
    """
    # Check transaction types (if specified)
    if 'transaction_types' in structure_dict and structure_dict['transaction_types']:
        types = [t.strip() for t in structure_dict['transaction_types'].split(',')]
        if transaction_type not in types:
            return False
    
    # Check effective date
    if 'effective_date' in structure_dict and structure_dict['effective_date']:
        if check_date < structure_dict['effective_date']:
            return False
    
    # Check end date
    if 'end_date' in structure_dict and structure_dict['end_date']:
        if check_date > structure_dict['end_date']:
            return False
    
    # Check is_active flag
    if 'is_active' in structure_dict:
        if not structure_dict['is_active']:
            return False
    
    return True


def format_percentage(decimal_value: Decimal, precision: int = 2) -> str:
    """
    Format decimal as percentage string
    
    Args:
        decimal_value: Decimal value (0-100 scale)
        precision: Number of decimal places
        
    Returns:
        Formatted percentage string (e.g., "12.50%")
    """
    return f"{decimal_value:.{precision}f}%"


def format_currency(decimal_value: Decimal, currency_symbol: str = "$") -> str:
    """
    Format decimal as currency string
    
    Args:
        decimal_value: Decimal amount
        currency_symbol: Currency symbol to prepend
        
    Returns:
        Formatted currency string (e.g., "$1,234.56")
    """
    return f"{currency_symbol}{decimal_value:,.2f}"


def parse_percentage(percentage_str: str) -> Decimal:
    """
    Parse percentage string to Decimal
    
    Args:
        percentage_str: Percentage string (e.g., "12.5%" or "12.5")
        
    Returns:
        Decimal value on 0-100 scale
        
    Raises:
        ValidationError: If string cannot be parsed
    """
    try:
        # Remove % sign if present
        clean_str = percentage_str.strip().rstrip('%')
        return Decimal(clean_str)
    except Exception as e:
        raise ValidationError(
            f"Cannot parse percentage string '{percentage_str}': {str(e)}"
        )


def parse_currency(currency_str: str) -> Decimal:
    """
    Parse currency string to Decimal
    
    Args:
        currency_str: Currency string (e.g., "$1,234.56" or "1234.56")
        
    Returns:
        Decimal value
        
    Raises:
        ValidationError: If string cannot be parsed
    """
    try:
        # Remove currency symbols and commas
        clean_str = currency_str.strip().lstrip('$').replace(',', '')
        return Decimal(clean_str)
    except Exception as e:
        raise ValidationError(
            f"Cannot parse currency string '{currency_str}': {str(e)}"
        )
