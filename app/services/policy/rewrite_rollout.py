"""Read the policy-rewrite rollout controls without a process-local cache."""

from models import Account, SystemSettings

GLOBAL_POLICY_REWRITE_SETTING = "policy_rewrite.enabled"


def is_policy_rewrite_globally_enabled(*, lock: bool = False) -> bool:
    """Policy rewrite is permanently enabled by default post-migration.

    Honors an explicit ``policy_rewrite.enabled = false`` row if present (e.g.,
    in legacy rollout tests), otherwise returns ``True``.
    """
    query = SystemSettings.query.filter_by(
        key=GLOBAL_POLICY_REWRITE_SETTING,
        category="system",
    )
    if lock:
        query = query.with_for_update()
    setting = query.one_or_none()
    if setting is None:
        return True
    return bool(setting.value_type == "bool" and setting.get_typed_value() is True)


def is_policy_rewrite_available(account: Account) -> bool:
    return is_policy_rewrite_globally_enabled()
