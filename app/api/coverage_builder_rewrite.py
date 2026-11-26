"""DEPRECATED(modernization): Legacy Flask Coverage Builder Rewrite blueprints.

Replaced by FastAPI ``app/routers/coverage_builder_rewrite.py`` +
``app/schemas/coverage_builder_rewrite.py`` (Track B, Slice B4).
Unregistered from ``app/api/__init__.py``; scheduled for removal in Phase 4 cleanup.
"""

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
from app.api.coverage_builder_rewrite_page_schemas import (
    RewritePageDraftSchema,
    RewritePageSaveSchema,
)
from app.api.coverage_builder_rewrite_form_schemas import (
    RewriteFormDraftSchema,
    RewriteFormSaveSchema,
)
from app.services import coverage_builder_rewrite as service
from app.services import coverage_builder_rewrite_forms as forms_service
from app.services import coverage_builder_rewrite_pages as pages_service
from app.services import coverage_builder_rewrite_source as source_service
from app.utils.audit import get_operator
from .utils import register_error_handlers, require_admin


bp = Blueprint(
    "coverage_builder_rewrite",
    __name__,
    url_prefix="/coverage-builder-rewrite/components",
)
register_error_handlers(bp)
# Pages pin published component versions; their library is separate from components.
pages_bp = Blueprint(
    "coverage_builder_rewrite_pages",
    __name__,
    url_prefix="/coverage-builder-rewrite/pages",
)
register_error_handlers(pages_bp)
# Forms order pinned page versions and list the specialty pages they offer.
forms_bp = Blueprint(
    "coverage_builder_rewrite_forms",
    __name__,
    url_prefix="/coverage-builder-rewrite/forms",
)
register_error_handlers(forms_bp)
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
_page_create_schema = RewritePageDraftSchema()
_page_save_schema = RewritePageSaveSchema()
_form_create_schema = RewriteFormDraftSchema()
_form_save_schema = RewriteFormSaveSchema()


def _failure(message, status, *, label="Coverage Builder Rewrite request failed", details=None):
    body = {"success": False, "error": label, "message": message}
    if details is not None:
        body["details"] = details
    return jsonify(body), status


def _admin_error():
    return require_admin()


def _validation_failure(error, subject="component"):
    return _failure(
        f"The {subject} definition is invalid.",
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


@bp.route("/<int:component_id>/publish-readiness", methods=["POST"])
def publish_component_readiness(component_id):
    error = _admin_error()
    if error:
        return error
    try:
        data = _publish_schema.load(request.get_json())
        readiness = service.publish_readiness(component_id, data["version"])
        return jsonify({"success": True, "data": readiness})
    except ValidationError as validation_error:
        return _validation_failure(validation_error)
    except service.CoverageBuilderRewriteError as service_error:
        return _service_failure(service_error)
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception(
            "Coverage Builder Rewrite publish readiness check failed (component_id=%s)",
            component_id,
        )
        return _failure("Could not check whether the component is ready to publish.", 500)


@bp.route("/<int:component_id>/versions/<int:number>", methods=["GET"])
def get_published_version(component_id, number):
    error = _admin_error()
    if error:
        return error
    version = service.get_published_version(component_id, number)
    if version is None:
        return _failure("Published component version not found.", 404, label="Not found")
    return jsonify({"success": True, "data": service.serialize_snapshot(version)})


@pages_bp.route("", methods=["GET"])
@pages_bp.route("/", methods=["GET"])
def list_pages():
    error = _admin_error()
    if error:
        return error
    return jsonify({"success": True, "data": pages_service.list_pages()})


def _library_write(subject, serialize, action, outcome, subject_id, operation, *, status=200):
    """Run a page or form write and translate its failures into this module's JSON errors."""
    try:
        record = operation()
        return jsonify({"success": True, "data": serialize(record)}), status
    except ValidationError as validation_error:
        return _validation_failure(validation_error, subject)
    except service.CoverageBuilderRewriteError as service_error:
        return _service_failure(service_error)
    except StaleDataError:
        db.session.rollback()
        logger.info(
            "Coverage Builder Rewrite %s changed during %s (%s_id=%s)",
            subject,
            action,
            subject,
            subject_id,
        )
        return _failure(
            f"This {subject} changed in another session. Reload the saved draft before continuing.",
            409,
            label="Version conflict",
        )
    except IntegrityError:
        db.session.rollback()
        logger.exception(
            "Coverage Builder Rewrite %s %s conflicted (%s_id=%s)", subject, action, subject, subject_id
        )
        return _failure(f"The {subject} could not be {outcome}.", 409)
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception(
            "Coverage Builder Rewrite %s %s failed (%s_id=%s)", subject, action, subject, subject_id
        )
        return _failure(f"The {subject} could not be {outcome}.", 500)


def _page_write(action, outcome, page_id, operation, *, status=200):
    return _library_write(
        "page", pages_service.serialize_page, action, outcome, page_id, operation, status=status
    )


def _form_write(action, outcome, form_id, operation, *, status=200):
    return _library_write(
        "form", forms_service.serialize_form, action, outcome, form_id, operation, status=status
    )


@pages_bp.route("", methods=["POST"])
@pages_bp.route("/", methods=["POST"])
def create_page():
    error = _admin_error()
    if error:
        return error
    return _page_write(
        "creation",
        "created",
        None,
        lambda: pages_service.create_page(_page_create_schema.load(request.get_json()), get_operator()),
        status=201,
    )


@pages_bp.route("/<int:page_id>", methods=["GET"])
def get_page(page_id):
    error = _admin_error()
    if error:
        return error
    page = pages_service.get_page(page_id)
    if page is None:
        return _failure("Page not found.", 404, label="Not found")
    return jsonify({"success": True, "data": pages_service.serialize_page(page)})


@pages_bp.route("/<int:page_id>", methods=["PUT"])
def save_page(page_id):
    error = _admin_error()
    if error:
        return error
    return _page_write(
        "save",
        "saved",
        page_id,
        lambda: pages_service.save_page(
            page_id, _page_save_schema.load(request.get_json()), get_operator()
        ),
    )


@pages_bp.route("/<int:page_id>/publish", methods=["POST"])
def publish_page(page_id):
    error = _admin_error()
    if error:
        return error
    return _page_write(
        "publish",
        "published",
        page_id,
        lambda: pages_service.publish_page(
            page_id, _publish_schema.load(request.get_json())["version"], get_operator()
        ),
    )


@pages_bp.route("/<int:page_id>/versions/<int:number>", methods=["GET"])
def get_published_page_version(page_id, number):
    error = _admin_error()
    if error:
        return error
    version = pages_service.get_published_version(page_id, number)
    if version is None:
        return _failure("Published page version not found.", 404, label="Not found")
    return jsonify({"success": True, "data": pages_service.serialize_snapshot(version)})


@forms_bp.route("", methods=["GET"])
@forms_bp.route("/", methods=["GET"])
def list_forms():
    error = _admin_error()
    if error:
        return error
    return jsonify({"success": True, "data": forms_service.list_forms()})


@forms_bp.route("", methods=["POST"])
@forms_bp.route("/", methods=["POST"])
def create_form():
    error = _admin_error()
    if error:
        return error
    return _form_write(
        "creation",
        "created",
        None,
        lambda: forms_service.create_form(_form_create_schema.load(request.get_json()), get_operator()),
        status=201,
    )


@forms_bp.route("/<int:form_id>", methods=["GET"])
def get_form(form_id):
    error = _admin_error()
    if error:
        return error
    form = forms_service.get_form(form_id)
    if form is None:
        return _failure("Form not found.", 404, label="Not found")
    return jsonify({"success": True, "data": forms_service.serialize_form(form)})


@forms_bp.route("/<int:form_id>", methods=["PUT"])
def save_form(form_id):
    error = _admin_error()
    if error:
        return error
    return _form_write(
        "save",
        "saved",
        form_id,
        lambda: forms_service.save_form(
            form_id, _form_save_schema.load(request.get_json()), get_operator()
        ),
    )


@forms_bp.route("/<int:form_id>/publish", methods=["POST"])
def publish_form(form_id):
    error = _admin_error()
    if error:
        return error
    return _form_write(
        "publish",
        "published",
        form_id,
        lambda: forms_service.publish_form(
            form_id, _publish_schema.load(request.get_json())["version"], get_operator()
        ),
    )


@forms_bp.route("/<int:form_id>/versions/<int:number>", methods=["GET"])
def get_published_form_version(form_id, number):
    error = _admin_error()
    if error:
        return error
    version = forms_service.get_published_version(form_id, number)
    if version is None:
        return _failure("Published form version not found.", 404, label="Not found")
    return jsonify({"success": True, "data": forms_service.serialize_snapshot(version)})


@source_bp.route("/<customer_code>", methods=["GET"])
def get_source_context(customer_code):
    error = _admin_error()
    if error:
        return error
    context = source_service.build_source_context(customer_code)
    if context is None:
        return _failure("Account not found.", 404, label="Not found")
    return jsonify({"success": True, "data": context})
