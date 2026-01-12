"""Client serialization utilities."""
from typing import Dict, Any


def client_to_dict(c, include_terms: bool = False) -> Dict[str, Any]:
    """
    Serialize Client model to dictionary.
    
    Args:
        c: Client model instance
        include_terms: Whether to include nested term data (default: False)
        
    Returns:
        Dictionary representation of client
        
    Example:
        >>> client = Client.query.get("123456")
        >>> client_to_dict(client)
        {'id': 1, 'name': 'John Doe', 'customer_code': '123456', ...}
    """
    data = {
        "id": getattr(c, "id", None),
        "name": c.name,
        "customer_code": c.customer_code,
        "customer_type": getattr(c, "customer_type", None),
        "first_name": getattr(c, "first_name", None),
        "last_name": getattr(c, "last_name", None),
        "company_name": getattr(c, "company_name", None),
        "contact": c.contact,
        "phone": c.phone if hasattr(c, "phone") else None,
        "email": c.email if hasattr(c, "email") else None,
        "address": c.address if hasattr(c, "address") else None,
        "address1": getattr(c, "address1", None),
        "address2": getattr(c, "address2", None),
        "city": getattr(c, "city", None),
        "province": getattr(c, "province", None),
        "postal_code": getattr(c, "postal_code", None),
        "active": c.active,
    }
    
    if include_terms:
        from .term import term_to_dict
        try:
            data["terms"] = [term_to_dict(t) for t in (c.terms or [])]
        except Exception:
            data["terms"] = []
    
    return data
