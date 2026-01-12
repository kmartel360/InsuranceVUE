"""Commission calculation and LOB resolution business logic."""
import re
from decimal import Decimal


def calculate_paid_commission(event, share=None) -> Decimal:
    """
    Calculate agent's paid commission for a policy event.
    
    Args:
        event: PolicyEvent instance
        share: Commission share (defaults to PolicyEvent.AGENT_COMMISSION_SHARE)
        
    Returns:
        Agent's commission amount (Decimal)
        
    Example:
        >>> event = PolicyEvent(premium=1000, commission_rate=0.125)
        >>> calculate_paid_commission(event)
        Decimal('81.25')
    """
    if share is None:
        from models import PolicyEvent
        share = float(PolicyEvent.AGENT_COMMISSION_SHARE)
    
    # Use actual_commission if available (override from PDF import)
    if hasattr(event, 'actual_commission') and event.actual_commission is not None:
        return Decimal(str(event.actual_commission))
    
    # Calculate: premium × commission_rate × share
    premium = event.premium or 0
    commission_rate = event.commission_rate or 0
    commission_amount = premium * commission_rate
    paid = commission_amount * Decimal(str(share))
    
    return Decimal(str(round(paid, 2)))


def resolve_line_of_business(raw_value: str):
    """
    Resolve line of business string to database entity.
    
    Uses fuzzy matching with aliases and commission rate heuristics
    to find the best matching LineOfBusiness from the database.
    
    Args:
        raw_value: Line of business string (e.g., "Auto", "HOME", "12.5% Commercial")
        
    Returns:
        LineOfBusiness instance or None if no match found
        
    Examples:
        >>> resolve_line_of_business("AUTO")
        <LineOfBusiness: Automobile>
        >>> resolve_line_of_business("home owner")
        <LineOfBusiness: Home>
        >>> resolve_line_of_business("12.5% commercial")
        <LineOfBusiness: Commercial>
    """
    if not raw_value:
        return None
    
    rv = str(raw_value).strip().upper()
    
    try:
        from models import LineOfBusiness
        
        lobs = LineOfBusiness.query.all()
        
        # 1) Check configured raw_lobs aliases (exact match)
        for lob in lobs:
            if getattr(lob, "raw_lobs", None):
                aliases = [
                    a.strip().upper()
                    for a in (lob.raw_lobs or "").split(",")
                    if a.strip()
                ]
                if rv in aliases:
                    return lob

        # 2) Exact name match
        for lob in lobs:
            if lob.name and rv == lob.name.strip().upper():
                return lob

        # 3) Percent-aware commercial matching
        # If incoming raw contains a percent (e.g., '12.5% commercial' or '12.5 COMMERCIAL'),
        # parse the number and try to find a LOB whose commission_rate matches within a tolerance.
        m = re.search(r"(\d+(?:\.\d+)?)", rv)
        contains_comm = (
            "COMM" in rv or "CGL" in rv or "CPROP" in rv or "COMMERCIAL" in rv
        )
        if m and contains_comm:
            try:
                num = float(m.group(1))
                # if the numeric value looks like a whole percent (e.g., 12.5), convert to fraction
                parsed_frac = num if num <= 1 else (num / 100.0)
            except Exception:
                parsed_frac = None

            if parsed_frac is not None:
                # prefer LOBs that look like commercial types (name contains 'COMM')
                candidates = [
                    lob
                    for lob in lobs
                    if (lob.name and "COMM" in (lob.name or "").upper())
                ]
                if not candidates:
                    candidates = lobs
                best = None
                best_diff = None
                for lob in candidates:
                    try:
                        rate = float(lob.commission_rate or 0)
                    except Exception:
                        rate = 0.0
                    diff = abs(rate - parsed_frac)
                    if best is None or diff < best_diff:
                        best = lob
                        best_diff = diff
                # tolerate up to 1 percentage point (0.01) difference
                if best is not None and best_diff is not None and best_diff <= 0.01:
                    return best

        # 4) Fallback: substring matching
        for lob in lobs:
            name_up = (lob.name or "").upper()
            if rv in name_up:
                return lob

    except Exception:
        pass
    
    return None
