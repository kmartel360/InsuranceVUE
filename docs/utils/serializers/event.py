"""PolicyEvent serialization utilities."""
from typing import Dict, Any
from utils.formatters import format_currency


def event_to_dict(e) -> Dict[str, Any]:
    """
    Serialize PolicyEvent model to dictionary.
    
    Args:
        e: PolicyEvent model instance
        
    Returns:
        Dictionary representation with calculated commissions
        
    Example:
        >>> event = PolicyEvent.query.get(1)
        >>> event_to_dict(event)
        {'id': 1, 'premium': 1000.0, 'commission_amount': 125.0, 'paid_commission': 81.25, ...}
    """
    premium = float(e.premium or 0)
    commission_rate = float(e.commission_rate or 0)
    
    # commission amount (gross) = premium * commission_rate
    try:
        commission_amount = premium * commission_rate
    except Exception:
        commission_amount = 0.0
    
    # paid commission: prefer stored actual_commission, otherwise 65% share
    if e.actual_commission is not None:
        try:
            paid_commission = float(e.actual_commission)
        except Exception:
            paid_commission = float(e.actual_commission or 0)
    else:
        from models import PolicyEvent
        paid_commission = commission_amount * float(PolicyEvent.AGENT_COMMISSION_SHARE)

    # round monetary values to 2 decimal places for JSON consistency
    premium = float(round(premium, 2))
    commission_amount = float(round(commission_amount, 2))
    paid_commission = float(round(paid_commission, 2))

    return {
        "id": e.id,
        "term_id": getattr(e, "term_id", None),
        "original_policy_id": getattr(e, "original_policy_id", None),
        "client_id": (
            getattr(e, "client_id", None)
            if hasattr(e, "client_id")
            else getattr(e, "client_customer_code", None)
        ),
        "client_customer_code": (
            getattr(e, "client_customer_code", None)
            if hasattr(e, "client_customer_code")
            else None
        ),
        "policy_number": e.policy_number,
        "transaction_type": e.transaction_type,
        "start_date": e.start_date.isoformat() if e.start_date else None,
        "expiry_date": e.expiry_date.isoformat() if e.expiry_date else None,
        "premium": premium,
        "premium_formatted": format_currency(premium),
        "commission_rate": commission_rate,
        "commission_amount": commission_amount,
        "commission_amount_formatted": format_currency(commission_amount),
        "paid_commission": paid_commission,
        "paid_commission_formatted": format_currency(paid_commission),
        "actual_commission": (
            float(round(float(e.actual_commission), 2))
            if e.actual_commission is not None
            else None
        ),
        "actual_commission_formatted": (
            format_currency(float(e.actual_commission))
            if e.actual_commission is not None
            else None
        ),
        "statement_month": (
            e.statement_month.isoformat() if e.statement_month and hasattr(e.statement_month, 'isoformat') 
            else e.statement_month if isinstance(e.statement_month, str)
            else None
        ),
        "line_of_business": e.lob.name if e.lob else None,
        "line_of_business_id": e.line_of_business_id,
        "insurance_company_id": getattr(e, "insurance_company_id", None),
        "insurance_company": (
            e.insurance_company_rel.to_dict() if getattr(e, "insurance_company_rel", None)
            else None
        ),
    }
