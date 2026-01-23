"""
Export utilities for certificate and document generation.
Contains helper functions for contact resolution, filename sanitization, and template management.
"""
import os
import re
import subprocess
from io import BytesIO
from flask import current_app, request
from models import db, Contact


def resolve_contact_payload(payload):
    """
    Resolve a contact payload to a Contact object or dict.
    
    Args:
        payload: Can be:
            - dict with 'id' key: looks up Contact by ID
            - dict with other fields: creates inline contact dict
            - None: returns None
            
    Returns:
        Contact object or dict with contact fields, or None
    """
    if not payload:
        return None
        
    if isinstance(payload, dict):
        # If payload has an ID, look up the contact
        contact_id = payload.get('id')
        if contact_id:
            try:
                contact = Contact.query.get(int(contact_id))
                return contact
            except Exception:
                pass
        
        # Otherwise, treat as inline contact data
        return payload
    
    return None


def flatten_contact_to_context(context, prefix, contact):
    """
    Flatten contact fields into template context with a given prefix.
    
    Args:
        context: Dict to add flattened fields to
        prefix: Prefix for context keys (e.g., 'certificate_holder')
        contact: Contact object or dict, or None
    """
    if not contact:
        context[f"{prefix}_name"] = ""
        context[f"{prefix}_address1"] = ""
        context[f"{prefix}_address2"] = ""
        context[f"{prefix}_city"] = ""
        context[f"{prefix}_province"] = ""
        context[f"{prefix}_postal_code"] = ""
        return
    
    # Handle Contact model objects
    if hasattr(contact, '__tablename__'):
        # Contact model only has 'name' field, not first_name/last_name
        context[f"{prefix}_name"] = getattr(contact, 'name', '') or ""
        context[f"{prefix}_address1"] = getattr(contact, 'address1', '') or getattr(contact, 'address', '') or ""
        context[f"{prefix}_address2"] = getattr(contact, 'address2', '') or ""
        context[f"{prefix}_city"] = getattr(contact, 'city', '') or ""
        context[f"{prefix}_province"] = getattr(contact, 'province', '') or ""
        context[f"{prefix}_postal_code"] = getattr(contact, 'postal_code', '') or ""
    # Handle dict objects
    elif isinstance(contact, dict):
        context[f"{prefix}_name"] = (
            contact.get('name', '')
            or f"{contact.get('first_name', '')} {contact.get('last_name', '')}".strip() 
            or contact.get('company_name', '')
            or ''
            or ""
        )
        context[f"{prefix}_address1"] = contact.get('address1', '') or contact.get('address', '') or ""
        context[f"{prefix}_address2"] = contact.get('address2', '') or ""
        context[f"{prefix}_city"] = contact.get('city', '') or ""
        context[f"{prefix}_province"] = contact.get('province', '') or ""
        context[f"{prefix}_postal_code"] = contact.get('postal_code', '') or ""


def safe_filename_part(s):
    """
    Sanitize a string to be safe for use in a filename.
    
    Args:
        s: String to sanitize
        
    Returns:
        Sanitized string safe for filenames
    """
    try:
        if s is None:
            return ""
        s = str(s).strip()
        # Remove invalid filename characters
        s = re.sub(r'[\\/:*?"<>|]', "_", s)
        # Normalize whitespace
        s = re.sub(r"\s+", " ", s)
        s = s.replace(" ", "_")
        # Remove any remaining special characters
        s = re.sub(r"[^A-Za-z0-9_\-\.]", "", s)
        return s
    except Exception:
        return ""


def choose_template(base_dir, template_names):
    """
    Choose the first existing template from a list of template names.
    
    Args:
        base_dir: Base directory to search for templates
        template_names: List of template filenames to try
        
    Returns:
        Full path to first found template, or None
    """
    for name in template_names:
        path = os.path.join(base_dir, name)
        if os.path.exists(path):
            return path
    return None


def format_client_name(client):
    """
    Format a client's name for display.
    
    Args:
        client: Client model object
        
    Returns:
        Formatted name string
    """
    if not client:
        return ""
    
    # Try structured name fields first
    first = getattr(client, 'first_name', '') or ''
    last = getattr(client, 'last_name', '') or ''
    full_name = f"{first} {last}".strip()
    
    # Fall back to company name or single name field
    if not full_name:
        full_name = getattr(client, 'company_name', '') or getattr(client, 'name', '') or ''
    
    return full_name


def make_download_url(doc_id, client_code, token=None):
    """
    Generate a download URL for a document.
    
    Args:
        doc_id: Document ID
        client_code: Client customer code
        token: Optional public token for authenticated downloads
        
    Returns:
        Full download URL
    """
    base_url = _public_base_url()
    url = f"{base_url}/api/clients/{client_code}/documents/{doc_id}"
    if token:
        url += f"?public_token={token}"
    return url


def _public_base_url():
    """
    Determine the public base URL for the application.
    Respects proxy headers when available.
    
    Returns:
        Base URL string (e.g., 'https://example.com')
    """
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
    
    # Fallback to request.host and scheme
    scheme = "https" if request.is_secure else "http"
    return f"{scheme}://{request.host}".rstrip("/")


def convert_docx_to_pdf(docx_path):
    """
    Attempt to convert a DOCX file to PDF with formatting preservation.
    
    Strategy (in order of preference):
    1. Try docx2pdf (Windows with Word installed) - best formatting preservation
    2. Try LibreOffice headless conversion - good cross-platform option
    3. Fallback: generate a simple PDF stub using ReportLab if installed
    
    Args:
        docx_path: Path to DOCX file
        
    Returns:
        PDF bytes
        
    Raises:
        Exception: If conversion fails
    """
    # 1) Try docx2pdf (Windows with MS Word) - best formatting preservation
    try:
        from docx2pdf import convert
        
        # Generate output path
        pdf_path = docx_path.rsplit('.', 1)[0] + '.pdf'
        
        # Convert with docx2pdf (uses Word COM automation)
        convert(docx_path, pdf_path)
        
        if os.path.exists(pdf_path):
            with open(pdf_path, 'rb') as f:
                data = f.read()
            try:
                os.remove(pdf_path)
            except Exception:
                pass
            try:
                current_app.logger.info(f"Successfully converted {docx_path} to PDF using docx2pdf")
            except Exception:
                pass
            return data
    except ImportError:
        try:
            current_app.logger.debug("docx2pdf not available")
        except Exception:
            pass
    except Exception as e:
        try:
            current_app.logger.debug(f"docx2pdf conversion failed: {e}")
        except Exception:
            pass
    
    # 2) Try LibreOffice conversion (good cross-platform option)
    try:
        tmp_dir = os.path.dirname(docx_path)
        cmd = [
            "soffice",
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            tmp_dir,
            docx_path,
        ]
        proc = subprocess.run(cmd, capture_output=True, timeout=30)
        if proc.returncode == 0:
            base, _ = os.path.splitext(os.path.basename(docx_path))
            pdf_path = os.path.join(tmp_dir, base + ".pdf")
            if os.path.exists(pdf_path):
                with open(pdf_path, "rb") as f:
                    data = f.read()
                try:
                    os.remove(pdf_path)
                except Exception:
                    pass
                try:
                    current_app.logger.info(f"Successfully converted {docx_path} to PDF using LibreOffice")
                except Exception:
                    pass
                return data
    except Exception as e:
        try:
            current_app.logger.debug(f"LibreOffice conversion not available or failed: {e}")
        except Exception:
            pass

    # 3) Try python-docx -> ReportLab platypus to render text-based PDF
    try:
        try:
            from docx import Document as DocxDocument
        except Exception:
            DocxDocument = None

        if DocxDocument is not None:
            try:
                # Try to import ReportLab platypus locally (may not be installed)
                try:
                    from reportlab.lib.pagesizes import letter as _rl_letter
                    from reportlab.lib.styles import getSampleStyleSheet
                    from reportlab.platypus import (
                        Paragraph,
                        SimpleDocTemplate,
                        Spacer,
                    )

                    reportlab_ok = True
                except Exception:
                    reportlab_ok = False

                if not reportlab_ok:
                    raise Exception("reportlab platypus not available")

                doc = DocxDocument(docx_path)
                # Extract text paragraphs and simple table text
                parts = []
                for p in doc.paragraphs:
                    text = (p.text or "").strip()
                    if text:
                        parts.append(text)

                for tbl in doc.tables:
                    try:
                        for row in tbl.rows:
                            row_text = " | ".join((cell.text or "").strip() for cell in row.cells)
                            if row_text:
                                parts.append(row_text)
                    except Exception:
                        pass

                # Build a ReportLab story using platypus for wrapping and pagination
                bio = BytesIO()
                doc_template = SimpleDocTemplate(
                    bio,
                    pagesize=_rl_letter,
                    rightMargin=40,
                    leftMargin=40,
                    topMargin=40,
                    bottomMargin=40,
                )
                styles = getSampleStyleSheet()
                body_style = styles["Normal"]
                story = []
                # Title with original filename
                title = f"Document: {os.path.basename(docx_path)}"
                story.append(Paragraph(title, styles["Heading3"]))
                story.append(Spacer(1, 12))
                if not parts:
                    story.append(
                        Paragraph(
                            "(No textual content extracted from DOCX)", body_style
                        )
                    )
                else:
                    for para in parts:
                        story.append(Paragraph(para, body_style))
                        story.append(Spacer(1, 6))
                        
                doc_template.build(story)
                bio.seek(0)
                return bio.read()
            except Exception:
                try:
                    current_app.logger.exception("python-docx -> ReportLab conversion failed")
                except Exception:
                    pass
    except Exception:
        try:
            current_app.logger.debug("python-docx not available or conversion failed", exc_info=True)
        except Exception:
            pass

    # 3) Fallback to a minimal ReportLab stub if available
    try:
        from reportlab.pdfgen import canvas as _rl_canvas
        from reportlab.lib.pagesizes import letter as _rl_letter
        from reportlab.lib.units import inch as _rl_inch
    except Exception:
        _rl_canvas = None
        _rl_letter = None
        _rl_inch = None

    if _rl_canvas is not None and _rl_letter is not None:
        try:
            bio = BytesIO()
            c = _rl_canvas.Canvas(bio, pagesize=_rl_letter)
            c.setFont("Helvetica", 12)
            text = f"Original document: {os.path.basename(docx_path)}"
            c.drawString(1 * _rl_inch, 10 * _rl_inch, text)
            c.drawString(
                1 * _rl_inch,
                9.5 * _rl_inch,
                "PDF generation via ReportLab fallback: original DOCX content not embedded.",
            )
            c.showPage()
            c.save()
            bio.seek(0)
            return bio.read()
        except Exception:
            try:
                current_app.logger.exception("ReportLab PDF fallback failed")
            except Exception:
                pass

    raise Exception(
        "Unable to convert DOCX to PDF. Please ensure one of the following is available:\n"
        "1. Microsoft Word (for docx2pdf on Windows)\n"
        "2. LibreOffice (install from https://www.libreoffice.org/)\n"
        "3. ReportLab (pip install reportlab) - fallback with limited formatting"
    )
