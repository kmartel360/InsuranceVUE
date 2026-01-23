"""
Documents blueprint for certificate generation and document management.
Handles exports for commercial certificates, auto binders, home binders, and liability slips.
"""
import os
import time
import hmac
import hashlib
import base64
from io import BytesIO
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app, send_file, make_response, Response
from sqlalchemy import text

from models import db, Client, Policy, CommercialCoverage, InsuranceCompany
from app.utils.settings_service import SettingsService
from .export_utils import (
    resolve_contact_payload,
    flatten_contact_to_context,
    safe_filename_part,
    choose_template,
    make_download_url,
    format_client_name,
    convert_docx_to_pdf,
)

documents_bp = Blueprint("documents", __name__, url_prefix='/api')


def _make_public_token(doc_id, ttl_seconds=86400):
    """
    Generate a short-lived public token for document downloads.
    
    Args:
        doc_id: Document ID
        ttl_seconds: Time to live in seconds (default 24 hours)
        
    Returns:
        Base64-encoded token string, or None on error
    """
    try:
        secret = str(current_app.config.get("SECRET_KEY", "dev-secret-change-me")).encode()
        expiry = int(time.time()) + int(ttl_seconds)
        msg = f"{doc_id}:{expiry}".encode()
        sig = hmac.new(secret, msg, hashlib.sha256).hexdigest()
        token = base64.urlsafe_b64encode(f"{doc_id}:{expiry}:{sig}".encode()).decode()
        return token
    except Exception:
        return None


def _validate_public_token(token):
    """
    Validate a public token and return the document ID if valid.
    
    Args:
        token: Token string to validate
        
    Returns:
        Document ID if valid, None otherwise
    """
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


@documents_bp.route("/terms/<int:term_id>/export/commercial_certificate", methods=["GET", "POST"])
def export_commercial_certificate(term_id):
    """Generate commercial certificate of liability for a policy term."""
    from sqlalchemy.orm import joinedload
    policy = Policy.query.options(joinedload(Policy.insurance_company_rel)).get_or_404(term_id)
    
    # Load coverage
    cov_obj = CommercialCoverage.query.filter_by(policy_id=policy.id).first()
    if not cov_obj:
        current_app.logger.warning(f"No commercial coverage found for policy {policy.id}")
        return {"error": "No commercial coverage found for this policy"}, 404

    try:
        client = Client.query.filter_by(customer_code=policy.client_customer_code).first()
    except Exception:
        client = None

    # Lazy import docxtpl
    try:
        from docxtpl import DocxTemplate, RichText
    except Exception as e:
        return jsonify({
            "error": "docxtpl library is not installed. Run `pip install docxtpl`",
            "details": str(e),
        }), 500

    # Locate template using settings
    template_base = SettingsService.get('template_base_path', 'docs', 'documents')
    base_docs = os.path.join(current_app.root_path, "..", template_base)
    base_docs = os.path.normpath(base_docs)
    
    # Get template filename from settings
    template_filename = SettingsService.get('commercial_certificate_template', 'certifcateofliability.docx', 'certificates')
    template_path = choose_template(
        base_docs,
        [
            template_filename,
            "certifcateofliability_repaired.docx",
            "certifcateofliability_fixed.docx",
            "certifcateofliability.docx",
        ],
    )
    if not template_path:
        return jsonify({
            "error": f"Template not found in {base_docs}. Please add the certificate template."
        }), 500

    try:
        doc = DocxTemplate(template_path)
        overrides = request.get_json(silent=True) or {}

        # Log what we received
        current_app.logger.info(f"Commercial cert export - Policy ID: {term_id}")
        current_app.logger.info(f"Coverage object found: {cov_obj is not None}")

        formatted_name = format_client_name(client) if client else None
        formatted_name_rich = RichText(formatted_name) if formatted_name else None
        
        # Get insurance company name from policy relationship
        insurance_company_name = ""
        if policy.insurance_company_rel:
            insurance_company_name = policy.insurance_company_rel.name or ""
            current_app.logger.info(f"Insurance company: {insurance_company_name}")
        
        # Extract data from JSON fields - access model attributes directly
        liability_data = cov_obj.liability_data or {}
        additional_coverages = cov_obj.additional_coverages or {}
        deductibles = additional_coverages.get("deductibles") or {}
        checkboxes = additional_coverages.get("checkboxes") or {}
        
        current_app.logger.info(f"Liability data keys: {list(liability_data.keys()) if liability_data else 'Empty'}")
        current_app.logger.info(f"Additional coverages keys: {list(additional_coverages.keys()) if additional_coverages else 'Empty'}")
        current_app.logger.info(f"Checkboxes: {checkboxes}")
        
        context = {
            "client_name": formatted_name_rich,
            "insured_name": formatted_name_rich,
            "address1": getattr(client, "address1", None) or getattr(client, "address", ""),
            "address2": getattr(client, "address2", None) or "",
            "city": getattr(client, "city", None) or "",
            "province": getattr(client, "province", None) or "",
            "postal_code": getattr(client, "postal_code", None) or "",
            "policy_number": policy.policy_number,
            "insurance_company": insurance_company_name,
            "term_start_date": policy.start_date.isoformat() if getattr(policy, "start_date", None) else None,
            "term_expiry_date": policy.expiry_date.isoformat() if getattr(policy, "expiry_date", None) else None,
            "certificate_export_date": datetime.utcnow().date().isoformat(),
            # Liability coverage fields
            "general_aggregate": liability_data.get("general_aggregate", ""),
            "each_occurrence": liability_data.get("each_occurrence", ""),
            "products_and_completed_operations_aggregate": liability_data.get("products_and_completed_operations_aggregate", ""),
            "productions_and_completed_operations": liability_data.get("products_and_completed_operations_aggregate", ""),
            "personal_and_advertising_injury_liability": liability_data.get("personal_and_advertising_injury_liability", ""),
            "medical_payments": liability_data.get("medical_payments", ""),
            "tenants_legal_liability": liability_data.get("tenants_legal_liability", ""),
            "non_owned_automobiles": liability_data.get("non_owned_automobiles", ""),
            "hired_automobiles": liability_data.get("hired_automobiles", ""),
            # Deductible fields
            "each_occurrence_deductible": deductibles.get("each_occurrence_deductible", ""),
            "products_and_completed_operations_aggregate_deductible": deductibles.get("products_and_completed_operations_aggregate_deductible", ""),
            "personal_and_advertising_injury_liability_deductible": deductibles.get("personal_and_advertising_injury_liability_deductible", ""),
            "tenants_legal_liability_deductible": deductibles.get("tenants_legal_liability_deductible", ""),
            "non_owned_automobiles_deductible": deductibles.get("non_owned_automobiles_deductible", ""),
            "hired_automobiles_deductible": deductibles.get("hired_automobiles_deductible", ""),
            # Required fields
            "description_of_operations": cov_obj.description_of_operations or "",
        }
        
        # Extract excess_liability
        excess_liability = additional_coverages.get("excess_liability") or {}
        if excess_liability:
            context["excess_liability_amount"] = excess_liability.get("amount", "")
            context["excess_liability_insurance_company"] = excess_liability.get("insurance_company", "")
            context["excess_liability_start"] = excess_liability.get("start_date", "")
            context["excess_liability_end"] = excess_liability.get("end_date", "")
        else:
            context["excess_liability_amount"] = ""
            context["excess_liability_insurance_company"] = ""
            context["excess_liability_start"] = ""
            context["excess_liability_end"] = ""
        
        # Add excess liability checkbox based on whether amount exists
        context["chk_excess_liability"] = "☑" if context["excess_liability_amount"] else "☐"
        
        # Certificate-specific description
        body = request.get_json(silent=True) or {}
        if isinstance(body, dict):
            context["certificate_specific_description"] = body.get("certificate_specific_operations", "")
        else:
            context["certificate_specific_description"] = ""

        # Handle certificate holder
        try:
            certificate_holder_id = None
            payload = body.get("certificate_holder") if isinstance(body, dict) else None
            resolved = resolve_contact_payload(payload)
            flatten_contact_to_context(context, "certificate_holder", resolved)
            if resolved and hasattr(resolved, 'id'):
                certificate_holder_id = resolved.id
                current_app.logger.info(f"Certificate holder resolved: {resolved.name}")
            else:
                current_app.logger.info("Certificate holder not resolved")
        except Exception as e:
            current_app.logger.error(f"Certificate holder error: {e}")
            flatten_contact_to_context(context, "certificate_holder", None)

        # Handle named insured
        try:
            named_insured_id = None
            payload = body.get("named_insured") if isinstance(body, dict) else None
            resolved_named = resolve_contact_payload(payload)
            flatten_contact_to_context(context, "named_insured", resolved_named)
            if resolved_named and hasattr(resolved_named, 'id'):
                named_insured_id = resolved_named.id
                current_app.logger.info(f"Named insured resolved: {resolved_named.name}")
            else:
                current_app.logger.info("Named insured not resolved")
        except Exception as e:
            current_app.logger.error(f"Named insured error: {e}")
            flatten_contact_to_context(context, "named_insured", None)

        # Generate checkboxes from checkboxes dict
        # The checkboxes dict already has keys like "chk_general_aggregate": true/false
        for checkbox_key, checkbox_value in checkboxes.items():
            # Check if this is already a chk_ prefixed key
            if checkbox_key.startswith("chk_"):
                context[checkbox_key] = "☑" if checkbox_value else "☐"
        
        # Allow overrides to replace checkbox values
        for key, value in overrides.items():
            if key.startswith("chk_"):
                context[key] = value

        current_app.logger.info(f"Final context sample - insurance_company: {context.get('insurance_company', 'NOT FOUND')}")
        current_app.logger.info(f"Final context sample - general_aggregate: {context.get('general_aggregate', 'NOT FOUND')}")
        current_app.logger.info(f"Final context sample - certificate_holder_name: {context.get('certificate_holder_name', 'NOT FOUND')}")
        current_app.logger.info(f"Final context sample - named_insured_name: {context.get('named_insured_name', 'NOT FOUND')}")

        doc.render(context)
        out_buf = BytesIO()
        doc.save(out_buf)
        out_buf.seek(0)

        # Generate filename
        client_part = safe_filename_part(formatted_name) if formatted_name else ""
        policy_part = safe_filename_part(policy.policy_number) if getattr(policy, "policy_number", None) else ""
        cert_holder_part = safe_filename_part(context.get("certificate_holder_name", "")) if context.get("certificate_holder_name") else ""
        
        filename_body_parts = [p for p in (client_part, policy_part, cert_holder_part) if p]
        suffix = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        if filename_body_parts:
            filename = f"Commercial_Certificate_{'_'.join(filename_body_parts)}_{suffix}.docx"
        else:
            filename = f"Commercial_Certificate_{term_id}_{suffix}.docx"

        # Save file using settings
        storage_base = SettingsService.get('storage_base_path', 'docs', 'documents')
        docs_folder = SettingsService.get('client_documents_folder', 'clientdocuments', 'documents')
        base_docs = os.path.join(current_app.root_path, "..", storage_base)
        base_docs = os.path.normpath(base_docs)
        
        # Build path: storage_base/docs_folder/customer_code/policy_or_general/
        client_code = str((client.customer_code if client else None) or (getattr(policy, "client_customer_code", None) or ""))
        policy_folder = str(term_id) if term_id else 'general'
        docs_dir = os.path.join(base_docs, docs_folder, client_code, policy_folder)
        os.makedirs(docs_dir, exist_ok=True)
        file_path = os.path.join(docs_dir, filename)
        
        with open(file_path, "wb") as f:
            f.write(out_buf.read())

        # Save document metadata using Document model
        from models import Document, DocumentCategory
        doc_id = None
        client_code = (client.customer_code if client else None) or (getattr(policy, "client_customer_code", None) or "")
        try:
            # Get category name from settings
            cat_name = SettingsService.get('commercial_certificate_category_name', 'COMMERCIAL CERTIFICATE', 'certificates')
            category = DocumentCategory.query.filter_by(name=cat_name).first()
            if not category:
                current_app.logger.warning(f"{cat_name} category not found, creating document without category")
            
            # Create document record
            document = Document(
                filename=filename,
                stored_filename=filename,
                file_path=os.path.relpath(file_path, os.path.join(current_app.root_path, "..")),
                file_size=os.path.getsize(file_path),
                mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                client_customer_code=client_code,
                policy_id=term_id,
                document_category_id=category.id if category else None,
                notes=f"Certificate holder: {context.get('certificate_holder_name', 'N/A')}",
                uploaded_by="system"
            )
            db.session.add(document)
            db.session.commit()
            doc_id = document.id
            current_app.logger.info(f"Document saved with ID: {doc_id}, Category: COMMERCIAL CERTIFICATE")
        except Exception as e:
            current_app.logger.error(f"Failed to save document metadata: {e}")
            db.session.rollback()

        # Check if JSON response is requested
        want_json = False
        try:
            accept = request.headers.get('Accept', '')
            if 'application/json' in accept:
                want_json = True
        except Exception:
            pass

        if want_json:
            # Generate download URL with token
            token = _make_public_token(doc_id) if doc_id else None
            download_url = make_download_url(doc_id, client_code, token=token) if doc_id else None
            
            return jsonify({
                "doc_id": doc_id,
                "filename": filename,
                "download_url": download_url
            })

        return send_file(file_path, as_attachment=True, download_name=filename,
                         mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    except Exception as e:
        current_app.logger.exception("Error generating commercial certificate")
        return jsonify({"error": "Failed to generate certificate", "details": str(e)}), 500


# Compatibility alias for older API calls
@documents_bp.route("/terms/<int:term_id>/export/certificate", methods=["GET", "POST"])
def export_certificate_alias(term_id):
    """Alias for commercial certificate export."""
    return export_commercial_certificate(term_id)


@documents_bp.route("/terms/<int:term_id>/export/auto_binder", methods=["GET", "POST"])
def export_auto_binder(term_id):
    """Generate auto binder document for a policy term."""
    from sqlalchemy.orm import joinedload
    policy = Policy.query.options(joinedload(Policy.insurance_company_rel)).get_or_404(term_id)
    
    try:
        client = Client.query.filter_by(customer_code=policy.client_customer_code).first()
    except Exception:
        client = None

    # Lazy import docxtpl
    try:
        from docxtpl import DocxTemplate, RichText
    except Exception as e:
        return jsonify({
            "error": "docxtpl library is not installed. Run `pip install docxtpl`",
            "details": str(e),
        }), 500

    base_docs = os.path.join(current_app.root_path, "..", "docs")
    base_docs = os.path.normpath(base_docs)
    template_path = os.path.join(base_docs, "auto_binder.docx")
    if not os.path.exists(template_path):
        return jsonify({
            "error": f"Template not found: {template_path}. Please add auto_binder.docx"
        }), 500

    try:
        doc = DocxTemplate(template_path)
        overrides = request.get_json(silent=True) or {}

        formatted_name = format_client_name(client) if client else None
        formatted_name_rich = RichText(formatted_name) if formatted_name else None
        
        # Get insurance company name from relationship
        insurance_company_name = ""
        if policy.insurance_company_rel:
            insurance_company_name = policy.insurance_company_rel.name or ""
        
        context = {
            "client_name": formatted_name_rich,
            "insured_name": formatted_name_rich,
            "address1": getattr(client, "address1", None) or getattr(client, "address", ""),
            "address2": getattr(client, "address2", None) or "",
            "city": getattr(client, "city", None) or "",
            "province": getattr(client, "province", None) or "",
            "postal_code": getattr(client, "postal_code", None) or "",
            "policy_number": policy.policy_number,
            "insurance_company": insurance_company_name,
            "term_start_date": policy.start_date.isoformat() if getattr(policy, "start_date", None) else None,
            "term_expiry_date": policy.expiry_date.isoformat() if getattr(policy, "expiry_date", None) else None,
            "certificate_export_date": datetime.utcnow().date().isoformat(),
        }

        # Merge overrides
        for k, v in (overrides or {}).items():
            if k not in ("certificate_holder",):
                context[k] = v

        # Handle certificate holder
        try:
            payload = overrides.get("certificate_holder") if isinstance(overrides, dict) else None
            resolved = resolve_contact_payload(payload)
            flatten_contact_to_context(context, "certificate_holder", resolved)
        except Exception:
            flatten_contact_to_context(context, "certificate_holder", None)

        doc.render(context)
        out_buf = BytesIO()
        doc.save(out_buf)
        out_buf.seek(0)

        # Generate filename
        client_part = safe_filename_part(formatted_name) if formatted_name else ""
        policy_part = safe_filename_part(policy.policy_number) if getattr(policy, "policy_number", None) else ""
        
        filename_body_parts = [p for p in (client_part, policy_part) if p]
        suffix = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        if filename_body_parts:
            filename = f"Auto_Binder_{'_'.join(filename_body_parts)}_{suffix}.docx"
        else:
            filename = f"Auto_Binder_{term_id}_{suffix}.docx"

        # Save file using settings
        storage_base = SettingsService.get('storage_base_path', 'docs', 'documents')
        docs_folder = SettingsService.get('client_documents_folder', 'clientdocuments', 'documents')
        base_docs = os.path.join(current_app.root_path, "..", storage_base)
        base_docs = os.path.normpath(base_docs)
        
        # Build path: storage_base/docs_folder/customer_code/policy_or_general/
        client_code = str((client.customer_code if client else None) or (getattr(policy, "client_customer_code", None) or ""))
        policy_folder = str(term_id) if term_id else 'general'
        docs_dir = os.path.join(base_docs, docs_folder, client_code, policy_folder)
        os.makedirs(docs_dir, exist_ok=True)
        file_path = os.path.join(docs_dir, filename)
        
        with open(file_path, "wb") as f:
            f.write(out_buf.read())

        # Save metadata using Document model
        from models import Document, DocumentCategory
        doc_id = None
        client_code = (client.customer_code if client else None) or (getattr(policy, "client_customer_code", None) or "")
        try:
            # Get category name from settings
            cat_name = SettingsService.get('auto_binder_category_name', 'AUTO BINDER', 'certificates')
            category = DocumentCategory.query.filter_by(name=cat_name).first()
            if not category:
                current_app.logger.warning("AUTO BINDER category not found")
            
            # Create document record
            document = Document(
                filename=filename,
                stored_filename=filename,
                file_path=os.path.relpath(file_path, os.path.join(current_app.root_path, "..")),
                file_size=os.path.getsize(file_path),
                mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                client_customer_code=client_code,
                policy_id=term_id,
                document_category_id=category.id if category else None,
                uploaded_by="system"
            )
            db.session.add(document)
            db.session.commit()
            doc_id = document.id
            current_app.logger.info(f"Auto binder saved with ID: {doc_id}")
        except Exception as e:
            current_app.logger.error(f"Failed to save document metadata: {e}")
            db.session.rollback()

        want_json = False
        try:
            accept = request.headers.get('Accept', '')
            if 'application/json' in accept:
                want_json = True
        except Exception:
            pass

        if want_json:
            token = _make_public_token(doc_id) if doc_id else None
            download_url = make_download_url(doc_id, client_code, token=token) if doc_id else None
            
            return jsonify({
                "doc_id": doc_id,
                "filename": filename,
                "download_url": download_url
            })

        return send_file(file_path, as_attachment=True, download_name=filename,
                         mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    except Exception as e:
        current_app.logger.exception("Error generating auto binder")
        return jsonify({"error": "Failed to generate auto binder", "details": str(e)}), 500


@documents_bp.route("/terms/<int:term_id>/export/home_binder", methods=["GET", "POST", "OPTIONS"])
def export_home_binder(term_id):
    """Generate home binder document for a policy term."""
    # Support preflight
    if request.method == "OPTIONS":
        resp = make_response("")
        resp.status_code = 200
        return resp

    try:
        from docxtpl import DocxTemplate, RichText
    except Exception as e:
        return jsonify({
            "error": "docxtpl library is not installed. Run `pip install docxtpl`",
            "details": str(e),
        }), 500

    from sqlalchemy.orm import joinedload
    policy = Policy.query.options(joinedload(Policy.insurance_company_rel)).get(term_id)
    if not policy:
        return jsonify({"error": "Policy not found"}), 404

    client_code = getattr(policy, "client_customer_code", "") or ""
    client = None
    if client_code:
        try:
            client = Client.query.filter_by(customer_code=client_code).first()
        except Exception:
            pass

    overrides = request.get_json(silent=True) or {}

    # Build context
    formatted_name = format_client_name(client) if client else ""
    formatted_name_rich = RichText(formatted_name) if formatted_name else ""
    
    # Get insurance company name from relationship
    insurance_company_name = ""
    if policy.insurance_company_rel:
        insurance_company_name = policy.insurance_company_rel.name or ""
    
    ctx = {
        "client_name": formatted_name_rich,
        "insured_name": formatted_name_rich,
        "policy_number": policy.policy_number or "",
        "insurance_company": insurance_company_name,
        "start_date": policy.start_date.isoformat() if getattr(policy, "start_date", None) else "",
        "expiry_date": policy.expiry_date.isoformat() if getattr(policy, "expiry_date", None) else "",
        "address1": getattr(client, "address1", "") or getattr(client, "address", "") or "",
        "address2": getattr(client, "address2", "") or "",
        "city": getattr(client, "city", "") or "",
        "province": getattr(client, "province", "") or "",
        "postal_code": getattr(client, "postal_code", "") or "",
        "certificate_export_date": datetime.utcnow().strftime("%m/%d/%Y"),
    }

    # Merge overrides
    for k, v in (overrides or {}).items():
        if k not in ("certificate_holder",):
            ctx[k] = v

    # Handle certificate holder
    cert_holder_id = None
    cert_holder_name = None
    try:
        if "certificate_holder" in (overrides or {}):
            resolved = resolve_contact_payload(overrides["certificate_holder"])
            flatten_contact_to_context(ctx, "certificate_holder", resolved)
            if resolved and hasattr(resolved, 'id'):
                cert_holder_id = resolved.id
            if resolved:
                cert_holder_name = ctx.get("certificate_holder_name")
    except Exception:
        pass

    ctx.setdefault("certificate_holder_name", cert_holder_name or "")
    ctx.setdefault("certificate_holder_address1", "")
    ctx.setdefault("certificate_holder_address2", "")
    ctx.setdefault("certificate_holder_city", "")
    ctx.setdefault("certificate_holder_province", "")
    ctx.setdefault("certificate_holder_postal_code", "")

    # Render template
    tpl_path = os.path.join(current_app.root_path, "..", "docs", "home_binder.docx")
    tpl_path = os.path.normpath(tpl_path)
    if not os.path.exists(tpl_path):
        return jsonify({"message": "template_not_found", "template": tpl_path}), 500

    try:
        tpl = DocxTemplate(tpl_path)
        tpl.render(ctx)
        buf = BytesIO()
        tpl.save(buf)
        buf.seek(0)
    except Exception as e:
        current_app.logger.exception("Error rendering home binder template")
        return jsonify({"error": "Failed to render template", "details": str(e)}), 500

    # Save file using settings
    storage_base = SettingsService.get('storage_base_path', 'docs', 'documents')
    docs_folder = SettingsService.get('client_documents_folder', 'clientdocuments', 'documents')
    base_docs = os.path.join(current_app.root_path, "..", storage_base)
    base_docs = os.path.normpath(base_docs)
    
    # Build path: storage_base/docs_folder/customer_code/policy_or_general/
    policy_folder = str(term_id) if term_id else 'general'
    docs_dir = os.path.join(base_docs, docs_folder, str(client_code or "unknown"), policy_folder)
    try:
        os.makedirs(docs_dir, exist_ok=True)
    except Exception:
        pass

    name_part = safe_filename_part(formatted_name or "")
    policy_part = safe_filename_part(str(ctx.get("policy_number") or ""))
    
    body_parts = [p for p in (name_part, policy_part) if p]
    if body_parts:
        filename = f"Home_Binder_{'_'.join(body_parts)}.docx"
    else:
        filename = f"Home_Binder_{term_id}_{int(time.time())}.docx"

    out_path = os.path.join(docs_dir, filename)
    try:
        with open(out_path, "wb") as f:
            f.write(buf.read())
    except Exception as e:
        current_app.logger.exception("Error saving home binder file")
        return jsonify({"error": "Failed to save file", "details": str(e)}), 500

    # Insert metadata using Document model
    from models import Document, DocumentCategory
    doc_id = None
    try:
        # Get category name from settings
        cat_name = SettingsService.get('home_binder_category_name', 'HOME BINDER', 'certificates')
        category = DocumentCategory.query.filter_by(name=cat_name).first()
        if not category:
            current_app.logger.warning("HOME BINDER category not found")
        
        # Create document record
        document = Document(
            filename=filename,
            stored_filename=filename,
            file_path=os.path.relpath(out_path, os.path.join(current_app.root_path, "..")),
            file_size=os.path.getsize(out_path),
            mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            client_customer_code=client_code,
            policy_id=term_id,
            document_category_id=category.id if category else None,
            notes=f"Certificate holder: {cert_holder_name or ctx.get('certificate_holder_name') or 'N/A'}",
            uploaded_by="system"
        )
        db.session.add(document)
        db.session.commit()
        doc_id = document.id
        current_app.logger.info(f"Home binder saved with ID: {doc_id}")
    except Exception as e:
        current_app.logger.error(f"Failed to save document metadata: {e}")
        db.session.rollback()

    # Generate download URL
    safe_client = client_code or "unknown"
    download_url = None
    if doc_id:
        token = _make_public_token(doc_id)
        download_url = make_download_url(doc_id, safe_client, token=token)

    return jsonify({"doc_id": doc_id, "filename": filename, "download_url": download_url})


@documents_bp.route("/terms/<int:term_id>/export/liability_slip", methods=["GET", "POST"])
def export_liability_slip(term_id):
    """Generate liability slip document for a policy term."""
    from sqlalchemy.orm import joinedload
    policy = Policy.query.options(joinedload(Policy.insurance_company_rel)).get_or_404(term_id)
    
    try:
        client = Client.query.filter_by(customer_code=policy.client_customer_code).first()
    except Exception:
        client = None

    try:
        from docxtpl import DocxTemplate, RichText
    except Exception as e:
        return jsonify({
            "error": "docxtpl library is not installed. Run `pip install docxtpl`",
            "details": str(e),
        }), 500

    base_docs = os.path.join(current_app.root_path, "..", "docs")
    base_docs = os.path.normpath(base_docs)
    template_path = os.path.join(base_docs, "liability_slip.docx")
    if not os.path.exists(template_path):
        return jsonify({
            "error": f"Template not found: {template_path}. Please add liability_slip.docx"
        }), 500

    try:
        doc = DocxTemplate(template_path)
        overrides = request.get_json(silent=True) or {}

        formatted_name = format_client_name(client) if client else None
        formatted_name_rich = RichText(formatted_name) if formatted_name else None
        
        # Get insurance company name from relationship
        insurance_company_name = ""
        if policy.insurance_company_rel:
            insurance_company_name = policy.insurance_company_rel.name or ""
        
        context = {
            "client_name": formatted_name_rich,
            "insured_name": formatted_name_rich,
            "address1": getattr(client, "address1", None) or getattr(client, "address", ""),
            "address2": getattr(client, "address2", None) or "",
            "city": getattr(client, "city", None) or "",
            "province": getattr(client, "province", None) or "",
            "postal_code": getattr(client, "postal_code", None) or "",
            "policy_number": policy.policy_number,
            "insurance_company": insurance_company_name,
            "term_start_date": policy.start_date.isoformat() if getattr(policy, "start_date", None) else None,
            "term_expiry_date": policy.expiry_date.isoformat() if getattr(policy, "expiry_date", None) else None,
            "certificate_export_date": datetime.utcnow().date().isoformat(),
        }

        # Merge overrides
        for k, v in (overrides or {}).items():
            if k not in ("certificate_holder",):
                context[k] = v

        # Handle certificate holder
        try:
            payload = overrides.get("certificate_holder") if isinstance(overrides, dict) else None
            resolved = resolve_contact_payload(payload)
            flatten_contact_to_context(context, "certificate_holder", resolved)
        except Exception:
            flatten_contact_to_context(context, "certificate_holder", None)

        doc.render(context)
        out_buf = BytesIO()
        doc.save(out_buf)
        out_buf.seek(0)

        # Generate filename
        client_part = safe_filename_part(formatted_name) if formatted_name else ""
        
        filename_body_parts = [p for p in [client_part] if p]
        suffix = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        if filename_body_parts:
            filename = f"Liability_Slip_{'_'.join(filename_body_parts)}_{suffix}.docx"
        else:
            filename = f"Liability_Slip_{term_id}_{suffix}.docx"

        # Save file using settings
        storage_base = SettingsService.get('storage_base_path', 'docs', 'documents')
        docs_folder = SettingsService.get('client_documents_folder', 'clientdocuments', 'documents')
        base_docs = os.path.join(current_app.root_path, "..", storage_base)
        base_docs = os.path.normpath(base_docs)
        
        # Build path: storage_base/docs_folder/customer_code/policy_or_general/
        client_code = str((client.customer_code if client else None) or (getattr(policy, "client_customer_code", None) or ""))
        policy_folder = str(term_id) if term_id else 'general'
        docs_dir = os.path.join(base_docs, docs_folder, client_code, policy_folder)
        os.makedirs(docs_dir, exist_ok=True)
        file_path = os.path.join(docs_dir, filename)

        with open(file_path, "wb") as f:
            f.write(out_buf.read())

        # Save metadata using Document model
        from models import Document, DocumentCategory
        doc_id = None
        client_code = (client.customer_code if client else None) or (getattr(policy, "client_customer_code", None) or "")
        try:
            # Get category name from settings
            cat_name = SettingsService.get('liability_slip_category_name', 'LIABILITY SLIP', 'certificates')
            category = DocumentCategory.query.filter_by(name=cat_name).first()
            if not category:
                current_app.logger.warning("LIABILITY SLIP category not found")
            
            # Create document record
            document = Document(
                filename=filename,
                stored_filename=filename,
                file_path=os.path.relpath(file_path, os.path.join(current_app.root_path, "..")),
                file_size=os.path.getsize(file_path),
                mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                client_customer_code=client_code,
                policy_id=term_id,
                document_category_id=category.id if category else None,
                uploaded_by="system"
            )
            db.session.add(document)
            db.session.commit()
            doc_id = document.id
            current_app.logger.info(f"Liability slip saved with ID: {doc_id}")
        except Exception as e:
            current_app.logger.error(f"Failed to save document metadata: {e}")
            db.session.rollback()

        want_json = False
        try:
            accept = request.headers.get('Accept', '')
            if 'application/json' in accept:
                want_json = True
        except Exception:
            pass

        if want_json:
            token = _make_public_token(doc_id) if doc_id else None
            download_url = make_download_url(doc_id, client_code, token=token) if doc_id else None
            
            return jsonify({
                "doc_id": doc_id,
                "filename": filename,
                "download_url": download_url
            })

        return send_file(file_path, as_attachment=True, download_name=filename,
                         mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    except Exception as e:
        current_app.logger.exception("Error generating liability slip")
        return jsonify({"error": "Failed to generate liability slip", "details": str(e)}), 500


# Document management endpoints

@documents_bp.route("/clients/<string:customer_code>/documents", methods=["GET"])
def api_client_documents(customer_code):
    """Get all documents for a client."""
    from flask import g
    
    # Optional authentication - log if not authenticated but don't block
    if not getattr(g, "current_user", None):
        current_app.logger.warning(f"Unauthenticated request to get documents for {customer_code}")
    
    if not customer_code or customer_code in ("null", "undefined"):
        return jsonify({"error": "Invalid customer code"}), 400
    
    try:
        rows = db.session.execute(
            text("""
                SELECT id, client_customer_code, policy_id, filename, original_filename, 
                       certificate_holder_name, created_at 
                FROM client_document 
                WHERE client_customer_code = :cc 
                ORDER BY created_at DESC
            """),
            {"cc": customer_code},
        ).fetchall()
        
        out = []
        for r in rows:
            created_at = r[6]
            # Handle both datetime and string formats
            if hasattr(created_at, 'isoformat'):
                created_at = created_at.isoformat()
            elif created_at:
                created_at = str(created_at)
            
            out.append({
                "id": r[0],
                "client_customer_code": r[1],
                "policy_id": r[2],
                "filename": r[3],
                "original_filename": r[4],
                "certificate_holder_name": r[5],
                "created_at": created_at,
            })
        
        return jsonify(out)
    except Exception as e:
        current_app.logger.exception("Error fetching client documents")
        return jsonify({"error": "Failed to fetch documents"}), 500


@documents_bp.route("/clients/<string:customer_code>/documents/<int:doc_id>", methods=["GET"])
def api_client_document_download(customer_code, doc_id):
    """Download a specific document."""
    if not customer_code or customer_code in ("null", "undefined"):
        return jsonify({"error": "Invalid customer code"}), 400
    
    try:
        # Check public token first
        public_token = request.args.get("public_token")
        token_ok = False
        if public_token:
            valid_doc_id = _validate_public_token(public_token)
            if valid_doc_id == doc_id:
                token_ok = True

        # If no valid public token, require authentication (global middleware handles this for /api/* routes)
        # Just verify g.current_user_id was set by the middleware
        if not token_ok:
            from flask import g
            # Global auth middleware sets g.current_user_id for authenticated requests
            if not getattr(g, "current_user_id", None):
                return jsonify({"error": "Authentication required"}), 401

        row = db.session.execute(
            text("""
                SELECT id, client_customer_code, policy_id, filename, original_filename, created_at 
                FROM client_document 
                WHERE id = :id AND client_customer_code = :cc
            """),
            {"id": doc_id, "cc": customer_code},
        ).fetchone()
        
        if not row:
            return jsonify({"error": "Document not found"}), 404
        
        # Handle both datetime and string formats for created_at
        created_at = row[5]
        if hasattr(created_at, 'isoformat'):
            created_at = created_at.isoformat()
        elif created_at:
            created_at = str(created_at)
        
        rec = {
            "id": row[0],
            "client_customer_code": row[1],
            "policy_id": row[2],
            "filename": row[3],
            "original_filename": row[4],
            "created_at": created_at,
        }

        base_docs = os.path.join(current_app.root_path, "..", "docs")
        base_docs = os.path.normpath(base_docs)
        docs_dir = os.path.join(base_docs, "clientcertificates", str(customer_code))
        file_path = os.path.join(docs_dir, rec["filename"])
        
        if not os.path.exists(file_path):
            return jsonify({"error": "File not found on disk"}), 404
        
        return send_file(
            file_path, 
            as_attachment=True, 
            download_name=rec["original_filename"] or rec["filename"],
            mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
    except Exception as e:
        current_app.logger.exception("Error downloading document")
        return jsonify({"error": "Failed to download document"}), 500


@documents_bp.route("/clients/<string:customer_code>/documents/<int:doc_id>", methods=["DELETE"])
def api_client_document_delete(customer_code, doc_id):
    """Delete a specific document."""
    from flask import g
    
    # Global auth middleware already verified authentication for /api/* routes
    # Just verify g.current_user_id was set
    if not getattr(g, "current_user_id", None):
        return jsonify({"error": "Authentication required"}), 401
    
    if not customer_code or customer_code in ("null", "undefined"):
        return jsonify({"error": "Invalid customer code"}), 400
    
    try:
        row = db.session.execute(
            text("""
                SELECT id, client_customer_code, policy_id, filename 
                FROM client_document 
                WHERE id = :id AND client_customer_code = :cc
            """),
            {"id": doc_id, "cc": customer_code},
        ).fetchone()
        
        if not row:
            return jsonify({"error": "Document not found"}), 404
        
        rec = {
            "id": row[0],
            "client_customer_code": row[1],
            "policy_id": row[2],
            "filename": row[3],
        }

        # Delete file from disk
        base_docs = os.path.join(current_app.root_path, "..", "docs")
        base_docs = os.path.normpath(base_docs)
        docs_dir = os.path.join(base_docs, "clientcertificates", str(customer_code))
        file_path = os.path.join(docs_dir, rec["filename"])
        
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            current_app.logger.warning(f"Failed to delete file from disk: {e}")

        # Delete database record
        try:
            db.session.execute(
                text("DELETE FROM client_document WHERE id = :id"),
                {"id": doc_id}
            )
            db.session.commit()
        except Exception as e:
            current_app.logger.error(f"Failed to delete document record: {e}")
            db.session.rollback()
            return jsonify({"error": "Failed to delete document"}), 500
        
        return jsonify({"status": "deleted"})
    except Exception as e:
        current_app.logger.exception("Error deleting document")
        return jsonify({"error": "Failed to delete document"}), 500


@documents_bp.route("/clients/<string:customer_code>/documents/<int:doc_id>/pdf", methods=["GET"])
def api_client_document_pdf(customer_code, doc_id):
    """Download a document as PDF."""
    from flask import g
    
    if not getattr(g, "current_user", None):
        return jsonify({"error": "Authentication required"}), 401
    
    if not customer_code or customer_code in ("null", "undefined"):
        return jsonify({"error": "Invalid customer code"}), 400
    
    try:
        row = db.session.execute(
            text("""
                SELECT id, client_customer_code, policy_id, filename, original_filename, created_at 
                FROM client_document 
                WHERE id = :id AND client_customer_code = :cc
            """),
            {"id": doc_id, "cc": customer_code},
        ).fetchone()
        
        if not row:
            return jsonify({"error": "Document not found"}), 404
        
        # Handle both datetime and string formats for created_at
        created_at = row[5]
        if hasattr(created_at, 'isoformat'):
            created_at = created_at.isoformat()
        elif created_at:
            created_at = str(created_at)
        else:
            created_at = None
        
        rec = {
            "id": row[0],
            "client_customer_code": row[1],
            "policy_id": row[2],
            "filename": row[3],
            "original_filename": row[4],
            "created_at": created_at,
        }

        base_docs = os.path.join(current_app.root_path, "..", "docs")
        base_docs = os.path.normpath(base_docs)
        docs_dir = os.path.join(base_docs, "clientcertificates", str(customer_code))
        file_path = os.path.join(docs_dir, rec["filename"])
        
        if not os.path.exists(file_path):
            return jsonify({"error": "File not found on disk"}), 404

        try:
            pdf_bytes = convert_docx_to_pdf(file_path)
        except Exception as e:
            current_app.logger.exception("PDF conversion failed")
            return jsonify({
                "error": "PDF conversion failed",
                "details": str(e),
                "help": "For best results: 1) Ensure Microsoft Word is installed (Windows), or 2) Install LibreOffice from https://www.libreoffice.org/"
            }), 500

        pdf_name = (
            rec["original_filename"]
            or rec["filename"]
            or f"certificate_{doc_id}.docx"
        ).replace(".docx", ".pdf")
        
        return Response(
            pdf_bytes,
            mimetype="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{pdf_name}"'},
        )
    except Exception as e:
        current_app.logger.exception("Error generating PDF")
        return jsonify({"error": "Failed to generate PDF"}), 500
