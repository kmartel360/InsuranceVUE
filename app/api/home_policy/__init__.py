from flask import Blueprint

home_policy_bp = Blueprint("home_policy", __name__, url_prefix="/home-policy")


@home_policy_bp.before_request
def guard_history():
    from app.api.utils import home_policy_in_scope
    from app.services.policy.history_service import guard_coverage_request
    from models import HomePolicy
    return guard_coverage_request(HomePolicy, home_policy_in_scope)


from . import home_policies, changes, documents  # noqa: E402, F401
