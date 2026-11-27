"""Legacy Flask API blueprint container.

All active API routes are now served natively by FastAPI (`app/routers/*`),
and all retired legacy policy/statement/analytics/migration/renewal/dashboard
routes have been removed per Phase 4 of `docs/modules/legacy_policy_retirement_plan.md`.
"""

from flask import Blueprint

from .utils import register_error_handlers

api_bp = Blueprint("api", __name__, url_prefix="/api")
register_error_handlers(api_bp)
