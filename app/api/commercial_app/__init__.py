"""Commercial Application Builder module — API routes."""
from flask import Blueprint

commercial_app_bp = Blueprint(
    'commercial_app',
    __name__,
    url_prefix='/api/template-management'
)

# Import route modules to register their routes onto this blueprint
from app.api.commercial_app import (  # noqa: E402, F401
    form_components,
    wizard_steps,
    coverages,
    application_types,
)
