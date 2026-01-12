"""Term serialization utilities."""
from typing import Dict, Any
from utils.formatters import format_currency


def term_to_dict(t, include_events: bool = False) -> Dict[str, Any]:
    """
    Serialize Term model to dictionary.
    
    Args:
        t: Term model instance
        include_events: Whether to include nested policy events (default: False)
        
    Returns:
        Dictionary representation with calculated commissions
        
    Example:
        >>> term = Term.query.get(1)
        >>> term_to_dict(term, include_events=True)
        {'id': 1, 'policy_number': 'ABC123', 'events': [...], ...}
    """
    data = {
        "id": t.id,
        "client_id": (
            getattr(t, "client_id", None)
            if hasattr(t, "client_id")
            else getattr(t, "client_customer_code", None)
        ),
        "client_customer_code": (
            getattr(t, "client_customer_code", None)
            if hasattr(t, "client_customer_code")
            else None
        ),
        "policy_number": t.policy_number,
        "line_of_business": t.lob.name if t.lob else None,
        "line_of_business_id": t.line_of_business_id,
        "start_date": t.start_date.isoformat() if t.start_date else None,
        "expiry_date": t.expiry_date.isoformat() if t.expiry_date else None,
        "is_renewal": bool(t.is_renewal),
        "premium": (
            float(round(float(t.premium or 0), 2))
            if t.premium is not None
            else None
        ),
        "commission_rate": (
            float(t.commission_rate or 0) if t.commission_rate is not None else None
        ),
        "statement_month": (
            t.statement_month.isoformat() if t.statement_month else None
        ),
        "insurance_company_id": getattr(t, "insurance_company_id", None),
        "insurance_company": (
            t.insurance_company_rel.to_dict() if getattr(t, "insurance_company_rel", None)
            else None
        ),
        "has_commercial_coverage": getattr(t, "has_commercial_coverage", False) if hasattr(t, "has_commercial_coverage") else False,
    }

    # Always surface core model fields that callers expect
    try:
        data["is_active"] = bool(getattr(t, "is_active", getattr(t, "active", True)))
    except Exception:
        data["is_active"] = True
    try:
        data["latest_premium"] = float(round(float(t.latest_premium), 2)) if getattr(t, "latest_premium", None) is not None else data.get("premium")
    except Exception:
        data["latest_premium"] = data.get("premium")
    try:
        data["actual_commission"] = float(round(float(t.actual_commission), 2)) if getattr(t, "actual_commission", None) is not None else None
    except Exception:
        data["actual_commission"] = None
    
    if include_events:
        # Import here to avoid circular imports
        from .event import event_to_dict
        try:
            from models import PolicyEvent, CommercialCoverage
            
            events = (
                PolicyEvent.query.filter_by(term_id=t.id)
                .order_by(
                    PolicyEvent.start_date.asc().nullslast(), PolicyEvent.id.asc()
                )
                .all()
            )
            ev_list = [event_to_dict(e) for e in events]
            data["events"] = ev_list
            
            # compute term-level totals from events when present
            term_commission = 0.0
            term_paid = 0.0
            term_premium = 0.0
            for ev in ev_list:
                try:
                    term_premium += float(ev.get("premium", 0) or 0)
                except Exception:
                    pass
                try:
                    term_commission += float(ev.get("commission_amount", 0) or 0)
                except Exception:
                    pass
                try:
                    term_paid += float(ev.get("paid_commission", 0) or 0)
                except Exception:
                    pass
            
            data["commission_amount"] = float(round(term_commission, 2))
            data["commission_amount_formatted"] = format_currency(
                float(round(term_commission, 2))
            )
            
            # If a term-level actual_commission override exists, prefer it over event aggregation
            if getattr(t, "actual_commission", None) is not None:
                try:
                    paid_override = float(round(float(t.actual_commission), 2))
                except Exception:
                    paid_override = float(round(term_paid, 2))
                data["paid_commission"] = paid_override
                data["paid_commission_formatted"] = format_currency(paid_override)
                data["actual_commission"] = float(round(float(t.actual_commission), 2))
                data["actual_commission_formatted"] = format_currency(
                    float(t.actual_commission)
                )
            else:
                data["paid_commission"] = float(round(term_paid, 2))
                data["paid_commission_formatted"] = format_currency(
                    float(round(term_paid, 2))
                )
            
            # include summary premium if available
            data["premium"] = (
                float(round(term_premium, 2))
                if term_premium > 0
                else data.get("premium")
            )
            if term_premium > 0:
                data["premium_formatted"] = format_currency(
                    float(round(term_premium, 2))
                )
            
            # Include commercial coverage data for this term when present
            try:
                cov = CommercialCoverage.query.filter_by(term_id=t.id).first()
                data["commercial_coverage"] = cov.to_dict() if cov else None
            except Exception:
                data["commercial_coverage"] = None
        except Exception:
            data["events"] = []
    else:
        # no events requested: compute commission from term-level premium and rate
        from models import PolicyEvent
        try:
            premium_val = float(t.premium or 0)
            commission_rate_val = float(t.commission_rate or 0)
            commission_amount = premium_val * commission_rate_val
            paid_commission = commission_amount * float(PolicyEvent.AGENT_COMMISSION_SHARE)
        except Exception:
            commission_amount = 0.0
            paid_commission = 0.0
        
        data["commission_amount"] = float(round(commission_amount, 2))
        data["commission_amount_formatted"] = format_currency(
            float(round(commission_amount, 2))
        )
        
        # Prefer a term-level actual_commission override if present
        if getattr(t, "actual_commission", None) is not None:
            try:
                paid_override = float(round(float(t.actual_commission), 2))
            except Exception:
                paid_override = float(round(paid_commission, 2))
            data["paid_commission"] = paid_override
            data["paid_commission_formatted"] = format_currency(paid_override)
            data["actual_commission"] = float(round(float(t.actual_commission), 2))
            data["actual_commission_formatted"] = format_currency(
                float(t.actual_commission)
            )
        else:
            data["paid_commission"] = float(round(paid_commission, 2))
            data["paid_commission_formatted"] = format_currency(
                float(round(paid_commission, 2))
            )

        # Add latest_commission: prefer explicit term.actual_commission, else use Term.latest_commission() if available, else paid_commission
        try:
            if getattr(t, "actual_commission", None) is not None:
                latest_val = float(round(float(t.actual_commission), 2))
            elif hasattr(t, "latest_commission"):
                latest_val = float(round(float(t.latest_commission() or 0.0), 2))
            else:
                latest_val = float(round(float(data.get("paid_commission", 0.0)), 2))
        except Exception:
            latest_val = float(round(float(data.get("paid_commission", 0.0)), 2))

        data["latest_commission"] = latest_val
        data["latest_commission_formatted"] = format_currency(latest_val)

        # latest_premium: prefer aggregated premium (when events were included and contributed), else term premium
        try:
            latest_premium_val = float(round(float(data.get("premium", 0.0) or 0.0), 2))
        except Exception:
            latest_premium_val = 0.0

        data["latest_premium"] = latest_premium_val
        try:
            data["latest_premium_formatted"] = format_currency(latest_premium_val)
        except Exception:
            pass

        return data
