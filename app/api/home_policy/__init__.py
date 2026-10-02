from flask import Blueprint

home_policy_bp = Blueprint("home_policy", __name__, url_prefix="/home-policy")

from . import home_policies, changes  # noqa: E402, F401
