"""Administrator endpoints for the isolated Coverage Builder Rewrite."""

import logging

from flask import Blueprint, jsonify, request
from marshmallow import ValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm.exc import StaleDataError

from app.extensions import db
from app.api.coverage_builder_rewrite_schemas import (
    RewriteDraftSchema,
    RewritePublishSchema,
    RewriteSaveSchema,
)
from app.services import coverage_builder_rewrite as service
from app.services import coverage_builder_rewrite_source as source_service
from app.utils.audit import get_operator
from .utils import register_error_handlers, require_admin


bp = Blueprint(
    "coverage_builder_rewrite",
    __name__,
    url_prefix="/coverage-builder-rewrite/components",
)
register_error_handlers(bp)
# Locked-field values for the designer's test account; read-only.
source_bp = Blueprint(
    "coverage_builder_rewrite_source",
    __name__,
    url_prefix="/coverage-builder-rewrite/source-context",
)
register_error_handlers(source_bp)
logger = logging.getLogger(__name__)
_create_schema = RewriteDraftSchema()
_save_schema = RewriteSaveSchema()
_publish_schema = RewritePublishSchema()


def _failure(message, status, *, label="Coverage Builder Rewrite request failed", details=None):
    body = {"success": False, "error": label, "message": message}
    if details is not None:
        body["details"] = details
    return jsonify(body), status


def _admin_error():
    return require_admin()


def _validation_failure(error):
    return _failure(
        "The component definition is invalid.",
        422,
        label="Validation failed",
        details=error.messages,
    )


def _service_failure(error):
    return _failure(
        str(error),
        error.status_code,
        label="Version conflict" if error.status_code == 409 else "Coverage Builder Rewrite request failed",
        details=error.details,
    )


@bp.route("", methods=["GET"])
@bp.route("/", methods=["GET"])
def list_components():
    error = _admin_error()
    if error:
        return error
    return jsonify({"success": True, "data": service.list_components()})


@bp.route("", methods=["POST"])
@bp.route("/", methods=["POST"])
def create_component():
    error = _admin_error()
    if error:
        return error
    try:
        data = _create_schema.load(request.get_json())
        component = service.create_component(data, get_operator())
        return jsonify({"success": True, "data": service.serialize_component(component)}), 201
    except ValidationError as validation_error:
        return _validation_failure(validation_error)
    except IntegrityError:
        db.session.rollback()
        logger.exception("Coverage Builder Rewrite component creation conflicted")
        return _failure("The component could not be created.", 409)
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Coverage Builder Rewrite component creation failed")
        return _failure("The component could not be created.", 500)


@bp.route("/<int:component_id>", methods=["GET"])
def get_component(component_id):
    error = _admin_error()
    if error:
        return error
    component = service.get_component(component_id)
    if component is None:
        return _failure("Component not found.", 404, label="Not found")
    return jsonify({"success": True, "data": service.serialize_component(component)})


@bp.route("/<int:component_id>", methods=["PUT"])
def save_component(component_id):
    error = _admin_error()
    if error:
        return error
    try:
        data = _save_schema.load(request.get_json())
        component = service.save_component(component_id, data, get_operator())
        return jsonify({"success": True, "data": service.serialize_component(component)})
    except ValidationError as validation_error:
        return _validation_failure(validation_error)
    except service.CoverageBuilderRewriteError as service_error:
        return _service_failure(service_error)
    except StaleDataError:
        db.session.rollback()
        logger.info("Coverage Builder Rewrite draft changed during save (component_id=%s)", component_id)
        return _failure(
            "This component changed in another session. Reload the saved draft before continuing.",
            409,
            label="Version conflict",
        )
    except IntegrityError:
        db.session.rollback()
        logger.exception("Coverage Builder Rewrite component save conflicted (component_id=%s)", component_id)
        return _failure("The component could not be saved.", 409)
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Coverage Builder Rewrite component save failed (component_id=%s)", component_id)
        return _failure("The component could not be saved.", 500)


@bp.route("/<int:component_id>/publish", methods=["POST"])
def publish_component(component_id):
    error = _admin_error()
    if error:
        return error
    try:
        data = _publish_schema.load(request.get_json())
        component = service.publish_component(component_id, data["version"], get_operator())
        return jsonify({"success": True, "data": service.serialize_component(component)})
    except ValidationError as validation_error:
        return _validation_failure(validation_error)
    except service.CoverageBuilderRewriteError as service_error:
        return _service_failure(service_error)
    except StaleDataError:
        db.session.rollback()
        logger.info(
            "Coverage Builder Rewrite draft changed during publish (component_id=%s)",
            component_id,
        )
        return _failure(
            "This component changed in another session. Reload the saved draft before continuing.",
            409,
            label="Version conflict",
        )
    except IntegrityError:
        db.session.rollback()
        logger.exception("Coverage Builder Rewrite publish conflicted (component_id=%s)", component_id)
        return _failure("The component could not be published.", 409)
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Coverage Builder Rewrite publish failed (component_id=%s)", component_id)
        return _failure("The component could not be published.", 500)


@bp.route("/<int:component_id>/versions/<int:number>", methods=["GET"])
def get_published_version(component_id, number):
    error = _admin_error()
    if error:
        return error
    version = service.get_published_version(component_id, number)
    if version is None:
        return _failure("Published component version not found.", 404, label="Not found")
    return jsonify({"success": True, "data": service.serialize_snapshot(version)})


@source_bp.route("/<customer_code>", methods=["GET"])
def get_source_context(customer_code):
    error = _admin_error()
    if error:
        return error
    context = source_service.build_source_context(customer_code)
    if context is None:
        return _failure("Account not found.", 404, label="Not found")
    return jsonify({"success": True, "data": context})
