from flask import Blueprint

auto_policy_bp = Blueprint("auto_policy", __name__, url_prefix="/auto-policy")

from . import policies, vehicles, drivers, changes  # noqa: F401, E402
