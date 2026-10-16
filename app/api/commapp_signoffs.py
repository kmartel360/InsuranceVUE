"""Commercial application sign-off library — upload, CRUD, and category list.

Routes:
  GET    /api/commapp-signoffs/              list active sign-offs (+ distinct categories)
  POST   /api/commapp-signoffs/              upload docx + metadata
  GET    /api/commapp-signoffs/<id>
  PUT    /api/commapp-signoffs/<id>
  DELETE /api/commapp-signoffs/<id>
"""
import os
import uuid
import logging
from pathlib import Path
from flask import Blueprint, request, jsonify, g
from werkzeug.utils import secure_filename
from marshmallow import ValidationError
from app.extensions import db
from app.api.schemas import CommAppSignOffCreateSchema
import models

log = logging.getLogger(__name__)

commapp_signoffs_bp = Blueprint("commapp_signoffs", __name__, url_prefix="/commapp-signoffs")

_create_schema = CommAppSignOffCreateSchema()

_STORAGE_DIR = Path(__file__).parent.parent.parent / "instance" / "commapp_signoffs"


def _storage() -> Path:
    _STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    return _STORAGE_DIR


def _serialize(s: models.CommAppSignOff) -> dict:
    return {
        "id":                s.id,
        "name":              s.name,
        "description":       s.description,
        "category":          s.category,
        "original_filename": s.original_filename,
        "file_size":         os.path.getsize(s.stored_path) if os.path.exists(s.stored_path) else None,
        "placeholders":      s.placeholders or [],
        "is_active":         s.is_active,
        "order_priority":    s.order_priority,
        "created_at":        s.created_at.isoformat() if s.created_at else None,
        "updated_at":        s.updated_at.isoformat() if s.updated_at else None,
    }


# ─── List ─────────────────────────────────────────────────────────────────────

@commapp_signoffs_bp.route("/", methods=["GET"])
def list_signoffs():
    include_inactive = request.args.get("include_inactive", "false").lower() == "true"
    q = models.CommAppSignOff.query
    if not include_inactive:
        q = q.filter_by(is_active=True)
    signoffs = q.order_by(models.CommAppSignOff.category, models.CommAppSignOff.order_priority, models.CommAppSignOff.name).all()

    # Collect distinct categories for the filter dropdown
    categories = sorted({s.category for s in signoffs if s.category})

    return jsonify({"success": True, "data": [_serialize(s) for s in signoffs], "categories": categories})


# ─── Upload ───────────────────────────────────────────────────────────────────

@commapp_signoffs_bp.route("/", methods=["POST"])
def create_signoff():
    if "file" not in request.files:
        return jsonify({"success": False, "error": "No file provided"}), 400

    file = request.files["file"]
    try:
        form_data = _create_schema.load(request.form.to_dict())
    except ValidationError as err:
        return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422
    name = form_data["name"]
    category = form_data["category"]
    description = form_data["description"]

    if not file.filename:
        return jsonify({"success": False, "error": "Empty filename"}), 400

    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ("docx", "pdf"):
        return jsonify({"success": False, "error": "Only .docx or .pdf files are supported"}), 400

    safe_base = secure_filename(file.filename).rsplit(".", 1)[0]
    stored_filename = f"{safe_base}_{uuid.uuid4().hex[:8]}.{ext}"
    stored_path = str(_storage() / stored_filename)
    file.save(stored_path)

    placeholders = []
    if ext == "docx":
        try:
            from docxtpl import DocxTemplate
            doc = DocxTemplate(stored_path)
            placeholders = sorted(doc.get_undeclared_template_variables())
        except Exception as e:
            log.warning("Placeholder extraction failed: %s", e)

    s = models.CommAppSignOff(
        name=name,
        description=description,
        category=category,
        stored_path=stored_path,
        original_filename=file.filename,
        placeholders=placeholders,
    )
    db.session.add(s)
    db.session.commit()
    return jsonify({"success": True, "data": _serialize(s)}), 201


# ─── Detail ───────────────────────────────────────────────────────────────────

@commapp_signoffs_bp.route("/<int:signoff_id>", methods=["GET"])
def get_signoff(signoff_id: int):
    s = models.CommAppSignOff.query.get_or_404(signoff_id)
    return jsonify({"success": True, "data": _serialize(s)})


# ─── Update ───────────────────────────────────────────────────────────────────

@commapp_signoffs_bp.route("/<int:signoff_id>", methods=["PUT"])
def update_signoff(signoff_id: int):
    s = models.CommAppSignOff.query.get_or_404(signoff_id)
    data = request.get_json(silent=True) or {}

    if "name" in data:
        s.name = str(data["name"]).strip() or s.name
    if "description" in data:
        s.description = data["description"] or None
    if "category" in data:
        s.category = str(data["category"]).strip() or s.category
    if "is_active" in data:
        s.is_active = bool(data["is_active"])
    if "order_priority" in data:
        s.order_priority = int(data["order_priority"])

    db.session.commit()
    return jsonify({"success": True, "data": _serialize(s)})


# ─── Delete ───────────────────────────────────────────────────────────────────

@commapp_signoffs_bp.route("/<int:signoff_id>", methods=["DELETE"])
def delete_signoff(signoff_id: int):
    s = models.CommAppSignOff.query.get_or_404(signoff_id)
    stored = s.stored_path
    db.session.delete(s)
    db.session.commit()
    try:
        if stored and os.path.exists(stored):
            os.remove(stored)
    except Exception as e:
        log.warning("Could not remove sign-off file %s: %s", stored, e)
    return jsonify({"success": True})
