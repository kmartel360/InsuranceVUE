"""DEPRECATED(modernization): Superseded by FastAPI router ``app/routers/policy_rewrite_template.py`` (Track B Slice B1).

Unregistered from ``app/api/__init__.py``; kept temporarily for reference until final Flask removal.
"""

from flask import Blueprint, jsonify, request

from app.auth import get_current_user
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_template import structure as templates
import models
from .policy_rewrite import _error
from .utils import register_error_handlers


bp = Blueprint("policy_rewrite_template", __name__)
register_error_handlers(bp)


@bp.route("/policy-rewrite/template-versions/<int:version_id>", methods=["GET"])
def template_version(version_id):
    if get_current_user() is None:
        return _error("Authentication required.", 401, label="Unauthorized")
    version = db.session.get(models.PolicyRewriteTemplateVersion, version_id)
    if version is None:
        return _error("Template version not found.", 404)
    return jsonify({"success": True, "data": {"id": version.id, "structure": version.structure}})


@bp.route("/policy-rewrite/lines/<int:line_id>/template", methods=["GET"])
def line_template(line_id):
    """Current template for a line, with the specialty steps that can be attached."""
    if get_current_user() is None:
        return _error("Authentication required.", 401, label="Unauthorized")
    line = db.session.get(models.LineOfBusiness, line_id)
    if line is None or not line.is_active:
        return _error("Line of business not found.", 404)
    try:
        specialty_ids = [
            int(value) for value in request.args.get("specialty_step_ids", "").split(",") if value.strip()
        ]
    except ValueError:
        return _error("specialty_step_ids must be a comma-separated list of ids.", 422, label="Validation failed")
    try:
        structure = templates.live_structure(line, specialty_ids)
    except PolicyRewriteQuoteError as error:
        return _error(str(error), error.status_code)
    return jsonify({
        "success": True,
        "data": {"structure": structure, "specialty_catalogue": templates.specialty_catalogue()},
    })
