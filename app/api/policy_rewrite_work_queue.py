"""DEPRECATED(modernization): Superseded by FastAPI router ``app/routers/policy_rewrite_work_queue.py`` (Track B Slice B1).

Unregistered from ``app/api/__init__.py``; kept temporarily for reference until final Flask removal.
"""

from flask import Blueprint, jsonify, request
from marshmallow import Schema, ValidationError, fields, validate

from app.auth import get_current_user
from app.services.policy import rewrite_work_queue_service as service
from .utils import register_error_handlers


bp = Blueprint("policy_rewrite_work_queue", __name__, url_prefix="/policy-rewrite/work-queue")
register_error_handlers(bp)


class RewriteWorkQueueQuerySchema(Schema):
    kind = fields.Str(load_default=None)
    limit = fields.Int(load_default=None, validate=validate.Range(min=1, max=200))


_query_schema = RewriteWorkQueueQuerySchema()


def _parse_kinds(raw_kind):
    if not raw_kind:
        return None
    parts = [part.strip() for part in raw_kind.split(",") if part.strip()]
    invalid = [part for part in parts if part not in service.WORK_QUEUE_KINDS]
    if invalid:
        raise ValidationError({"kind": [f"Invalid kind value(s): {', '.join(invalid)}."]})
    return parts


@bp.route("", methods=["GET"])
def get_work_queue():
    user = get_current_user()
    if user is None:
        return jsonify({
            "success": False,
            "error": "Unauthorized",
            "message": "Authentication required.",
        }), 401

    try:
        params = _query_schema.load(request.args)
        kinds = _parse_kinds(params.get("kind"))
    except ValidationError as error:
        return jsonify({
            "success": False,
            "error": "Validation failed",
            "message": "Invalid work queue query parameters.",
            "details": error.messages,
        }), 422

    payload = service.get_work_queue(
        user,
        kinds=kinds,
        limit=params.get("limit"),
    )
    return jsonify({"success": True, "data": payload})
