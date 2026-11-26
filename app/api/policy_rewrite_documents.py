"""DEPRECATED(modernization): Superseded by FastAPI router ``app/routers/policy_rewrite_documents.py`` (Track B Slice B1).

Unregistered from ``app/api/__init__.py``; kept temporarily for reference until final Flask removal.
"""

import json
import logging

from flask import Blueprint, jsonify, request, send_file
from marshmallow import ValidationError
from sqlalchemy.exc import IntegrityError

import models
from app.auth import get_current_user
from app.extensions import db
from app.services.policy.rewrite_documents import service
from app.services.policy.rewrite_documents.liability_slips import generate_liability_slips
from app.services.policy.rewrite_documents.auto_remarks import print_auto_remarks
from app.services.policy.rewrite_documents.auto_quote_proposal import (
    get_auto_quote_proposal_email_draft,
    print_auto_quote_proposal,
)
from app.services.policy.rewrite_documents.home_quote_proposal import (
    get_home_quote_proposal_email_draft,
    print_home_quote_proposal,
)
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from .policy_rewrite import _account_for_user, _error
from .policy_rewrite_document_schemas import (
    RewriteDocumentFieldCatalogueQuerySchema,
    RewriteDocumentGenerateSchema,
    RewriteDocumentFieldQuerySchema,
    RewriteDocumentTemplateCreateSchema,
    RewriteDocumentTemplateQuerySchema,
    RewriteDocumentTemplateUpdateSchema,
    RewriteLiabilitySlipsGenerateSchema,
    RewriteAutoRemarksPrintSchema,
    RewriteAutoQuoteProposalQuerySchema,
)
from .utils import register_error_handlers, require_admin, require_auth, user_is_admin


bp = Blueprint("policy_rewrite_documents", __name__)
register_error_handlers(bp)
logger = logging.getLogger(__name__)
_create_schema = RewriteDocumentTemplateCreateSchema()
_update_schema = RewriteDocumentTemplateUpdateSchema()
_generate_schema = RewriteDocumentGenerateSchema()
_QUOTE_BASE = "/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>"


def _account_quote(customer_code, quote_id):
    account, user = _account_for_user(customer_code)
    if account is None:
        return None, None, None
    quote = models.PolicyRewriteQuote.query.filter_by(
        id=quote_id,
        client_customer_code=customer_code,
    ).one_or_none()
    if quote is None:
        return None, None, None
    return account, user, quote


@bp.route(_QUOTE_BASE + "/auto-remarks", methods=["GET"])
def download_auto_remarks(customer_code, quote_id):
    account, _user, quote = _account_quote(customer_code, quote_id)
    if account is None:
        return _error("Account or policy not found.", 404)
    try:
        query = RewriteAutoRemarksPrintSchema().load(request.args.to_dict())
        revision = None
        if "revision_id" in query:
            revision, _cancellation, error = _revision_or_cancellation(quote, query["revision_id"], None)
            if error:
                return error
        output = print_auto_remarks(
            quote, revision=revision, saved_quote=query["saved_quote"], version=query.get("version"),
        )
    except ValidationError as error:
        return _error("Invalid application-remarks source.", 422, details=error.messages)
    except PolicyRewriteQuoteError as error:
        return _error(str(error), error.status_code)
    except Exception:
        logger.exception("Auto application remarks could not be printed (quote_id=%s)", quote.id)
        return _error("The application remarks could not be printed.", 500)
    response = send_file(
        output, mimetype="application/pdf", as_attachment=True,
        download_name=f"Auto Application Remarks - Quote {quote.id}.pdf", max_age=0,
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.route(_QUOTE_BASE + "/auto-quote-proposal", methods=["GET"])
def download_auto_quote_proposal(customer_code, quote_id):
    account, _user, quote = _account_quote(customer_code, quote_id)
    if account is None:
        return _error("Account or policy not found.", 404)
    try:
        query = RewriteAutoQuoteProposalQuerySchema().load(request.args.to_dict())
        revision = None
        if "revision_id" in query:
            revision, _cancellation, error = _revision_or_cancellation(quote, query["revision_id"], None)
            if error:
                return error
        output, filename = print_auto_quote_proposal(
            quote,
            revision=revision,
            saved_quote="revision_id" not in query,
            version=query.get("version"),
        )
    except ValidationError as error:
        return _error("Invalid quote proposal request.", 422, details=error.messages)
    except PolicyRewriteQuoteError as error:
        return _error(str(error), error.status_code)
    except Exception:
        logger.exception("Auto quote proposal could not be generated (quote_id=%s)", quote.id)
        return _error("The quote proposal PDF could not be generated.", 500)
    response = send_file(
        output,
        mimetype="application/pdf",
        as_attachment=not query["inline"],
        download_name=filename,
        max_age=0,
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.route(_QUOTE_BASE + "/auto-quote-proposal/email-draft", methods=["GET"])
def auto_quote_proposal_email_draft(customer_code, quote_id):
    account, _user, quote = _account_quote(customer_code, quote_id)
    if account is None:
        return _error("Account or policy not found.", 404)
    try:
        query = RewriteAutoQuoteProposalQuerySchema().load(request.args.to_dict())
        revision = None
        if "revision_id" in query:
            revision, _cancellation, error = _revision_or_cancellation(quote, query["revision_id"], None)
            if error:
                return error
        draft = get_auto_quote_proposal_email_draft(
            quote,
            revision=revision,
            saved_quote="revision_id" not in query,
            version=query.get("version"),
        )
    except ValidationError as error:
        return _error("Invalid quote email draft request.", 422, details=error.messages)
    except PolicyRewriteQuoteError as error:
        return _error(str(error), error.status_code)
    except Exception:
        logger.exception("Auto quote proposal email draft failed (quote_id=%s)", quote.id)
        return _error("The quote email draft could not be generated.", 500)
    return jsonify({"success": True, "data": draft})


@bp.route(_QUOTE_BASE + "/home-quote-proposal", methods=["GET"])
def download_home_quote_proposal(customer_code, quote_id):
    account, _user, quote = _account_quote(customer_code, quote_id)
    if account is None:
        return _error("Account or policy not found.", 404)
    try:
        query = RewriteAutoQuoteProposalQuerySchema().load(request.args.to_dict())
        revision = None
        if "revision_id" in query:
            revision, _cancellation, error = _revision_or_cancellation(quote, query["revision_id"], None)
            if error:
                return error
        output, filename = print_home_quote_proposal(
            quote,
            revision=revision,
            saved_quote="revision_id" not in query,
            version=query.get("version"),
        )
    except ValidationError as error:
        return _error("Invalid quote proposal request.", 422, details=error.messages)
    except PolicyRewriteQuoteError as error:
        return _error(str(error), error.status_code)
    except Exception:
        logger.exception("Home quote proposal could not be generated (quote_id=%s)", quote.id)
        return _error("The quote proposal PDF could not be generated.", 500)
    response = send_file(
        output,
        mimetype="application/pdf",
        as_attachment=not query["inline"],
        download_name=filename,
        max_age=0,
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.route(_QUOTE_BASE + "/home-quote-proposal/email-draft", methods=["GET"])
def home_quote_proposal_email_draft(customer_code, quote_id):
    account, _user, quote = _account_quote(customer_code, quote_id)
    if account is None:
        return _error("Account or policy not found.", 404)
    try:
        query = RewriteAutoQuoteProposalQuerySchema().load(request.args.to_dict())
        revision = None
        if "revision_id" in query:
            revision, _cancellation, error = _revision_or_cancellation(quote, query["revision_id"], None)
            if error:
                return error
        draft = get_home_quote_proposal_email_draft(
            quote,
            revision=revision,
            saved_quote="revision_id" not in query,
            version=query.get("version"),
        )
    except ValidationError as error:
        return _error("Invalid quote email draft request.", 422, details=error.messages)
    except PolicyRewriteQuoteError as error:
        return _error(str(error), error.status_code)
    except Exception:
        logger.exception("Home quote proposal email draft failed (quote_id=%s)", quote.id)
        return _error("The quote email draft could not be generated.", 500)
    return jsonify({"success": True, "data": draft})


def _load_template_upload(schema):
    if "file" not in request.files:
        raise PolicyRewriteQuoteError("Choose a template file to upload.", 400)
    try:
        raw = json.loads(request.form.get("metadata", ""))
    except (TypeError, ValueError) as error:
        raise PolicyRewriteQuoteError("Template metadata must be valid JSON.", 422) from error
    return schema.load(raw)


def _revision_or_cancellation(quote, revision_id, cancellation_id):
    if (revision_id is None) == (cancellation_id is None):
        return None, None, _error(
            "Select exactly one revision or cancellation.",
            422,
            label="Validation failed",
        )
    if revision_id is not None:
        revision = models.PolicyRewriteRevision.query.filter_by(
            id=revision_id,
            quote_id=quote.id,
        ).one_or_none()
        if revision is None:
            return None, None, _error("Policy revision not found.", 404)
        return revision, None, None
    cancellation = models.PolicyRewriteCancellation.query.filter_by(
        id=cancellation_id,
        quote_id=quote.id,
    ).one_or_none()
    if cancellation is None:
        return None, None, _error("Policy cancellation not found.", 404)
    return None, cancellation, None


@bp.route("/policy-rewrite/document-templates", methods=["GET"])
def list_document_templates():
    auth_error = require_auth()
    if auth_error:
        return auth_error
    try:
        query = RewriteDocumentTemplateQuerySchema().load(request.args.to_dict())
    except ValidationError as error:
        return _error("Invalid document-template query.", 422, details=error.messages)
    include_inactive = query["include_inactive"]
    if include_inactive and not user_is_admin(get_current_user()):
        return _error("Admin access required.", 403, label="Forbidden")
    try:
        templates = service.list_templates(
            purpose=query.get("purpose"),
            contract_type=query.get("contract_type"),
            line_of_business_id=query.get("line_of_business_id"),
            form_id=query.get("form_id"),
            form_version=query.get("form_version"),
            active_only=not include_inactive,
        )
    except PolicyRewriteQuoteError as error:
        return _error(str(error), error.status_code)
    return jsonify({"success": True, "data": [service._serialize_template(row) for row in templates]})


@bp.route("/policy-rewrite/document-templates/<int:template_id>", methods=["GET"])
def get_document_template(template_id):
    auth_error = require_auth()
    if auth_error:
        return auth_error
    template = db.session.get(models.PolicyRewriteDocumentTemplate, template_id)
    if template is None or not template.is_active and not user_is_admin(get_current_user()):
        return _error("Document template not found.", 404)
    try:
        data = service._serialize_template(template)
        data["template_fields"] = service.template_fields(template)
        data["pdf_fields"] = list(service.pdf_field_metadata(service._template_path(template)).values()) if template.file_type == "pdf_form" else []
    except PolicyRewriteQuoteError as error:
        return _error(str(error), error.status_code)
    return jsonify({"success": True, "data": data})


@bp.route("/policy-rewrite/document-templates/<int:template_id>/file", methods=["GET"])
def download_document_template(template_id):
    admin_error = require_admin()
    if admin_error:
        return admin_error
    template = db.session.get(models.PolicyRewriteDocumentTemplate, template_id)
    if template is None:
        return _error("Document template not found.", 404)
    try:
        path = service._template_path(template)
    except PolicyRewriteQuoteError as error:
        return _error(str(error), error.status_code)
    if not path.is_file():
        return _error("The template file is missing.", 404)
    return send_file(path, as_attachment=True, download_name=template.original_filename)


@bp.route("/policy-rewrite/document-templates", methods=["POST"])
def upload_document_template():
    admin_error = require_admin()
    if admin_error:
        return admin_error
    try:
        loaded = _load_template_upload(_create_schema)
        template = service.create_template(
            loaded,
            request.files["file"],
            get_current_user().email,
        )
        return jsonify({"success": True, "data": service._serialize_template(template)}), 201
    except PolicyRewriteQuoteError as error:
        return _error(str(error), error.status_code)
    except ValidationError as error:
        return _error(
            "Invalid document-template metadata.",
            422,
            label="Validation failed",
            details=error.messages,
        )
    except IntegrityError:
        db.session.rollback()
        return _error("A template with the same active replacement already exists.", 409)
    except Exception:
        db.session.rollback()
        logger.exception("Rewrite document-template upload failed")
        return _error("The document template could not be uploaded.", 500)


@bp.route("/policy-rewrite/document-templates/<int:template_id>", methods=["PUT"])
def update_document_template(template_id):
    admin_error = require_admin()
    if admin_error:
        return admin_error
    template = db.session.get(models.PolicyRewriteDocumentTemplate, template_id)
    if template is None:
        return _error("Document template not found.", 404)
    try:
        data = _update_schema.load(request.get_json() or {})
    except ValidationError as error:
        return _error(
            "Invalid document-template settings.",
            422,
            label="Validation failed",
            details=error.messages,
        )
    try:
        template = service.update_template(template, data)
        return jsonify({"success": True, "data": service._serialize_template(template)})
    except PolicyRewriteQuoteError as error:
        return _error(str(error), error.status_code)
    except IntegrityError:
        db.session.rollback()
        return _error("An active branded replacement already exists.", 409)
    except Exception:
        db.session.rollback()
        logger.exception("Rewrite document-template update failed (template_id=%s)", template_id)
        return _error("The document-template settings could not be saved.", 500)


@bp.route("/policy-rewrite/document-field-catalogue", methods=["GET"])
def document_field_catalogue():
    admin_error = require_admin()
    if admin_error:
        return admin_error
    try:
        query = RewriteDocumentFieldCatalogueQuerySchema().load(request.args.to_dict())
    except ValidationError as error:
        return _error("Invalid field-catalogue query.", 422, details=error.messages)
    try:
        catalogue = service.build_field_catalogue(**query)
    except PolicyRewriteQuoteError as error:
        return _error(str(error), error.status_code)
    return jsonify({"success": True, "data": catalogue})


@bp.route(_QUOTE_BASE + "/documents", methods=["GET"])
def list_quote_documents(customer_code, quote_id):
    account, _user, quote = _account_quote(customer_code, quote_id)
    if account is None:
        return _error("Account or policy not found.", 404)
    documents = service.list_generated_documents(quote)
    return jsonify({
        "success": True,
        "data": [document.to_dict() for document in documents],
        "total": len(documents),
    })


@bp.route(_QUOTE_BASE + "/document-fields", methods=["GET"])
def document_fields(customer_code, quote_id):
    account, _user, quote = _account_quote(customer_code, quote_id)
    if account is None:
        return _error("Account or policy not found.", 404)
    try:
        query = RewriteDocumentFieldQuerySchema().load(request.args.to_dict())
    except ValidationError as error:
        return _error("Invalid document-fields query.", 422, details=error.messages)
    revision_id = query.get("revision_id")
    cancellation_id = query.get("cancellation_id")
    saved_quote = query["saved_quote"]
    revision, cancellation, error_response = (
        (None, None, None) if saved_quote else _revision_or_cancellation(quote, revision_id, cancellation_id)
    )
    if error_response:
        return error_response
    try:
        context = service.build_document_context(
            quote, revision, cancellation=cancellation, saved_quote=saved_quote,
        )
    except PolicyRewriteQuoteError as error:
        return _error(str(error), error.status_code)
    return jsonify({
        "success": True,
        "data": {
            "quote_version": quote.version,
            "revision_id": context["revision_id"],
            "cancellation_id": context["cancellation_id"],
            "revision_type": context["revision_type"],
            "contract_type": context["contract_type"],
            "fields": context["fields"],
            "assets": context["assets"],
        },
    })


@bp.route(_QUOTE_BASE + "/liability-slips", methods=["POST"])
def generate_quote_liability_slips(customer_code, quote_id):
    account, _user, quote = _account_quote(customer_code, quote_id)
    if account is None:
        return _error("Account or policy not found.", 404)
    try:
        data = RewriteLiabilitySlipsGenerateSchema().load(request.get_json() or {})
    except ValidationError as error:
        return _error("Invalid liability-slip request.", 422, label="Validation failed", details=error.messages)
    revision = None
    if not data["saved_quote"]:
        revision, _cancellation, error_response = _revision_or_cancellation(quote, data["revision_id"], None)
        if error_response:
            return error_response
    try:
        document = generate_liability_slips(
            quote, data["vehicle_keys"], revision=revision, saved_quote=data["saved_quote"],
            version=data.get("version"),
        )
    except PolicyRewriteQuoteError as error:
        return _error(str(error), error.status_code)
    except Exception as error:
        db.session.rollback()
        logger.error(
            "Rewrite liability slips failed (quote_id=%s, revision_id=%s, error_type=%s)",
            quote_id, data.get("revision_id"), type(error).__name__,
        )
        return _error("The liability slips could not be generated.", 500)
    return jsonify({
        "success": True,
        "data": {"document": document.to_dict(), "download_url": f"/api/documents/{document.id}/download"},
    }), 201


@bp.route(_QUOTE_BASE + "/revisions/<int:revision_id>/documents", methods=["POST"])
@bp.route(_QUOTE_BASE + "/cancellations/<int:cancellation_id>/documents", methods=["POST"])
@bp.route(_QUOTE_BASE + "/documents", methods=["POST"])
def generate_rewrite_document(
    customer_code, quote_id, revision_id=None, cancellation_id=None,
):
    account, _user, quote = _account_quote(customer_code, quote_id)
    if account is None:
        return _error("Account or policy not found.", 404)
    saved_quote = revision_id is None and cancellation_id is None
    revision, cancellation, error_response = (
        (None, None, None) if saved_quote else _revision_or_cancellation(quote, revision_id, cancellation_id)
    )
    if error_response:
        return error_response
    try:
        request_data = _generate_schema.load(request.get_json() or {})
    except ValidationError as error:
        return _error(
            "Invalid document-generation request.",
            422,
            label="Validation failed",
            details=error.messages,
        )
    try:
        document = service.generate_document(
            quote,
            request_data["template_id"],
            revision=revision,
            cancellation=cancellation,
            inputs=request_data["inputs"],
            saved_quote=saved_quote,
            selection_key=request_data.get("selection_key"),
            overflow_confirmation=request_data.get("overflow_confirmation"),
        )
    except service.DocumentRowOverflow as error:
        return _error(str(error), error.status_code, label="DOCUMENT_ROW_OVERFLOW", details=error.details)
    except PolicyRewriteQuoteError as error:
        return _error(str(error), error.status_code)
    except Exception as error:
        db.session.rollback()
        logger.error(
            "Rewrite document generation failed (quote_id=%s, revision_id=%s, cancellation_id=%s, error_type=%s)",
            quote_id,
            revision_id,
            cancellation_id,
            type(error).__name__,
        )
        return _error("The document could not be generated.", 500)
    return jsonify({
        "success": True,
        "data": {
            "document": document.to_dict(),
            "download_url": f"/api/documents/{document.id}/download",
        },
    }), 201
