# Backward-compat shim: PolicyEventHandler has moved to app/services/policy_event_service.
# All imports from this path continue to work unchanged.
from app.services.policy_event_service import (  # noqa: F401
    PolicyEventHandler,
    create_activity_for_policy_event,
    rebuild_policy_state,
)
