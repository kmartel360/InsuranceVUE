"""Doc Wizard — independent document template + wizard system.

Routes:
  GET    /api/doc-wizard/templates
  POST   /api/doc-wizard/templates          (multipart: file, name, description)
  GET    /api/doc-wizard/templates/<id>
  PUT    /api/doc-wizard/templates/<id>
  DELETE /api/doc-wizard/templates/<id>
  POST   /api/doc-wizard/templates/<id>/generate
"""
import os
import uuid
import logging
from pathlib import Path
from flask import Blueprint, request, jsonify, send_file, g, current_app
from werkzeug.utils import secure_filename
from app.extensions import db
import models

log = logging.getLogger(__name__)

doc_wizard_bp = Blueprint("doc_wizard", __name__, url_prefix="/doc-wizard")

_STORAGE_DIR = Path(__file__).parent.parent.parent / "instance" / "doc_wizard_templates"
_OUTPUT_DIR  = Path(__file__).parent.parent.parent / "instance" / "doc_wizard_generated"


def _template_dir() -> Path:
    d = _STORAGE_DIR
    d.mkdir(parents=True, exist_ok=True)
    return d


def _output_dir() -> Path:
    d = _OUTPUT_DIR
    d.mkdir(parents=True, exist_ok=True)
    return d


def _serialize(t: models.DocWizardTemplate) -> dict:
    return {
        "id":                t.id,
        "name":              t.name,
        "description":       t.description,
        "original_filename": t.original_filename,
        "file_size":         t.file_size,
        "placeholders":      t.placeholders or [],
        "wizard_config":     t.wizard_config or {"steps": []},
        "is_active":         t.is_active,
        "uploaded_by":       t.uploaded_by,
        "created_at":        t.created_at.isoformat() if t.created_at else None,
        "updated_at":        t.updated_at.isoformat() if t.updated_at else None,
    }


# ─── List ─────────────────────────────────────────────────────────────────────

@doc_wizard_bp.route("/templates", methods=["GET"])
def list_templates():
    templates = models.DocWizardTemplate.query.order_by(models.DocWizardTemplate.name).all()
    return jsonify({"success": True, "data": [_serialize(t) for t in templates]})


# ─── Upload ───────────────────────────────────────────────────────────────────

@doc_wizard_bp.route("/templates", methods=["POST"])
def create_template():
    if "file" not in request.files:
        return jsonify({"success": False, "error": "No file provided"}), 400

    file = request.files["file"]
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip() or None

    if not name:
        return jsonify({"success": False, "error": "Name is required"}), 400
    if not file.filename:
        return jsonify({"success": False, "error": "Empty filename"}), 400

    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ("docx", "pdf"):
        return jsonify({"success": False, "error": "Only .docx or .pdf files are supported"}), 400

    if models.DocWizardTemplate.query.filter_by(name=name).first():
        return jsonify({"success": False, "error": f"A template named '{name}' already exists"}), 409

    safe_base = secure_filename(file.filename).rsplit(".", 1)[0]
    stored_filename = f"{safe_base}_{uuid.uuid4().hex[:8]}.{ext}"
    stored_path = str(_template_dir() / stored_filename)
    file.save(stored_path)
    file_size = os.path.getsize(stored_path)

    placeholders: list = []
    if ext == "docx":
        try:
            from app.services.doc_wizard.doc_wizard_generator import extract_placeholders
            placeholders = extract_placeholders(stored_path)
        except Exception as e:
            log.warning("Placeholder extraction failed: %s", e)

    t = models.DocWizardTemplate(
        name=name,
        description=description,
        original_filename=file.filename,
        stored_path=stored_path,
        file_size=file_size,
        placeholders=placeholders,
        wizard_config={"steps": []},
        uploaded_by=getattr(getattr(g, "current_user", None), "email", None),
    )
    db.session.add(t)
    db.session.commit()
    return jsonify({"success": True, "data": _serialize(t)}), 201


# ─── Detail ───────────────────────────────────────────────────────────────────

@doc_wizard_bp.route("/templates/<int:template_id>", methods=["GET"])
def get_template(template_id: int):
    t = models.DocWizardTemplate.query.get_or_404(template_id)
    return jsonify({"success": True, "data": _serialize(t)})


# ─── Update (name / description / wizard_config / is_active) ─────────────────

@doc_wizard_bp.route("/templates/<int:template_id>", methods=["PUT"])
def update_template(template_id: int):
    t = models.DocWizardTemplate.query.get_or_404(template_id)
    data = request.get_json(silent=True) or {}

    if "name" in data:
        new_name = str(data["name"]).strip()
        if not new_name:
            return jsonify({"success": False, "error": "Name cannot be empty"}), 400
        clash = models.DocWizardTemplate.query.filter(
            models.DocWizardTemplate.name == new_name,
            models.DocWizardTemplate.id != template_id,
        ).first()
        if clash:
            return jsonify({"success": False, "error": f"Name '{new_name}' already taken"}), 409
        t.name = new_name

    if "description" in data:
        t.description = data["description"] or None
    if "is_active" in data:
        t.is_active = bool(data["is_active"])
    if "wizard_config" in data:
        t.wizard_config = data["wizard_config"]
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(t, "wizard_config")

    db.session.commit()
    return jsonify({"success": True, "data": _serialize(t)})


# ─── Delete ───────────────────────────────────────────────────────────────────

@doc_wizard_bp.route("/templates/<int:template_id>", methods=["DELETE"])
def delete_template(template_id: int):
    t = models.DocWizardTemplate.query.get_or_404(template_id)
    stored = t.stored_path
    db.session.delete(t)
    db.session.commit()
    try:
        if stored and os.path.exists(stored):
            os.remove(stored)
    except Exception as e:
        log.warning("Could not remove template file %s: %s", stored, e)
    return jsonify({"success": True})


# ─── Generate ─────────────────────────────────────────────────────────────────

@doc_wizard_bp.route("/templates/<int:template_id>/generate", methods=["POST"])
def generate(template_id: int):
    t = models.DocWizardTemplate.query.get_or_404(template_id)
    if not os.path.exists(t.stored_path):
        return jsonify({"success": False, "error": "Template file not found on disk"}), 404

    data = request.get_json(silent=True) or {}
    form_data: dict = data.get("form_data", {})

    ext = t.stored_path.rsplit(".", 1)[-1].lower()

    if ext == "pdf":
        download_name = f"{secure_filename(t.name)}.pdf"
        return send_file(
            t.stored_path,
            as_attachment=True,
            download_name=download_name,
            mimetype="application/pdf",
        )

    try:
        from app.services.doc_wizard.doc_wizard_generator import generate_document
        output_path = generate_document(t.stored_path, form_data, str(_output_dir()))
    except Exception as e:
        log.exception("Doc wizard generation failed")
        return jsonify({"success": False, "error": str(e)}), 500

    download_name = f"{secure_filename(t.name)}_filled.docx"
    return send_file(
        output_path,
        as_attachment=True,
        download_name=download_name,
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
