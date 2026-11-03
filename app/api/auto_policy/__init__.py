from flask import Blueprint

auto_policy_bp = Blueprint("auto_policy", __name__, url_prefix="/auto-policy")


@auto_policy_bp.before_request
def guard_history():
    from app.api.utils import auto_policy_in_scope
    from app.services.policy.history_service import guard_coverage_request
    from models import AutoPolicy
    return guard_coverage_request(AutoPolicy, auto_policy_in_scope)


from . import policies, vehicles, drivers, changes, documents  # noqa: F401, E402
