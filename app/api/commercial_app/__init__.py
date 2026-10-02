"""Commercial Application Builder module — API routes."""
from flask import Blueprint
from app.api.utils import register_error_handlers, require_auth

commercial_app_bp = Blueprint(
    'commercial_app',
    __name__,
    url_prefix='/api/template-management'
)
register_error_handlers(commercial_app_bp)


@commercial_app_bp.before_request
def _require_auth():
    """Every route in this module needs an authenticated user (admin-only CRUD
    routes additionally self-check via require_admin() where appropriate)."""
    return require_auth()


# Import route modules to register their routes onto this blueprint
from app.api.commercial_app import (  # noqa: E402, F401
    form_components,
    wizard_steps,
    coverages,
    application_types,
)
