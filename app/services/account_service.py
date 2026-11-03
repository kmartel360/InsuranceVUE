"""Account creation ownership resolution."""

from marshmallow import ValidationError

import models
from app.extensions import db


def assign_creation_ownership(account, user):
    from app.api.utils import account_in_scope

    branch_id = account.branch_id if account.branch_id is not None else user.branch_id
    branch = db.session.get(models.Branch, branch_id) if branch_id is not None else None
    if branch is None:
        raise ValidationError({"branch_id": ["Select a valid branch before creating an account."]})
    if not branch.is_active:
        raise ValidationError({"branch_id": ["The selected branch is inactive."]})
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

    account.branch_id = branch.id
    account.brokerage_id = branch.brokerage_id
    account.writing_user_id = writer.id
    if not account_in_scope(user, account):
        raise ValidationError({"branch_id": ["The selected branch is outside your account access scope."]})
