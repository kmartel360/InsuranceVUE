# Backward-compat shim: PolicyEventHandler lives in app/services/policy_event_handler.
# All imports from this path continue to work unchanged.
from app.services.policy_event_handler import (  # noqa: F401
    PolicyEventHandler,
    create_activity_for_policy_event,
    rebuild_policy_state,
)
