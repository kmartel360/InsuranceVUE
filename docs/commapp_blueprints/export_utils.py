import os
import time
import base64
import hmac
import hashlib
import tempfile
import logging
from datetime import date, timedelta
from flask import request, current_app

# Import shared utilities
from utils.date import parse_date, month_window
from utils.formatters import format_currency, format_date
from utils.validators import is_valid_customer_code

logger = logging.getLogger(__name__)


def convert_docx_to_pdf(docx_path, pdf_path=None):
    """
    Convert a Word document to PDF using docx2pdf library.
    
    Args:
        docx_path: Path to input .docx file
        pdf_path: Optional path for output .pdf file. If None, uses same name with .pdf extension
        
    Returns:
        Path to generated PDF file, or None if conversion failed
        
    Note:
        Requires LibreOffice or Microsoft Word installed.
        Install LibreOffice: https://www.libreoffice.org/download/
        Or install via pip: pip install docx2pdf
    """
    try:
        from docx2pdf import convert
        
        if not os.path.exists(docx_path):
            logger.error(f"Input file not found: {docx_path}")
            return None
            
        # If no output path specified, use same name with .pdf extension
        if not pdf_path:
            pdf_path = os.path.splitext(docx_path)[0] + ".pdf"
            
        # Convert the document
        convert(docx_path, pdf_path)
        
        if os.path.exists(pdf_path):
            logger.info(f"Successfully converted {docx_path} to {pdf_path}")
            return pdf_path
        else:
            logger.error(f"PDF file not created: {pdf_path}")
            return None
            
    except ImportError:
        logger.error("docx2pdf library not installed. Run: pip install docx2pdf")
        logger.error("Also ensure LibreOffice or Microsoft Word is installed on the system")
        return None
    except Exception as e:
        logger.error(f"Error converting docx to pdf: {str(e)}")
        return None


def format_client_name(client):
    """
    Format client name for certificate generation.
    For personal clients with two sets of names: "FirstName1 LastName1 & FirstName2 LastName2"
    For commercial clients: company name
    For single-person personal clients: "FirstName LastName" or fallback to client.name
    """
    if not client:
        return ""
    
    # Commercial customers use company name
    if client.customer_type == 'commercial' or client.company_name:
        return client.company_name or client.name or ""
    
    # Personal customers - check for second person
    has_second_person = client.first_name_2 or client.last_name_2
    
    # Build first person name
    person1_parts = []
    if client.first_name:
        person1_parts.append(client.first_name)
    if client.last_name:
        person1_parts.append(client.last_name)
    person1 = " ".join(person1_parts).strip()
    
    if not has_second_person:
        # Single person - use constructed name or fallback to client.name
        return person1 or client.name or ""
    
    # Build second person name
    person2_parts = []
    if client.first_name_2:
        person2_parts.append(client.first_name_2)
    if client.last_name_2:
        person2_parts.append(client.last_name_2)
    person2 = " ".join(person2_parts).strip()
    
    # Combine both names
    if person1 and person2:
        return f"{person1} & {person2}"
    
    # Fallback if only one has value
    return person1 or person2 or client.name or ""


def add_year(d: date):
    try:
        return date(d.year + 1, d.month, d.day)
    except Exception:
        # fallback: approximate
        return d + timedelta(days=365)


def not_deleted(q, model):
    try:
        if hasattr(model, "deleted_at"):
            return q.filter(getattr(model, "deleted_at") == None)
    except Exception:
        pass
    return q


def safe_filename_part(s):
    try:
        if s is None:
            return ""
        s = str(s).strip()
        s = re.sub(r"[\\/:*?\"<>|]", "_", s)
        s = re.sub(r"\s+", " ", s)
        s = s.replace(" ", "_")
        s = re.sub(r"[^A-Za-z0-9_\-\.]", "", s)
        return s
    except Exception:
        return ""


def choose_template(base_dir, candidates):
    try:
        for c in candidates:
            p = os.path.join(base_dir, c)
            if os.path.exists(p):
                return p
    except Exception:
        pass
    return None


def _public_base_url():
    proto = request.headers.get("X-Forwarded-Proto") or request.environ.get("HTTP_X_FORWARDED_PROTO")
    host = (
        request.headers.get("X-Forwarded-Host")
        or request.headers.get("X-Forwarded-Server")
        or request.headers.get("Host")
        or request.environ.get("HTTP_HOST")
    )
    if proto and host:
        return f"{proto}://{host}".rstrip("/")
    scheme = "https" if request.is_secure else "http"
    return f"{scheme}://{request.host}".rstrip("/")


def make_download_url(doc_id: int, client_code: str, token: str = None):
    try:
        base = _public_base_url()
        if token:
            return f"{base}/api/clients/{client_code}/documents/{doc_id}?public_token={token}"
        return f"{base}/api/clients/{client_code}/documents/{doc_id}"
    except Exception:
        return None


def resolve_contact_payload(payload):
    """Normalize incoming contact payload to a dict. If payload is an id or numeric string,
    return dict with id. If it's already a dict, return as-is.
    This is intentionally lightweight — callers may resolve ids to DB rows themselves.
    """
    if payload is None:
        return None
    try:
        if isinstance(payload, dict):
            return payload
        if isinstance(payload, int):
            return {"id": payload}
        s = str(payload).strip()
        if s.isdigit():
            return {"id": int(s)}
        return {"raw": s}
    except Exception:
        return None


def flatten_contact_to_context(ctx: dict, prefix: str, resolved: dict):
    try:
        if not isinstance(ctx, dict):
            return
        if not resolved:
            # ensure keys exist
            ctx[f"{prefix}_id"] = None
            ctx[f"{prefix}_name"] = ""
            ctx[f"{prefix}_address"] = ""
            return
        ctx[f"{prefix}_id"] = resolved.get("id") if isinstance(resolved, dict) else None
        ctx[f"{prefix}_name"] = resolved.get("name") if isinstance(resolved, dict) else str(resolved)
        addr_parts = []
        if isinstance(resolved, dict):
            for k in ("address1", "address2", "city", "province", "postal_code"):
                v = resolved.get(k)
                if v:
                    addr_parts.append(str(v))
        ctx[f"{prefix}_address"] = ", ".join(addr_parts)
    except Exception:
        pass
import os
import re
from datetime import datetime
from sqlalchemy import text
from models import db
from flask import request


def public_base_url():
    # Prefer proxy headers when available
    proto = request.headers.get("X-Forwarded-Proto") or request.environ.get("HTTP_X_FORWARDED_PROTO")
    host = (
        request.headers.get("X-Forwarded-Host")
        or request.headers.get("X-Forwarded-Server")
        or request.headers.get("Host")
        or request.environ.get("HTTP_HOST")
    )
    if proto and host:
        return f"{proto}://{host}".rstrip("/")
    scheme = "https" if request.is_secure else "http"
    return f"{scheme}://{request.host}".rstrip("/")


def make_download_url(doc_id: int, client_code: str | None = None, token: str | None = None) -> str:
    """Return an absolute download URL for a stored client document.

    Uses proxy headers (`X-Forwarded-Proto`, `X-Forwarded-Host`) when present so
    generated links match the client-visible scheme/host (fixes mixed-content issues).
    """
    safe_client = client_code or "unknown"
    base = public_base_url()
    if token:
        return f"{base}/api/clients/{safe_client}/documents/{doc_id}?public_token={token}"
    return f"{base}/api/clients/{safe_client}/documents/{doc_id}"


def safe_filename_part(s):
    try:
        if s is None:
            return ""
        s = str(s).strip()
        s = re.sub(r'[\\/:*?"<>|]', "_", s)
        s = re.sub(r"\s+", " ", s)
        s = s.replace(" ", "_")
        s = re.sub(r"[^A-Za-z0-9_\-\.]", "", s)
        return s
    except Exception:
        return ""


def resolve_contact_payload(payload):
    """Accept either an int id (or numeric string) or a dict with contact fields.
    Returns a dict or None.
    """
    if not payload:
        return None
    if isinstance(payload, dict):
        # If id provided, try fetch contact
        try:
            if payload.get("id"):
                cid = int(payload.get("id"))
                row = db.session.execute(
                    text(
                        "SELECT id,name,address1,address2,city,province,postal_code FROM contacts WHERE id = :id"
                    ),
                    {"id": cid},
                ).fetchone()
                if row:
                    try:
                        return dict(row._mapping) if hasattr(row, "_mapping") else dict(row)
                    except Exception:
                        try:
                            return {k: row[k] for k in row.keys()}
                        except Exception:
                            return {i: row[i] for i in range(len(row))}
        except Exception:
            pass

        # Normalize fields
        name = payload.get("name") or payload.get("full_name") or payload.get("contact_name") or None
        address1 = payload.get("address1") or payload.get("address") or None
        address2 = payload.get("address2") or None
        city = payload.get("city") or None
        province = payload.get("province") or None
        postal = payload.get("postal_code") or payload.get("postal") or None

        # Try to persist into contacts table (best-effort)
        try:
            db.session.execute(
                text(
                    "INSERT INTO contacts (name,address1,address2,city,province,postal_code) VALUES (:name,:a1,:a2,:city,:prov,:postal)"
                ),
                {
                    "name": name,
                    "a1": address1,
                    "a2": address2,
                    "city": city,
                    "prov": province,
                    "postal": postal,
                },
            )
            db.session.commit()
            new_id = db.session.execute(text("SELECT last_insert_rowid()")).fetchone()[0]
            return {
                "id": new_id,
                "name": name,
                "address1": address1,
                "address2": address2,
                "city": city,
                "province": province,
                "postal_code": postal,
            }
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass
            return {
                "name": name,
                "address1": address1,
                "address2": address2,
                "city": city,
                "province": province,
                "postal_code": postal,
            }

    # Try numeric id
    try:
        cid = int(payload)
        row = db.session.execute(
            text(
                "SELECT id,name,address1,address2,city,province,postal_code FROM contacts WHERE id = :id"
            ),
            {"id": cid},
        ).fetchone()
        if row:
            try:
                return dict(row._mapping) if hasattr(row, "_mapping") else dict(row)
            except Exception:
                try:
                    return {k: row[k] for k in row.keys()}
                except Exception:
                    return {i: row[i] for i in range(len(row))}
    except Exception:
        pass
    return None


def flatten_contact_to_context(context: dict, prefix: str, contact_dict: dict):
    if not contact_dict:
        context[f"{prefix}_name"] = ""
        context[f"{prefix}_address1"] = ""
        context[f"{prefix}_address2"] = ""
        context[f"{prefix}_city"] = ""
        context[f"{prefix}_province"] = ""
        context[f"{prefix}_postal_code"] = ""
        return
    context[f"{prefix}_name"] = contact_dict.get("name") or ""
    context[f"{prefix}_address1"] = contact_dict.get("address1") or ""
    context[f"{prefix}_address2"] = contact_dict.get("address2") or ""
    context[f"{prefix}_city"] = contact_dict.get("city") or ""
    context[f"{prefix}_province"] = contact_dict.get("province") or ""
    context[f"{prefix}_postal_code"] = contact_dict.get("postal_code") or ""


def choose_template(base_docs: str, templates: list):
    """Given a base_docs dir and list of template filenames (ordered), return the first that exists."""
    for t in templates:
        p = os.path.join(base_docs, t)
        if os.path.exists(p):
            return p
    return None
