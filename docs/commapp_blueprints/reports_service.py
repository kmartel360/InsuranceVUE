"""
Reports service module for shared aggregation logic and database queries.

This module contains helper functions used by the reports, settings, and taxes blueprints
to avoid code duplication and provide consistent data aggregation patterns.
"""
from datetime import date, datetime
from decimal import Decimal
from typing import List, Dict, Any, Optional
from flask import current_app


def get_top_clients_by_premium(year: int, limit: int = 10) -> List[Dict[str, Any]]:
    """
    Get top clients by premium for a given year.
    
    Args:
        year: Year to filter by (uses statement_month)
        limit: Maximum number of clients to return
    
    Returns:
        List of client dictionaries with premium totals
    """
    from models import Client, PolicyEvent, db
    from sqlalchemy import func
    
    start = date(year, 1, 1)
    end = date(year + 1, 1, 1)

    client_col = (
        PolicyEvent.client_id
        if hasattr(PolicyEvent, "client_id")
        else PolicyEvent.client_customer_code
    )
    
    rows_q = db.session.query(
        client_col,
        func.sum(func.coalesce(PolicyEvent.premium, 0)).label("total_premium"),
    ).filter(
        PolicyEvent.statement_month >= start, 
        PolicyEvent.statement_month < end
    )
    
    # Exclude deleted rows if supported
    try:
        if hasattr(PolicyEvent, "deleted_at"):
            rows_q = rows_q.filter(PolicyEvent.deleted_at == None)
    except Exception:
        pass
    
    rows = rows_q.group_by(client_col).order_by(
        func.sum(func.coalesce(PolicyEvent.premium, 0)).desc()
    ).limit(limit).all()

    result = []
    for client_id, total_premium in rows:
        client = Client.query.get(client_id)
        if not client:
            continue
        result.append({
            "id": getattr(client, "id", None),
            "customer_code": client.customer_code,
            "name": client.name,
            "total_premium": float(total_premium or 0),
        })

    return result


def get_clients_missing_contacts(field_filter: Optional[str] = None) -> Dict[str, Any]:
    """
    Get clients missing contact information.
    
    Args:
        field_filter: Optional filter for specific field (phone|email|address)
    
    Returns:
        Dictionary with count and clients list
    """
    from models import Client
    
    def not_deleted(query, model):
        """Apply deleted_at filter if the model supports it"""
        try:
            if hasattr(model, "deleted_at"):
                return query.filter(model.deleted_at == None)
        except Exception:
            pass
        return query

    clients_q = Client.query.order_by(Client.name)
    clients_q = not_deleted(clients_q, Client)
    clients = clients_q.all()
    
    results = []
    for c in clients:
        missing = []
        if not getattr(c, "phone", None):
            missing.append("phone")
        if not getattr(c, "email", None):
            missing.append("email")
        if not getattr(c, "address", None):
            missing.append("address")
        
        if not missing:
            continue
        if field_filter and field_filter not in missing:
            continue
        
        results.append({
            "id": getattr(c, "id", None),
            "name": c.name,
            "customer_code": c.customer_code,
            "contact": c.contact,
            "phone": c.phone if hasattr(c, "phone") else None,
            "email": c.email if hasattr(c, "email") else None,
            "address": c.address if hasattr(c, "address") else None,
            "missing": missing,
            "policies_count": len(c.policies) if hasattr(c, 'policies') else 0,
        })
    
    return {"count": len(results), "clients": results}


def get_earnings_by_client_type() -> Dict[str, float]:
    """
    Calculate total premiums split by client type (commercial vs personal).
    
    Returns:
        Dictionary with commercial_premium and personal_premium totals
    """
    from models import Client, PolicyEvent, db
    
    try:
        commercial_total = 0.0
        personal_total = 0.0
        
        events_q = PolicyEvent.query
        try:
            if hasattr(PolicyEvent, "deleted_at"):
                events_q = events_q.filter(PolicyEvent.deleted_at == None)
        except Exception:
            pass

        # Join to Client to access customer_type/company_name
        rows = (
            db.session.query(PolicyEvent, Client)
            .join(Client, PolicyEvent.client_customer_code == Client.customer_code)
            .all()
        )
        
        for ev, client in rows:
            try:
                amt = float(ev.premium or 0)
            except Exception:
                amt = 0.0
                
            is_commercial = False
            try:
                if client and (getattr(client, "customer_type", None) or ""):
                    if str(client.customer_type).strip().lower() == "commercial":
                        is_commercial = True
                elif client and getattr(client, "company_name", None):
                    if str(client.company_name).strip() != "":
                        is_commercial = True
            except Exception:
                pass

            if is_commercial:
                commercial_total += amt
            else:
                personal_total += amt

        return {
            "commercial_premium": round(commercial_total, 2),
            "personal_premium": round(personal_total, 2),
        }
    except Exception as e:
        current_app.logger.exception("get_earnings_by_client_type failed")
        raise e


def get_earnings_by_lob_type(year: int) -> Dict[str, float]:
    """
    Calculate total premiums for a fiscal year split by LOB-defined type.
    
    Args:
        year: Fiscal year to calculate for
    
    Returns:
        Dictionary with commercial_premium and personal_premium totals
    """
    from models import PolicyEvent
    
    try:
        comm_names = {
            "12.5% Commercial", "15% Commercial", "20% Commercial", "Commercial Insurance"
        }
        commercial_total = 0.0
        personal_total = 0.0

        events_q = PolicyEvent.query
        try:
            if hasattr(PolicyEvent, "deleted_at"):
                events_q = events_q.filter(PolicyEvent.deleted_at == None)
        except Exception:
            pass

        for e in events_q.all():
            if not e.statement_month:
                continue
                
            # statement_month is a string in "YYYY-MM" format
            stmt_str = e.statement_month
            try:
                stmt_year = int(stmt_str[:4])
                stmt_month = int(stmt_str[5:7])
            except (ValueError, IndexError):
                continue
            # Payment date.year determination matches api_earnings_year
            if stmt_month == 12:
                payment_year = stmt_year + 1
            else:
                payment_year = stmt_year
                
            if payment_year != year:
                continue

            amt = float(e.premium or 0)
            is_commercial = False
            
            try:
                lob_name = None
                if hasattr(e, 'lob') and e.lob and getattr(e.lob, "name", None):
                    lob_name = e.lob.name
                elif getattr(e, "line_of_business", None):
                    lob_name = e.line_of_business
                    
                if lob_name:
                    ln = str(lob_name).strip()
                    if ln in comm_names:
                        is_commercial = True
                    else:
                        up = ln.upper()
                        if any(x in up for x in ["COMM", "CGL", "CPROP"]):
                            is_commercial = True
            except Exception:
                pass

            if is_commercial:
                commercial_total += amt
            else:
                personal_total += amt

        return {
            "commercial_premium": round(commercial_total, 2),
            "personal_premium": round(personal_total, 2),
        }
    except Exception as e:
        current_app.logger.exception("get_earnings_by_lob_type failed")
        raise e


def get_recent_transactions(limit: int = 10) -> List[Dict[str, Any]]:
    """
    Get recent PolicyEvent transactions.
    
    Args:
        limit: Maximum number of transactions to return
    
    Returns:
        List of transaction dictionaries
    """
    from models import Client, PolicyEvent
    
    events_q = PolicyEvent.query.order_by(
        PolicyEvent.statement_month.desc().nullslast(),
        PolicyEvent.created_at.desc().nullslast(),
    )
    
    try:
        if hasattr(PolicyEvent, "deleted_at"):
            events_q = events_q.filter(PolicyEvent.deleted_at == None)
    except Exception:
        pass
        
    events = events_q.limit(limit).all()
    out = []
    
    for e in events:
        client_key = (
            getattr(e, "client_id", None)
            if hasattr(e, "client_id")
            else getattr(e, "client_customer_code", None)
        )
        client = Client.query.get(client_key) if client_key else None
        date_str = (
            e.statement_month.isoformat()
            if e.statement_month
            else (e.start_date.isoformat() if e.start_date else None)
        )
        
        out.append({
            "date": date_str,
            "text": f"{(e.transaction_type or 'Policy')} {e.policy_number or ''} — {(client.name if client else '')} — ${float(e.premium or 0):.2f}",
            "client_name": client.name if client else None,
            "policy_number": e.policy_number,
            "premium": float(e.premium or 0),
            "transaction_type": e.transaction_type,
        })

    return out


def get_available_timezones() -> List[str]:
    """
    Get list of available timezones.
    
    Returns:
        List of timezone strings
    """
    try:
        tzs = None
        try:
            # Python 3.9+ zoneinfo
            from zoneinfo import available_timezones
            tzs = sorted(list(available_timezones()))
        except Exception:
            try:
                import pytz
                tzs = sorted(list(pytz.all_timezones))
            except Exception:
                tzs = ["UTC"]
        return tzs
    except Exception:
        return ["UTC"]


def update_line_of_business_settings(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Update Line of Business settings.
    
    Args:
        data: Dictionary of LOB name to commission rate/settings
    
    Returns:
        Updated LOB settings
    """
    from models import LineOfBusiness, db
    from decimal import Decimal
    
    for lob_name, payload in data.items():
        if not lob_name:
            continue
            
        lob = LineOfBusiness.query.filter_by(name=lob_name).first()
        
        if isinstance(payload, dict):
            rate = payload.get("commission_rate")
            raw_aliases = payload.get("raw_lobs")
        else:
            rate = payload
            raw_aliases = None

        try:
            rate_val = (
                Decimal(str(rate)) if rate is not None and rate != "" else None
            )
        except Exception:
            rate_val = None

        if lob:
            if rate_val is not None:
                lob.commission_rate = rate_val
            if raw_aliases is not None:
                lob.raw_lobs = raw_aliases
        else:
            lob = LineOfBusiness(
                name=lob_name, commission_rate=(rate_val or Decimal("0.0"))
            )
            if raw_aliases is not None:
                lob.raw_lobs = raw_aliases
            db.session.add(lob)
    
    db.session.commit()
    
    lobs = LineOfBusiness.query.all()
    return {
        "status": "updated",
        "policy_types": {lob.name: float(lob.commission_rate) for lob in lobs},
    }