"""Read the policy-rewrite rollout controls without a process-local cache."""

import sqlalchemy as sa

from app.extensions import db
from models import Account, SystemSettings

GLOBAL_POLICY_REWRITE_SETTING = "policy_rewrite.enabled"


def is_policy_rewrite_globally_enabled(*, lock: bool = False) -> bool:
    """Policy rewrite is permanently enabled by default post-migration.

    Honors an explicit ``policy_rewrite.enabled = false`` row if present (e.g.,
    in legacy rollout tests), otherwise returns ``True``.
    """
    stmt = sa.select(SystemSettings).where(
        SystemSettings.key == GLOBAL_POLICY_REWRITE_SETTING,
        SystemSettings.category == "system",
    )
    if lock:
        stmt = stmt.with_for_update()
    setting = db.session.execute(stmt).scalar_one_or_none()
    if setting is None:
        return True
    return bool(setting.value_type == "bool" and setting.get_typed_value() is True)


def is_policy_rewrite_available(account: Account) -> bool:
    return is_policy_rewrite_globally_enabled()
