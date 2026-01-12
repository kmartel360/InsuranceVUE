from io import BytesIO
import os
import re
import time
import hmac
import hashlib
import base64
import subprocess
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app, send_file, make_response, Response
from sqlalchemy import text

from models import db, Client, Term, CommercialCoverage, InsuranceCompany
from .export_utils import (
    resolve_contact_payload,
    flatten_contact_to_context,
    safe_filename_part,
    choose_template,
    make_download_url,
    format_client_name,
    convert_docx_to_pdf,
)
from .auth_helpers import decode_token


def _make_public_token(doc_id: int, ttl_seconds: int = 300) -> str:
    try:
        secret = str(current_app.config.get("SECRET_KEY", "dev-secret-change-me")).encode()
        expiry = int(time.time()) + int(ttl_seconds)
        msg = f"{doc_id}:{expiry}".encode()
        sig = hmac.new(secret, msg, hashlib.sha256).hexdigest()
        token = base64.urlsafe_b64encode(f"{doc_id}:{expiry}:{sig}".encode()).decode()
        return token
    except Exception:
        return None


def _validate_public_token(token: str):
    try:
        secret = str(current_app.config.get("SECRET_KEY", "dev-secret-change-me")).encode()
        raw = base64.urlsafe_b64decode(token.encode()).decode()
        parts = raw.split(":")
        if len(parts) != 3:
            return None
        doc_id_s, expiry_s, sig = parts
        expiry = int(expiry_s)
        if int(time.time()) > expiry:
            return None
        expected = hmac.new(secret, f"{doc_id_s}:{expiry_s}".encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, sig):
            return None
        return int(doc_id_s)
    except Exception:
        return None


def convert_docx_to_pdf(docx_path: str) -> bytes:
    """Attempt to convert a DOCX file to PDF.
    Strategy:
    1. Try LibreOffice (`soffice --headless --convert-to pdf`) if available.
    2. Fallback: generate a simple PDF stub using ReportLab if installed.
    Returns raw PDF bytes or raises Exception.
    """
    # 1) Try LibreOffice conversion (best fidelity)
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
                return data
    except Exception:
        try:
            current_app.logger.debug("LibreOffice conversion not available or failed", exc_info=True)
        except Exception:
            pass

    # 2) Try python-docx -> ReportLab platypus to render text-based PDF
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
                            cells = []
                            for cell in row.cells:
                                try:
                                    ct = (cell.text or "").strip()
                                except Exception:
                                    ct = ""
                                if ct:
                                    cells.append(ct)
                            if cells:
                                parts.append(" | ".join(cells))
                    except Exception:
                        try:
                            current_app.logger.debug(
                                "Skipping complex table during text extraction",
                                exc_info=True,
                            )
                        except Exception:
                            pass
                        continue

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
                        # Limit very long paragraphs into separate paragraphs
                        story.append(Paragraph(para.replace("\n", "<br/>"), body_style))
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

    raise Exception("Unable to convert DOCX to PDF on this server")


def _safe_filename_part(s):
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


def _public_base_url():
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


def register(app):
    bp = Blueprint("documents", __name__)

    @bp.route("/terms/<int:term_id>/export/commercial_certificate", methods=["GET", "POST"])
    def export_commercial_certificate(term_id):
        term = Term.query.get_or_404(term_id)
        try:
            cov_obj = CommercialCoverage.query.filter_by(policy_id=term.id).first()
            cov = cov_obj.to_dict() if cov_obj else {}
            current_app.logger.debug(f"[CERT] cov_obj found: {cov_obj is not None}")
            if cov_obj:
                current_app.logger.debug(f"[CERT] cov.custom_coverages: {cov.get('custom_coverages')}")
        except Exception as e:
            current_app.logger.warning(f"[CERT] Error loading coverage: {e}")
            cov = {}

        try:
            client = Client.query.filter_by(customer_code=term.client_customer_code).first()
        except Exception:
            client = None

        # Lazy import docxtpl
        try:
            from docxtpl import DocxTemplate, RichText
        except Exception as e:
            return (
                jsonify({
                    "error": "docxtpl library is not installed. Run `pip install docxtpl`",
                    "details": str(e),
                }),
                500,
            )
        
        # Import docx2pdf for PDF conversion
        try:
            from docx2pdf import convert as docx2pdf_convert
            pdf_available = True
        except Exception as e:
            current_app.logger.warning(f"docx2pdf not available: {e}")
            pdf_available = False

        base_docs = os.path.join(os.path.dirname(__file__), "..", "docs")
        base_docs = os.path.normpath(base_docs)
        template_path = choose_template(
            base_docs,
            [
                "certifcateofliability_repaired.docx",
                "certifcateofliability_fixed.docx",
                "certifcateofliability.docx",
            ],
        )
        if not template_path:
            return (
                jsonify({
                    "error": f"Template not found in {base_docs}. Please add the marked template."
                }),
                500,
            )

        try:
            doc = DocxTemplate(template_path)
            overrides = {}
            try:
                if request.method == "POST":
                    body = request.get_json(silent=True) or {}
                    if isinstance(body, dict):
                        if "overrides" in body and isinstance(body["overrides"], dict):
                            overrides = body["overrides"]
                        else:
                            overrides = {k: bool(v) for k, v in body.items() if k.startswith("chk_")}
            except Exception:
                overrides = {}

            def glyph_checked(val: bool) -> str:
                return "☑" if val else "☐"

            formatted_name = format_client_name(client) if client else None
            # Wrap in RichText to prevent & escaping
            formatted_name_rich = RichText(formatted_name) if formatted_name else None
            
            # Extract data from JSON fields (new schema)
            liability_data = cov.get("liability_data") or {}
            additional_coverages = cov.get("additional_coverages") or {}
            deductibles = additional_coverages.get("deductibles") or {}
            checkboxes = additional_coverages.get("checkboxes") or {}
            checkbox_fields = additional_coverages.get("checkbox_only_fields") or {}
            
            context = {
                "client_name": formatted_name_rich,
                "insured_name": formatted_name_rich,
                "address1": getattr(client, "address1", None) or getattr(client, "address", ""),
                "address2": getattr(client, "address2", None) or "",
                "city": getattr(client, "city", None) or "",
                "province": getattr(client, "province", None) or "",
                "postal_code": getattr(client, "postal_code", None) or "",
                "policy_number": term.policy_number,
                "term_start_date": term.start_date.isoformat() if getattr(term, "start_date", None) else None,
                "term_expiry_date": term.expiry_date.isoformat() if getattr(term, "expiry_date", None) else None,
                "certificate_export_date": datetime.utcnow().date().isoformat(),
                # Liability coverage fields from liability_data JSON
                "general_aggregate": liability_data.get("general_aggregate", ""),
                "each_occurrence": liability_data.get("each_occurrence", ""),
                "products_and_completed_operations_aggregate": liability_data.get("products_and_completed_operations_aggregate", ""),
                "productions_and_completed_operations": liability_data.get("products_and_completed_operations_aggregate", ""),  # Alias
                "personal_and_advertising_injury_liability": liability_data.get("personal_and_advertising_injury_liability", ""),
                "medical_payments": liability_data.get("medical_payments", ""),
                "tenants_legal_liability": liability_data.get("tenants_legal_liability", ""),
                "non_owned_automobiles": liability_data.get("non_owned_automobiles", ""),
                "hired_automobiles": liability_data.get("hired_automobiles", ""),
                # Deductible fields from additional_coverages.deductibles
                "each_occurrence_deductible": deductibles.get("each_occurrence_deductible", ""),
                "products_and_completed_operations_aggregate_deductible": deductibles.get("products_and_completed_operations_aggregate_deductible", ""),
                "personal_and_advertising_injury_liability_deductible": deductibles.get("personal_and_advertising_injury_liability_deductible", ""),
                "tenants_legal_liability_deductible": deductibles.get("tenants_legal_liability_deductible", ""),
                "non_owned_automobiles_deductible": deductibles.get("non_owned_automobiles_deductible", ""),
                "hired_automobiles_deductible": deductibles.get("hired_automobiles_deductible", ""),
                # Checkbox-only fields from additional_coverages.checkbox_only_fields
                "claims_made": checkbox_fields.get("claims_made", ""),
                "occurrence": checkbox_fields.get("occurrence", ""),
                "employers_liability": checkbox_fields.get("employers_liability", ""),
                "cross_liability": checkbox_fields.get("cross_liability", ""),
                "waiver_of_subrogation": checkbox_fields.get("waiver_of_subrogation", ""),
                # Required fields
                "description_of_operations": cov.get("description_of_operations", ""),
                "insurance_company": cov.get("insurance_company", ""),
            }
            # Extract excess_liability from additional_coverages JSON
            excess_liability = additional_coverages.get("excess_liability") or {}
            current_app.logger.debug(f"[CERT] additional_coverages: {additional_coverages}")
            current_app.logger.debug(f"[CERT] excess_liability extracted: {excess_liability}")
            if excess_liability:
                context["excess_liability_amount"] = excess_liability.get("amount", "")
                context["excess_liability_insurance_company"] = excess_liability.get("insurance_company", "")
                context["excess_liability_start"] = excess_liability.get("start_date", "")
                context["excess_liability_end"] = excess_liability.get("end_date", "")
                # Set excess_liability in cov dict so checkbox logic can detect it
                cov["excess_liability"] = excess_liability.get("amount", "")
                current_app.logger.debug(f"[CERT] Set excess liability fields: amount={context['excess_liability_amount']}, company={context['excess_liability_insurance_company']}")
            else:
                current_app.logger.debug("[CERT] No excess liability data found")
                # Ensure fields exist even if empty
                context["excess_liability_amount"] = ""
                context["excess_liability_insurance_company"] = ""
                context["excess_liability_start"] = ""
                context["excess_liability_end"] = ""
            
            # If insurance_company_id is set, look up the company name from the database
            if cov.get("insurance_company_id"):
                try:
                    insurance_company = InsuranceCompany.query.get(cov.get("insurance_company_id"))
                    if insurance_company:
                        context["insurance_company"] = insurance_company.name
                except Exception:
                    pass  # Keep whatever value is in context already
            
            # Flatten checkboxes from additional_coverages JSON into cov dict for checkbox rendering logic
            for key, val in checkboxes.items():
                cov[key] = val

            try:
                body = request.get_json(silent=True) or {}
            except Exception:
                body = {}

            try:
                if isinstance(body, dict):
                    context["certificate_specific_description"] = body.get("certificate_specific_description", "") or ""
                else:
                    context["certificate_specific_description"] = ""
            except Exception:
                context["certificate_specific_description"] = ""

            # Add custom coverages to context for template substitution
            # Custom coverages are stored as: {"coverages": [{"name": "...", "amount": "...", "deductible": "...", "checked": bool, "certificate_tag": "...", "insurance_company": "...", "start_date": "...", "end_date": "..."}]}
            try:
                custom_cov = cov.get("custom_coverages", {})
                current_app.logger.debug(f"[CERT] custom_cov data: {custom_cov}")
                if custom_cov and isinstance(custom_cov, dict):
                    custom_coverages_list = custom_cov.get("coverages", [])
                    current_app.logger.debug(f"[CERT] custom_coverages_list: {custom_coverages_list}")
                    if isinstance(custom_coverages_list, list):
                        # Add each custom coverage to context using its certificate_tag
                        for cust_cov in custom_coverages_list:
                            if isinstance(cust_cov, dict) and cust_cov.get("certificate_tag"):
                                tag = cust_cov["certificate_tag"]
                                name = cust_cov.get("name", "")
                                amount = cust_cov.get("amount", "")
                                deductible = cust_cov.get("deductible", "")
                                checked = cust_cov.get("checked", False)
                                insurance_company = cust_cov.get("insurance_company", "")
                                start_date = cust_cov.get("start_date", "")
                                end_date = cust_cov.get("end_date", "")
                                # Store individual fields for template
                                context_var_name = f"{tag}_coverage_name"
                                context_var_amount = f"{tag}_amount"
                                context_var_deductible = f"{tag}_deductible"
                                context_var_checkbox = f"chk_{tag}"
                                context_var_insurance_company = f"{tag}_insurance_company"
                                context_var_start = f"{tag}_start"
                                context_var_end = f"{tag}_end"
                                context[context_var_name] = name
                                context[context_var_amount] = amount
                                context[context_var_deductible] = deductible
                                context[context_var_insurance_company] = insurance_company
                                context[context_var_start] = start_date
                                context[context_var_end] = end_date
                                # Also store as combined field: {tag}
                                combined = f"{amount}{'/' + deductible if deductible else ''}"
                                context[tag] = combined
                                context[context_var_checkbox] = glyph_checked(checked)
                                # Log all context variables for this custom coverage
                                current_app.logger.debug(f"[CERT] Custom coverage context: {context_var_name}={name}, {context_var_amount}={amount}, {context_var_deductible}={deductible}, {context_var_checkbox}={context[context_var_checkbox]}, {context_var_insurance_company}={insurance_company}, {context_var_start}={start_date}, {context_var_end}={end_date}, {tag}={combined}")
            except Exception as e:
                current_app.logger.warning(f"Failed to process custom coverages: {e}")

            # Use shared helpers from export_utils for contact resolution and flattening

            try:
                certificate_holder_id = None
                payload = body.get("certificate_holder") if isinstance(body, dict) else None
                resolved = resolve_contact_payload(payload)
                flatten_contact_to_context(context, "certificate_holder", resolved)
                try:
                    if resolved and isinstance(resolved, dict) and resolved.get("id"):
                        certificate_holder_id = int(resolved.get("id"))
                except Exception:
                    pass
            except Exception:
                _flatten_contact_to_context("certificate_holder", None)

            # Named insured handling - mirror certificate holder handling so templates can use named_insured_* keys
            try:
                named_insured_id = None
                payload = body.get("named_insured") if isinstance(body, dict) else None
                resolved_named = resolve_contact_payload(payload)
                flatten_contact_to_context(context, "named_insured", resolved_named)
                try:
                    if resolved_named and isinstance(resolved_named, dict) and resolved_named.get("id"):
                        named_insured_id = int(resolved_named.get("id"))
                except Exception:
                    pass
            except Exception:
                _flatten_contact_to_context("named_insured", None)

                # (debug logging removed) - named_insured fields are flattened above

            checkbox_fields = [
                "general_aggregate",
                "each_occurrence",
                "products_and_completed_operations_aggregate",
                "productions_and_completed_operations",
                "personal_and_advertising_injury_liability",
                "medical_payments",
                "tenants_legal_liability",
                "non_owned_automobiles",
                "hired_automobiles",
                "description_of_operations",
                "insurance_company",
                "claims_made",
                "occurrence",
                "employers_liability",
                "cross_liability",
                "waiver_of_subrogation",
                "excess_liability",
            ]

            for f in checkbox_fields:
                # coerce non-string values to str before calling strip()
                present = bool(str(cov.get(f) or "").strip())
                override_key = f"chk_{f}"
                if override_key in overrides:
                    state = bool(overrides.get(override_key))
                else:
                    state = cov.get(override_key) if override_key in cov else present
                context[override_key] = glyph_checked(state)

            doc.render(context)
            out_buf = BytesIO()
            doc.save(out_buf)
            out_buf.seek(0)

            # Use plain formatted_name string for filename (not RichText from context)
            # For commercial certificates, include certificate_holder in filename
            client_part = safe_filename_part(formatted_name) if formatted_name else ""
            policy_part = safe_filename_part(term.policy_number) if getattr(term, "policy_number", None) else ""
            cert_holder_part = safe_filename_part(context.get("certificate_holder_name", "")) if context.get("certificate_holder_name") else ""
            
            filename_body_parts = [p for p in (client_part, policy_part, cert_holder_part) if p]
            suffix = datetime.utcnow().strftime("%Y%m%d%H%M%S")
            
            # Generate both DOCX and PDF filenames
            if filename_body_parts:
                docx_filename = f"Commercial_Certificate_{'_'.join(filename_body_parts)}.docx"
                pdf_filename = f"Commercial_Certificate_{'_'.join(filename_body_parts)}.pdf"
            else:
                docx_filename = f"certificate_{policy_part or term.id}_{suffix}.docx"
                pdf_filename = f"certificate_{policy_part or term.id}_{suffix}.pdf"

            # Use Flask's configured instance path to reliably locate the project's
            # `instance/` directory (avoids using parent of root_path which was wrong).
            instance_dir = getattr(current_app, "instance_path", None) or os.path.join(os.path.dirname(current_app.root_path), "instance")
            docs_dir = os.path.join(instance_dir, "exported_certificates", str((client.customer_code if client else None) or (getattr(term, "client_customer_code", None) or "")))
            os.makedirs(docs_dir, exist_ok=True)
            
            # Save DOCX first
            docx_path = os.path.join(docs_dir, docx_filename)
            pdf_path = os.path.join(docs_dir, pdf_filename)
            
            # Determine final filename and path to use
            final_filename = pdf_filename if pdf_available else docx_filename
            final_path = pdf_path if pdf_available else docx_path

            doc_id = None
            client_code = (client.customer_code if client else None) or (getattr(term, "client_customer_code", None) or "")
            try:
                # Save the DOCX file first
                with open(docx_path, "wb") as f:
                    f.write(out_buf.getvalue())
                
                # Convert to PDF if available
                if pdf_available:
                    try:
                        docx2pdf_convert(docx_path, pdf_path)
                        current_app.logger.info(f"[CERT] Converted certificate to PDF: {pdf_filename}")
                    except Exception as e:
                        current_app.logger.warning(f"[CERT] PDF conversion failed, falling back to DOCX: {e}")
                        # Fall back to DOCX if conversion fails
                        final_filename = docx_filename
                        final_path = docx_path
                
                # Record in database
                try:
                    res = db.session.execute(
                        text(
                            "INSERT INTO client_document (client_customer_code, policy_id, filename, original_filename, certificate_holder_name, certificate_holder_id, created_at) VALUES (:cc,:tid,:fn,:orig,:ch,:chid,:ts)"
                        ),
                        {
                            "cc": client_code,
                            "tid": term.id,
                            "fn": final_filename,
                            "orig": final_filename,
                            "ch": context.get("certificate_holder_name", ""),
                            "chid": (certificate_holder_id if "certificate_holder_id" in locals() else None),
                            "ts": datetime.utcnow().isoformat(),
                        },
                    )
                    try:
                        doc_id = getattr(res, "lastrowid", None)
                    except Exception:
                        doc_id = None
                    if not doc_id:
                        try:
                            lid = db.session.execute(text("SELECT last_insert_rowid()")).fetchone()
                            doc_id = int(lid[0]) if lid else None
                        except Exception:
                            doc_id = None
                    try:
                        db.session.commit()
                    except Exception:
                        try:
                            db.session.rollback()
                        except Exception:
                            pass
                except Exception:
                    try:
                        db.session.rollback()
                    except Exception:
                        pass
            except Exception:
                try:
                    current_app.logger.exception("[EXPORT CERTIFICATE] failed to save document copy")
                except Exception:
                    pass

            want_json = False
            try:
                if request.args.get("json") in ("1", "true", "yes"):
                    want_json = True
                accept = request.headers.get("Accept", "") or ""
                if "application/json" in accept:
                    want_json = True
            except Exception:
                want_json = False

            if want_json:
                download_url = None
                safe_client = client_code or "unknown"
                if doc_id:
                    try:
                        token = _make_public_token(int(doc_id), ttl_seconds=300)
                    except Exception:
                        token = None
                    download_url = make_download_url(doc_id, safe_client, token=token)
                return jsonify({"doc_id": doc_id, "filename": final_filename, "download_url": download_url})

            # Determine MIME type based on file type
            if final_filename.endswith('.pdf'):
                mimetype = "application/pdf"
            else:
                mimetype = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            
            return send_file(final_path, as_attachment=True, download_name=final_filename, mimetype=mimetype)
        except Exception as e:
            try:
                current_app.logger.exception("[EXPORT CERTIFICATE] failed")
            except Exception:
                pass
            return jsonify({"error": "failed to render template", "details": str(e)}), 500


        # Compatibility alias: older frontend calls `/export/certificate`
        @bp.route("/terms/<int:term_id>/export/certificate", methods=["GET", "POST"])
        def export_certificate_alias(term_id):
            return export_commercial_certificate(term_id)


    @bp.route("/terms/<int:term_id>/export/auto_binder", methods=["GET", "POST"])
    def export_auto_binder(term_id):
        term = Term.query.get_or_404(term_id)
        try:
            cov_obj = CommercialCoverage.query.filter_by(policy_id=term.id).first()
            cov = cov_obj.to_dict() if cov_obj else {}
        except Exception:
            cov = {}

        try:
            client = Client.query.filter_by(customer_code=term.client_customer_code).first()
        except Exception:
            client = None

        # Lazy import docxtpl
        try:
            from docxtpl import DocxTemplate, RichText
        except Exception as e:
            return (
                jsonify({
                    "error": "docxtpl library is not installed. Run `pip install docxtpl`",
                    "details": str(e),
                }),
                500,
            )

        base_docs = os.path.join(os.path.dirname(__file__), "..", "docs")
        base_docs = os.path.normpath(base_docs)
        template_path = os.path.join(base_docs, "auto_binder.docx")
        if not os.path.exists(template_path):
            # Try choose_template fallback if templates vary
            tpl = choose_template(base_docs, ["auto_binder.docx"]) if "choose_template" in globals() else None
            template_path = tpl or template_path
        if not os.path.exists(template_path):
            return (
                jsonify({
                    "error": f"Template not found in {base_docs}. Please add auto_binder.docx"
                }),
                500,
            )

        try:
            doc = DocxTemplate(template_path)

            # Accept POST JSON overrides for template tokens (following home_binder pattern)
            overrides = request.get_json(silent=True) or {}

            # Build template context for auto_binder (following home_binder pattern)
            formatted_name = format_client_name(client) if client else None
            # Wrap in RichText to prevent & escaping
            formatted_name_rich = RichText(formatted_name) if formatted_name else None
            context = {
                "client_name": formatted_name_rich,
                "insured_name": formatted_name_rich,
                "address1": getattr(client, "address1", None) or getattr(client, "address", ""),
                "address2": getattr(client, "address2", None) or "",
                "city": getattr(client, "city", None) or "",
                "province": getattr(client, "province", None) or "",
                "postal_code": getattr(client, "postal_code", None) or "",
                "policy_number": term.policy_number,
                "term_start_date": term.start_date.isoformat() if getattr(term, "start_date", None) else None,
                "term_expiry_date": term.expiry_date.isoformat() if getattr(term, "expiry_date", None) else None,
                "certificate_export_date": datetime.utcnow().date().isoformat(),
            }

            # Auto-specific tokens: allow overrides (following home_binder pattern)
            try:
                context["vehicle_insured"] = overrides.get("vehicle_insured") if isinstance(overrides, dict) else ""
                context["VIN"] = overrides.get("VIN") if isinstance(overrides, dict) else ""
                context["auto_liability"] = overrides.get("auto_liability") if isinstance(overrides, dict) else ""
                context["auto_collision"] = overrides.get("auto_collision") if isinstance(overrides, dict) else ""
                context["auto_comprehensive"] = overrides.get("auto_comprehensive") if isinstance(overrides, dict) else ""
                context["other_coverages"] = overrides.get("other_coverages") if isinstance(overrides, dict) else ""
                context["insurance_company"] = (
                    overrides.get("insurance_company")
                    if isinstance(overrides, dict) and overrides.get("insurance_company") is not None
                    else (getattr(term, "insurance_company", "") or "")
                )
            except Exception:
                pass

            # Merge any other overrides into context (excluding contact fields)
            for k, v in (overrides or {}).items():
                if k in ("certificate_holder", "named_insured"):
                    continue
                context[k] = v

            # Handle certificate_holder via shared helper
            try:
                payload = overrides.get("certificate_holder") if isinstance(overrides, dict) else None
                resolved = resolve_contact_payload(payload)
                flatten_contact_to_context(context, "certificate_holder", resolved)
            except Exception:
                pass

            doc.render(context)
            out_buf = BytesIO()
            doc.save(out_buf)
            out_buf.seek(0)

            # Use plain formatted_name string for filename (not RichText from context)
            client_part = safe_filename_part(formatted_name) if formatted_name else ""
            policy_part = safe_filename_part(term.policy_number) if getattr(term, "policy_number", None) else ""

            start_part = ""
            try:
                if getattr(term, "start_date", None):
                    start_part = term.start_date.strftime("%Y%m%d")
            except Exception:
                pass

            filename_body_parts = [p for p in (client_part, policy_part, start_part) if p]
            suffix = datetime.utcnow().strftime("%Y%m%d%H%M%S")
            
            # Check if PDF output is requested
            output_format = request.args.get("format", "docx").lower()
            want_pdf = output_format == "pdf"
            
            if filename_body_parts:
                filename = f"Auto_Binder_{'_'.join(filename_body_parts)}.{'pdf' if want_pdf else 'docx'}"
            else:
                filename = f"Auto_Binder_{policy_part or term.id}_{suffix}.{'pdf' if want_pdf else 'docx'}"

            instance_dir = getattr(current_app, "instance_path", None) or os.path.join(os.path.dirname(current_app.root_path), "instance")
            docs_dir = os.path.join(instance_dir, "exported_certificates", str((client.customer_code if client else None) or (getattr(term, "client_customer_code", None) or "")))
            os.makedirs(docs_dir, exist_ok=True)
            file_path = os.path.join(docs_dir, filename)
            
            # If PDF requested, save docx to temp file first, then convert
            if want_pdf:
                import tempfile
                temp_docx = tempfile.NamedTemporaryFile(suffix=".docx", delete=False)
                temp_docx_path = temp_docx.name
                temp_docx.write(out_buf.getvalue())
                temp_docx.close()
                
                # Convert to PDF
                pdf_path = convert_docx_to_pdf(temp_docx_path, file_path)
                
                # Clean up temp docx
                try:
                    os.unlink(temp_docx_path)
                except Exception:
                    pass
                
                if not pdf_path:
                    return jsonify({
                        "error": "Failed to convert to PDF. Ensure LibreOffice or Microsoft Word is installed.",
                        "details": "Install LibreOffice from https://www.libreoffice.org/download/"
                    }), 500
            else:
                # Save docx directly
                with open(file_path, "wb") as f:
                    f.write(out_buf.getvalue())

            doc_id = None
            client_code = (client.customer_code if client else None) or (getattr(term, "client_customer_code", None) or "")
            try:
                with open(file_path, "wb") as f:
                    f.write(out_buf.getvalue())
                try:
                    res = db.session.execute(
                        text(
                            "INSERT INTO client_document (client_customer_code, policy_id, filename, original_filename, certificate_holder_name, certificate_holder_id, created_at) VALUES (:cc,:tid,:fn,:orig,:ch,:chid,:ts)"
                        ),
                        {
                            "cc": client_code,
                            "tid": term.id,
                            "fn": filename,
                            "orig": filename,
                            "ch": context.get("certificate_holder_name", ""),
                            "chid": None,
                            "ts": datetime.utcnow().isoformat(),
                        },
                    )
                    try:
                        doc_id = getattr(res, "lastrowid", None)
                    except Exception:
                        doc_id = None
                    if not doc_id:
                        try:
                            lid = db.session.execute(text("SELECT last_insert_rowid()")).fetchone()
                            doc_id = int(lid[0]) if lid else None
                        except Exception:
                            doc_id = None
                    try:
                        db.session.commit()
                    except Exception:
                        try:
                            db.session.rollback()
                        except Exception:
                            pass
                except Exception:
                    try:
                        db.session.rollback()
                    except Exception:
                        pass
            except Exception:
                try:
                    current_app.logger.exception("[EXPORT AUTO_BINDER] failed to save document copy")
                except Exception:
                    pass

            want_json = False
            try:
                if request.args.get("json") in ("1", "true", "yes"):
                    want_json = True
                accept = request.headers.get("Accept", "") or ""
                if "application/json" in accept:
                    want_json = True
            except Exception:
                want_json = False

            if want_json:
                download_url = None
                safe_client = client_code or "unknown"
                if doc_id:
                    try:
                        token = _make_public_token(int(doc_id), ttl_seconds=300)
                    except Exception:
                        token = None
                    download_url = make_download_url(doc_id, safe_client, token=token)
                return jsonify({"doc_id": doc_id, "filename": filename, "download_url": download_url})

            # Determine MIME type based on file extension
            if want_pdf:
                mimetype = "application/pdf"
            else:
                mimetype = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                
            return send_file(file_path, as_attachment=True, download_name=filename, mimetype=mimetype)
        except Exception as e:
            try:
                current_app.logger.exception("[EXPORT AUTO_BINDER] failed")
            except Exception:
                pass
            return jsonify({"error": "failed to render template", "details": str(e)}), 500


    @bp.route("/terms/<int:term_id>/export/liability_slip", methods=["GET", "POST"])
    def export_liability_slip(term_id):
        term = Term.query.get_or_404(term_id)
        try:
            cov_obj = CommercialCoverage.query.filter_by(policy_id=term.id).first()
            cov = cov_obj.to_dict() if cov_obj else {}
        except Exception:
            cov = {}

        try:
            client = Client.query.filter_by(customer_code=term.client_customer_code).first()
        except Exception:
            client = None

        # Lazy import docxtpl
        try:
            from docxtpl import DocxTemplate, RichText
        except Exception as e:
            return (
                jsonify({
                    "error": "docxtpl library is not installed. Run `pip install docxtpl`",
                    "details": str(e),
                }),
                500,
            )

        base_docs = os.path.join(os.path.dirname(__file__), "..", "docs")
        base_docs = os.path.normpath(base_docs)
        template_path = os.path.join(base_docs, "liability_slip.docx")
        if not os.path.exists(template_path):
            # Try choose_template fallback if templates vary
            tpl = choose_template(base_docs, ["liability_slip.docx"]) if "choose_template" in globals() else None
            template_path = tpl or template_path
        if not os.path.exists(template_path):
            return (
                jsonify({
                    "error": f"Template not found in {base_docs}. Please add liability_slip.docx"
                }),
                500,
            )

        try:
            doc = DocxTemplate(template_path)

            # Accept POST JSON overrides for template tokens (following home_binder pattern)
            overrides = request.get_json(silent=True) or {}

            # Build template context for liability_slip (following auto_binder pattern)
            formatted_name = format_client_name(client) if client else None
            # Wrap in RichText to prevent & escaping
            formatted_name_rich = RichText(formatted_name) if formatted_name else None
            context = {
                "client_name": formatted_name_rich,
                "insured_name": formatted_name_rich,
                "address1": getattr(client, "address1", None) or getattr(client, "address", ""),
                "address2": getattr(client, "address2", None) or "",
                "city": getattr(client, "city", None) or "",
                "province": getattr(client, "province", None) or "",
                "postal_code": getattr(client, "postal_code", None) or "",
                "policy_number": term.policy_number,
                "term_start_date": term.start_date.isoformat() if getattr(term, "start_date", None) else None,
                "term_expiry_date": term.expiry_date.isoformat() if getattr(term, "expiry_date", None) else None,
                "certificate_export_date": datetime.utcnow().date().isoformat(),
            }

            # Auto-specific tokens: allow overrides (following auto_binder pattern)
            try:
                context["vehicle_insured"] = overrides.get("vehicle_insured") if isinstance(overrides, dict) else ""
                context["VIN"] = overrides.get("VIN") if isinstance(overrides, dict) else ""
                context["auto_liability"] = overrides.get("auto_liability") if isinstance(overrides, dict) else ""
                context["auto_collision"] = overrides.get("auto_collision") if isinstance(overrides, dict) else ""
                context["auto_comprehensive"] = overrides.get("auto_comprehensive") if isinstance(overrides, dict) else ""
                context["other_coverages"] = overrides.get("other_coverages") if isinstance(overrides, dict) else ""
                context["insurance_company"] = (
                    overrides.get("insurance_company")
                    if isinstance(overrides, dict) and overrides.get("insurance_company") is not None
                    else (getattr(term, "insurance_company", "") or "")
                )
            except Exception:
                pass

            # Merge any other overrides into context (excluding contact fields)
            for k, v in (overrides or {}).items():
                if k in ("certificate_holder", "named_insured"):
                    continue
                context[k] = v

            # Handle certificate_holder via shared helper
            try:
                payload = overrides.get("certificate_holder") if isinstance(overrides, dict) else None
                resolved = resolve_contact_payload(payload)
                flatten_contact_to_context(context, "certificate_holder", resolved)
            except Exception:
                pass

            doc.render(context)
            out_buf = BytesIO()
            doc.save(out_buf)
            out_buf.seek(0)

            # Use plain formatted_name string for filename (not RichText from context)
            client_part = safe_filename_part(formatted_name) if formatted_name else ""
            vehicle_insured_part = safe_filename_part(context.get("vehicle_insured", "")) if context.get("vehicle_insured") else ""
            
            filename_body_parts = [p for p in (client_part, vehicle_insured_part) if p]
            if filename_body_parts:
                filename = f"Liability_Slip_{'_'.join(filename_body_parts)}.docx"
            else:
                policy_part = safe_filename_part(term.policy_number) if getattr(term, "policy_number", None) else ""
                suffix = datetime.utcnow().strftime("%Y%m%d%H%M%S")
                filename = f"Liability_Slip_{policy_part or term.id}_{suffix}.docx"

            instance_dir = getattr(current_app, "instance_path", None) or os.path.join(os.path.dirname(current_app.root_path), "instance")
            docs_dir = os.path.join(instance_dir, "exported_certificates", str((client.customer_code if client else None) or (getattr(term, "client_customer_code", None) or "")))
            os.makedirs(docs_dir, exist_ok=True)
            file_path = os.path.join(docs_dir, filename)

            doc_id = None
            client_code = (client.customer_code if client else None) or (getattr(term, "client_customer_code", None) or "")
            try:
                with open(file_path, "wb") as f:
                    f.write(out_buf.getvalue())
                try:
                    res = db.session.execute(
                        text(
                            "INSERT INTO client_document (client_customer_code, policy_id, filename, original_filename, certificate_holder_name, certificate_holder_id, created_at) VALUES (:cc,:tid,:fn,:orig,:ch,:chid,:ts)"
                        ),
                        {
                            "cc": client_code,
                            "tid": term.id,
                            "fn": filename,
                            "orig": filename,
                            "ch": context.get("certificate_holder_name", ""),
                            "chid": None,
                            "ts": datetime.utcnow().isoformat(),
                        },
                    )
                    try:
                        doc_id = getattr(res, "lastrowid", None)
                    except Exception:
                        doc_id = None
                    if not doc_id:
                        try:
                            lid = db.session.execute(text("SELECT last_insert_rowid()")).fetchone()
                            doc_id = int(lid[0]) if lid else None
                        except Exception:
                            doc_id = None
                    try:
                        db.session.commit()
                    except Exception:
                        try:
                            db.session.rollback()
                        except Exception:
                            pass
                except Exception:
                    try:
                        db.session.rollback()
                    except Exception:
                        pass
            except Exception:
                try:
                    current_app.logger.exception("[EXPORT LIABILITY_SLIP] failed to save document copy")
                except Exception:
                    pass

            want_json = False
            try:
                if request.args.get("json") in ("1", "true", "yes"):
                    want_json = True
                accept = request.headers.get("Accept", "") or ""
                if "application/json" in accept:
                    want_json = True
            except Exception:
                want_json = False

            if want_json:
                download_url = None
                safe_client = client_code or "unknown"
                if doc_id:
                    try:
                        token = _make_public_token(int(doc_id), ttl_seconds=300)
                    except Exception:
                        token = None
                    download_url = make_download_url(doc_id, safe_client, token=token)
                return jsonify({"doc_id": doc_id, "filename": filename, "download_url": download_url})

            return send_file(file_path, as_attachment=True, download_name=filename,
                             mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        except Exception as e:
            try:
                current_app.logger.exception("[EXPORT LIABILITY_SLIP] failed")
            except Exception:
                pass
            return jsonify({"error": "failed to render template", "details": str(e)}), 500


    # Client document management endpoints (moved from app.py)
    @bp.route("/clients/<string:customer_code>/documents", methods=["GET"])
    def api_client_documents(customer_code):
        from flask import g
        # Require authentication (g.current_user populated by app.before_request)
        if not getattr(g, "current_user", None):
            return jsonify({"error": "authentication_required"}), 401
        if not customer_code or customer_code in ("null", "undefined"):
            return jsonify({"error": "invalid customer_code"}), 400
        try:
            rows = db.session.execute(
                text(
                    "SELECT id, client_customer_code, policy_id, filename, original_filename, certificate_holder_name, created_at FROM client_document WHERE client_customer_code = :cc ORDER BY created_at DESC"
                ),
                {"cc": customer_code},
            ).fetchall()
            out = []
            for r in rows:
                try:
                    rec = dict(r._mapping) if hasattr(r, "_mapping") else dict(r)
                except Exception:
                    try:
                        rec = {k: r[k] for k in r.keys()}
                    except Exception:
                        rec = {i: r[i] for i in range(len(r))}
                out.append(
                    {
                        "id": rec.get("id"),
                        "term_id": rec.get("policy_id"),  # Kept as term_id for frontend compatibility
                        "filename": rec.get("filename"),
                        "original_filename": rec.get("original_filename"),
                        "certificate_holder_name": rec.get("certificate_holder_name"),
                        "created_at": rec.get("created_at"),
                    }
                )
            return jsonify(out)
        except Exception as e:
            try:
                current_app.logger.exception("[API CLIENT DOCUMENTS] list failed")
            except Exception:
                pass
            return jsonify({"error": str(e)}), 500


    @bp.route("/clients/<string:customer_code>/documents/<int:doc_id>", methods=["GET"])
    def api_client_document_download(customer_code, doc_id):
        # Allow short-lived public token downloads (bypass JWT) or require valid JWT
        if not customer_code or customer_code in ("null", "undefined"):
            return jsonify({"error": "invalid customer_code"}), 400
        try:
            # Check public token first
            public_token = request.args.get("public_token")
            token_ok = False
            if public_token:
                try:
                    valid_doc = _validate_public_token(public_token)
                    if valid_doc and int(valid_doc) == int(doc_id):
                        token_ok = True
                except Exception:
                    token_ok = False

            # If no valid public token, require JWT in Authorization header
            if not token_ok:
                auth = request.headers.get("Authorization", "")
                if not auth:
                    return jsonify({"error": "missing_authorization"}), 401
                parts = auth.split(None, 1)
                if len(parts) < 2:
                    return jsonify({"error": "missing_authorization"}), 401
                scheme = parts[0].lower()
                if scheme != "bearer":
                    return jsonify({"error": "missing_authorization"}), 401
                token = parts[1].strip()
                if not token:
                    return jsonify({"error": "missing_authorization"}), 401
                data = decode_token(token)
                if isinstance(data, dict) and data.get("error"):
                    return jsonify({"error": data.get("error")}), 401
                # attach subject to flask.g for handlers to use
                from flask import g

                g.current_user = data.get("sub")

            row = db.session.execute(
                text(
                    "SELECT id, client_customer_code, policy_id, filename, original_filename, created_at FROM client_document WHERE id = :id AND client_customer_code = :cc"
                ),
                {"id": doc_id, "cc": customer_code},
            ).fetchone()
            if not row:
                return jsonify({"error": "not found"}), 404
            try:
                rec = dict(row._mapping) if hasattr(row, "_mapping") else dict(row)
            except Exception:
                try:
                    rec = {k: row[k] for k in row.keys()}
                except Exception:
                    rec = {i: row[i] for i in range(len(row))}

            instance_dir = getattr(current_app, "instance_path", None) or os.path.join(os.path.dirname(current_app.root_path), "instance")
            docs_dir = os.path.join(instance_dir, "exported_certificates", str(customer_code))
            file_path = os.path.join(docs_dir, rec.get("filename"))
            if not os.path.exists(file_path):
                return jsonify({"error": "file not found on disk"}), 404
            return send_file(file_path, as_attachment=True, download_name=rec.get("original_filename") or rec.get("filename"), mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        except Exception as e:
            try:
                current_app.logger.exception("[API CLIENT DOCUMENTS] download failed")
            except Exception:
                pass
            return jsonify({"error": str(e)}), 500


    @bp.route("/clients/<string:customer_code>/documents/<int:doc_id>", methods=["DELETE"])
    def api_client_document_delete(customer_code, doc_id):
        from flask import g
        if not getattr(g, "current_user", None):
            return jsonify({"error": "authentication_required"}), 401
        if not customer_code or customer_code in ("null", "undefined"):
            return jsonify({"error": "invalid customer_code"}), 400
        try:
            row = db.session.execute(
                text(
                    "SELECT id, client_customer_code, policy_id, filename FROM client_document WHERE id = :id AND client_customer_code = :cc"
                ),
                {"id": doc_id, "cc": customer_code},
            ).fetchone()
            if not row:
                return jsonify({"error": "not found"}), 404
            try:
                rec = dict(row._mapping) if hasattr(row, "_mapping") else dict(row)
            except Exception:
                try:
                    rec = {k: row[k] for k in row.keys()}
                except Exception:
                    rec = {i: row[i] for i in range(len(row))}

            instance_dir = getattr(current_app, "instance_path", None) or os.path.join(os.path.dirname(current_app.root_path), "instance")
            docs_dir = os.path.join(instance_dir, "exported_certificates", str(customer_code))
            file_path = os.path.join(docs_dir, rec.get("filename"))
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
            except Exception:
                try:
                    current_app.logger.exception("[API CLIENT DOCUMENTS] failed removing file")
                except Exception:
                    pass

            try:
                db.session.execute(
                    text(
                        "DELETE FROM client_document WHERE id = :id AND client_customer_code = :cc"
                    ),
                    {"id": doc_id, "cc": customer_code},
                )
                db.session.commit()
            except Exception:
                try:
                    db.session.rollback()
                except Exception:
                    pass
            return jsonify({"status": "deleted"})
        except Exception as e:
            try:
                current_app.logger.exception("[API CLIENT DOCUMENTS] delete failed")
            except Exception:
                pass
            return jsonify({"error": str(e)}), 500


    @bp.route("/clients/<string:customer_code>/documents/<int:doc_id>/pdf", methods=["GET"])
    def api_client_document_pdf(customer_code, doc_id):
        from flask import g
        if not getattr(g, "current_user", None):
            return jsonify({"error": "authentication_required"}), 401
        if not customer_code or customer_code in ("null", "undefined"):
            return jsonify({"error": "invalid customer_code"}), 400
        try:
            row = db.session.execute(
                text(
                    "SELECT id, client_customer_code, policy_id, filename, original_filename, created_at FROM client_document WHERE id = :id AND client_customer_code = :cc"
                ),
                {"id": doc_id, "cc": customer_code},
            ).fetchone()
            if not row:
                return jsonify({"error": "not found"}), 404
            try:
                rec = dict(row._mapping) if hasattr(row, "_mapping") else dict(row)
            except Exception:
                try:
                    rec = {k: row[k] for k in row.keys()}
                except Exception:
                    rec = {i: row[i] for i in range(len(row))}

            instance_dir = getattr(current_app, "instance_path", None) or os.path.join(os.path.dirname(current_app.root_path), "instance")
            docs_dir = os.path.join(instance_dir, "exported_certificates", str(customer_code))
            file_path = os.path.join(docs_dir, rec.get("filename"))
            if not os.path.exists(file_path):
                return jsonify({"error": "file not found on disk"}), 404

            try:
                pdf_bytes = convert_docx_to_pdf(file_path)
            except Exception as e:
                try:
                    current_app.logger.exception("PDF conversion failed")
                except Exception:
                    pass
                return jsonify({"error": "PDF conversion failed", "detail": str(e)}), 500

            pdf_name = (
                rec.get("original_filename")
                or rec.get("filename")
                or f"certificate_{doc_id}.docx"
            ).replace(".docx", ".pdf")
            return Response(
                pdf_bytes,
                mimetype="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="{pdf_name}"'},
            )
        except Exception as e:
            try:
                current_app.logger.exception("[API CLIENT DOCUMENTS] pdf failed")
            except Exception:
                pass
            return jsonify({"error": str(e)}), 500


    try:
        pass
    except Exception:
        pass

    @bp.route(
        "/terms/<int:term_id>/export/home_binder",
        methods=["GET", "POST", "OPTIONS"],
    )
    def export_home_binder(term_id):
        # Support preflight
        if request.method == "OPTIONS":
            resp = make_response("")
            resp.status_code = 200
            return resp

        # Import at top of function to avoid UnboundLocalError
        try:
            from docxtpl import DocxTemplate, RichText
        except Exception:
            return jsonify({"message": "docxtpl_not_installed"}), 500

        term = Term.query.get(term_id)
        if not term:
            return jsonify({"message": "term_not_found"}), 404

        client_code = getattr(term, "client_customer_code", "") or ""
        client = None
        if client_code:
            try:
                client = Client.query.filter_by(customer_code=client_code).first()
            except Exception:
                client = None

        overrides = request.get_json(silent=True) or {}

        # Build template context for home_binder
        ctx = {}
        ctx["policy_number"] = term.policy_number or ""
        ctx["start_date"] = term.start_date.isoformat() if getattr(term, "start_date", None) else ""
        ctx["expiry_date"] = term.expiry_date.isoformat() if getattr(term, "expiry_date", None) else ""
        ctx["address1"] = getattr(client, "address1", "") or getattr(client, "address", "") or ""
        ctx["address2"] = getattr(client, "address2", "") or ""
        ctx["city"] = getattr(client, "city", "") or ""
        ctx["province"] = getattr(client, "province", "") or ""
        ctx["postal_code"] = getattr(client, "postal_code", "") or ""
        formatted_name = format_client_name(client) if client else ""
        # Wrap in RichText to prevent & escaping
        formatted_name_rich = RichText(formatted_name) if formatted_name else ""
        ctx["client_name"] = formatted_name_rich
        ctx["insured_name"] = formatted_name_rich

        # Home-specific tokens: allow overrides
        try:
            ctx["home_value"] = overrides.get("home_value") if isinstance(overrides, dict) else ""
            ctx["home_liability"] = overrides.get("home_liability") if isinstance(overrides, dict) else ""
            ctx["other_coverages"] = overrides.get("other_coverages") if isinstance(overrides, dict) else ""
            ctx["insurance_company"] = (
                overrides.get("insurance_company")
                if isinstance(overrides, dict) and overrides.get("insurance_company") is not None
                else (getattr(term, "insurance_company", "") or "")
            )
        except Exception:
            pass

        # Merge any other overrides into context
        for k, v in (overrides or {}).items():
            if k in ("certificate_holder",):
                continue
            ctx[k] = v

        # Handle certificate holder via shared helper
        cert_holder_id = None
        cert_holder_name = None
        try:
            if "certificate_holder" in (overrides or {}):
                ch = overrides.get("certificate_holder")
                resolved = resolve_contact_payload(ch)
                if isinstance(resolved, dict):
                    cert_holder_id = int(resolved.get("id")) if resolved.get("id") else None
                    cert_holder_name = resolved.get("name") or None
                    # populate context address/name fields
                    flatten_contact_to_context(ctx, "certificate_holder", resolved)
                else:
                    # if payload was an id, try to fetch
                    try:
                        cid = int(ch)
                        row = db.session.execute(text("SELECT name, address1, address2, city, province, postal_code FROM contacts WHERE id = :id"), {"id": cid}).fetchone()
                        if row:
                            ctx["certificate_holder_name"] = row[0] or ctx.get("certificate_holder_name", "")
                            ctx["certificate_holder_address1"] = row[1] or ""
                            ctx["certificate_holder_address2"] = row[2] or ""
                            ctx["certificate_holder_city"] = row[3] or ""
                            ctx["certificate_holder_province"] = row[4] or ""
                            ctx["certificate_holder_postal_code"] = row[5] or ""
                            cert_holder_id = cid
                            cert_holder_name = row[0]
                    except Exception:
                        pass
        except Exception:
            pass

        # Ensure keys exist
        ctx.setdefault("certificate_holder_name", cert_holder_name or "")
        ctx.setdefault("certificate_holder_address1", "")
        ctx.setdefault("certificate_holder_address2", "")
        ctx.setdefault("certificate_holder_city", "")
        ctx.setdefault("certificate_holder_province", "")
        ctx.setdefault("certificate_holder_postal_code", "")
        if cert_holder_id:
            ctx["certificate_holder_id"] = cert_holder_id

        # Export timestamp for templates: MM/DD/YYYY
        try:
            ctx["certificate_export_date"] = datetime.utcnow().strftime("%m/%d/%Y")
        except Exception:
            ctx["certificate_export_date"] = ""

        # Render template
        tpl_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "home_binder.docx")
        tpl_path = os.path.normpath(tpl_path)
        if not os.path.exists(tpl_path):
            return (
                jsonify({"message": "template_not_found", "template": tpl_path}),
                500,
            )

        try:
            tpl = DocxTemplate(tpl_path)
            tpl.render(ctx)
            buf = BytesIO()
            tpl.save(buf)
            buf.seek(0)
        except Exception as e:
            try:
                current_app.logger.exception("Error rendering home_binder template")
            except Exception:
                pass
            return jsonify({"message": "render_error", "error": str(e)}), 500

        # Save file
        instance_dir = getattr(current_app, "instance_path", None) or os.path.join(os.path.dirname(current_app.root_path), "instance")
        docs_dir = os.path.join(instance_dir, "exported_certificates", str(client_code or "unknown"))
        try:
            os.makedirs(docs_dir, exist_ok=True)
        except Exception:
            pass

        # Use plain formatted_name string for filename (not RichText from ctx)
        name_part = safe_filename_part(formatted_name or "")
        policy_part = safe_filename_part(str(ctx.get("policy_number") or ""))
        start_part = ""
        if term.start_date:
            try:
                start_part = term.start_date.strftime("%Y%m%d")
            except Exception:
                pass
        
        body_parts = [p for p in (name_part, policy_part, start_part) if p]
        if body_parts:
            filename = f"Home_Binder_{'_'.join(body_parts)}.docx"
        else:
            filename = f"Home_Binder_{term_id}_{int(time.time())}.docx"

        out_path = os.path.join(docs_dir, filename)
        try:
            if os.path.exists(out_path):
                suffix = datetime.utcnow().strftime("%Y%m%d%H%M%S")
                base, ext = os.path.splitext(filename)
                filename = f"{base}_{suffix}{ext}"
                out_path = os.path.join(docs_dir, filename)
            with open(out_path, "wb") as f:
                f.write(buf.read())
        except Exception as e:
            try:
                current_app.logger.exception("Error saving generated home_binder")
            except Exception:
                pass
            return jsonify({"message": "save_error", "error": str(e)}), 500

        # Insert client_document metadata
        try:
            params = {
                "client_customer_code": client_code,
                "policy_id": term_id,
                "filename": filename,
                "original_filename": filename,
                "certificate_holder_name": cert_holder_name or ctx.get("certificate_holder_name"),
                "certificate_holder_id": cert_holder_id or ctx.get("certificate_holder_id"),
            }
            doc_id = None
            try:
                res = db.session.execute(
                    text(
                        "INSERT INTO client_document (client_customer_code, policy_id, filename, original_filename, certificate_holder_name, certificate_holder_id, created_at) VALUES (:client_customer_code, :policy_id, :filename, :original_filename, :certificate_holder_name, :certificate_holder_id, :ts)"
                    ),
                    {**params, "ts": datetime.utcnow().isoformat()},
                )
                try:
                    doc_id = getattr(res, "lastrowid", None)
                except Exception:
                    doc_id = None
                if not doc_id:
                    try:
                        cur = getattr(res, "cursor", None)
                        if cur is not None and hasattr(cur, "lastrowid"):
                            doc_id = cur.lastrowid
                    except Exception:
                        doc_id = None
            except Exception:
                res = None

            try:
                db.session.commit()
            except Exception:
                try:
                    db.session.rollback()
                except Exception:
                    pass

            if not doc_id:
                try:
                    lid = db.session.execute(text("SELECT last_insert_rowid()")).fetchone()
                    doc_id = int(lid[0]) if lid else None
                except Exception:
                    doc_id = None
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass
            doc_id = None

        # produce absolute download_url
        safe_client = client_code or "unknown"
        download_url = None
        if doc_id:
            try:
                token = _make_public_token(int(doc_id), ttl_seconds=300)
            except Exception:
                token = None
            download_url = make_download_url(doc_id, safe_client, token=token)

        return jsonify({"doc_id": doc_id, "filename": filename, "download_url": download_url})


    @bp.route("/clients/<string:client_code>/documents/<int:doc_id>", methods=["GET"])
    def public_document_download(client_code, doc_id):
        # If a public_token is present, validate it before serving
        token = request.args.get("public_token")
        if token:
            valid = _validate_public_token(token)
            if not valid or int(valid) != int(doc_id):
                return jsonify({"error": "invalid or expired token"}), 403

        # Look up filename from client_document table
        try:
            row = db.session.execute(
                text("SELECT filename FROM client_document WHERE id = :id AND client_customer_code = :cc"),
                {"id": doc_id, "cc": client_code},
            ).fetchone()
            if not row:
                return jsonify({"error": "document not found"}), 404
            filename = row[0]
        except Exception:
            return jsonify({"error": "document not found"}), 404

        instance_dir = getattr(current_app, "instance_path", None) or os.path.join(os.path.dirname(current_app.root_path), "instance")
        file_path = os.path.join(instance_dir, "exported_certificates", str(client_code), filename)
        if not os.path.exists(file_path):
            return jsonify({"error": "file missing on server"}), 404
        return send_file(file_path, as_attachment=True, download_name=filename,
                         mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")

    # Compatibility alias for older frontend path `/export/certificate`
    try:
        bp.add_url_rule("/terms/<int:term_id>/export/certificate", endpoint="export_certificate_alias", view_func=export_commercial_certificate, methods=["GET", "POST"])
    except Exception:
        pass

    app.register_blueprint(bp, url_prefix="/api")


