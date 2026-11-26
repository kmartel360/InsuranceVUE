"""DEPRECATED(modernization): Superseded by FastAPI router ``app/routers/policy_rewrite.py`` (Track B Slice B2).

Unregistered from ``app/api/__init__.py``; kept temporarily for reference until final Flask removal.
"""

from pathlib import Path
from tempfile import TemporaryDirectory

from flask import Blueprint, jsonify, request

from app.auth import get_current_user
from app.services.policy.rewrite_home.coverage_catalogue import get_home_coverage_catalogue
from app.services.policy.rewrite_home.quote_preview import parse_home_quote_preview
from .policy_rewrite import _error
from .utils import register_error_handlers


bp = Blueprint("policy_rewrite_home", __name__)
register_error_handlers(bp)


@bp.route("/policy-rewrite/home/coverage-catalogue", methods=["GET"])
def home_coverage_catalogue():
    if get_current_user() is None:
        return _error("Authentication required.", 401, label="Unauthorized")
    unknown = set(request.args) - {"policy_type"}
    if unknown:
        return _error("Unsupported coverage catalogue query parameter.", 422, label="Validation failed")
    policy_type = request.args.get("policy_type")
    try:
        data = get_home_coverage_catalogue(policy_type)
    except ValueError as error:
        return _error(str(error), 422, label="Validation failed")
    return jsonify({"success": True, "data": data})


@bp.route("/policy-rewrite/home/parse-quote", methods=["POST"])
def parse_home_quote():
    if get_current_user() is None:
        return _error("Authentication required.", 401, label="Unauthorized")
    file = request.files.get("file")
    if file is None:
        return _error("No file uploaded.", 400)
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        return _error("File must be a PDF.", 400)
    try:
        with TemporaryDirectory(prefix="rewrite-home-quote-") as directory:
            path = Path(directory) / "quote.pdf"
            file.save(path)
            preview = parse_home_quote_preview(str(path))
    except ValueError as error:
        return _error(str(error), 400)
    return jsonify({"success": True, "data": preview})