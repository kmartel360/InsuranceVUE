"""Home policy document endpoints: starter template download + change-letter regeneration."""
from flask import send_file, jsonify, abort
import io
from app.api.home_policy import home_policy_bp
from app.api.utils import home_policy_in_scope
from app.auth import get_current_user


@home_policy_bp.route("/change-letter-template/starter", methods=["GET"])
def download_change_letter_starter():
    """Download the starter .docx template for the change letter."""
    from app.services.home_policy.change_doc_service import HomeChangeDocumentService
    docx_bytes = HomeChangeDocumentService.build_starter_template()
    return send_file(
        io.BytesIO(docx_bytes),
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        as_attachment=True,
        download_name="home_change_letter_template.docx",
    )


@home_policy_bp.route("/<int:policy_id>/changes/<int:log_id>/regenerate-letter", methods=["POST"])
def regenerate_change_letter(policy_id, log_id):
    """Force-regenerate the change letter PDF for a specific change log entry."""
    import models
    from app.extensions import db

    policy = models.HomePolicy.query.get_or_404(policy_id)
    if not home_policy_in_scope(get_current_user(), policy):
        abort(404)

    log_rec = models.HomePolicyChangeLog.query.filter_by(
        id=log_id, home_policy_id=policy_id
    ).first_or_404()

    try:
        from app.services.home_policy.change_doc_service import HomeChangeDocumentService
        HomeChangeDocumentService.generate(log_rec.id)
        db.session.refresh(log_rec)
        return jsonify({
            "success": True,
            "change_document_id": log_rec.change_document_id,
        })
    except Exception as exc:
        import logging
        logging.getLogger(__name__).exception(
            "regenerate_change_letter policy=%s log=%s", policy_id, log_id
        )
        return jsonify({"success": False, "error": str(exc)}), 500
