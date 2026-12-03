"""Account ownership resolution and validation."""

from app.validation import DomainValidationError as ValidationError

import models
from app.extensions import db

OWNERSHIP_FIELDS = ("brokerage_id", "branch_id", "writing_user_id")


def assign_creation_ownership(account, user):
    from app.services.auth.rbac import account_in_scope, user_is_admin

    branch_id = account.branch_id if account.branch_id is not None else user.branch_id
    branch = db.session.get(models.Branch, branch_id) if branch_id is not None else None
    if branch is None:
        raise ValidationError({"branch_id": ["Select a valid branch before creating an account."]})
    if not branch.is_active:
        raise ValidationError({"branch_id": ["The selected branch is inactive."]})
    brokerage = db.session.get(models.Brokerage, branch.brokerage_id) if branch.brokerage_id else None
    if brokerage is not None and not brokerage.is_active:
        raise ValidationError({"brokerage_id": ["The selected brokerage is inactive."]})
    if account.brokerage_id is not None and account.brokerage_id != branch.brokerage_id:
        raise ValidationError({"brokerage_id": ["Brokerage must match the selected branch."]})

    writer_id = account.writing_user_id if account.writing_user_id is not None else user.id
    writer = db.session.get(models.User, writer_id)
    if writer is None or not writer.active:
        raise ValidationError({"writing_user_id": ["Select an active writing user."]})
    if writer.id != user.id and writer.branch_id != branch.id:
        raise ValidationError({"writing_user_id": ["Writing user must belong to the selected branch."]})
    if writer.brokerage_id is not None and writer.brokerage_id != branch.brokerage_id:
        raise ValidationError({"writing_user_id": ["Writing user belongs to another brokerage."]})
    if (
        not user_is_admin(writer)
        and not getattr(writer, "can_view_all_clients", False)
        and writer.brokerage_id is None
    ):
        raise ValidationError({"writing_user_id": ["Writing user must belong to the selected brokerage."]})

    account.branch_id = branch.id
    account.brokerage_id = branch.brokerage_id
    account.writing_user_id = writer.id
    if not account_in_scope(user, account):
        raise ValidationError({"branch_id": ["The selected branch is outside your account access scope."]})


def validated_ownership_update(account, payload, user):
    from app.schemas.crm_internal import validate_account_ownership
    from app.services.auth.permissions import user_has_permission
    from app.services.crm import CrmServiceError

    if not any(key in payload and payload[key] != getattr(account, key) for key in OWNERSHIP_FIELDS):
        return {}
    if not user_has_permission(user, "clients.assign_owner"):
        raise CrmServiceError(
            "Permission 'clients.assign_owner' required to change account ownership.",
            status_code=403,
            error="Forbidden",
        )
    proposed = {key: payload.get(key, getattr(account, key)) for key in OWNERSHIP_FIELDS}
    candidate = models.Account(**validate_account_ownership(proposed))
    assign_creation_ownership(candidate, user)
    return {key: getattr(candidate, key) for key in OWNERSHIP_FIELDS}
