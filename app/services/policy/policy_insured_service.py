"""Atomic, validated replacement of a term's named insureds."""

from app.validation import DomainValidationError as ValidationError

import models
from app.extensions import db
from app.utils.audit import create_audit_log


def replace_policy_insureds(policy, member_ids):
    from app.services.policy.history_service import require_current_term
    require_current_term(policy)
    db.session.execute(
        db.select(models.PolicyTerm.id).where(models.PolicyTerm.id == policy.id).with_for_update()
    ).scalar_one()
    members = db.session.execute(
        db.select(models.AccountMember.id).where(models.AccountMember.id.in_(member_ids))
        .with_for_update(read=True, key_share=True)
    ).scalars().all()
    missing = sorted(set(member_ids) - set(members))
    if missing:
        raise ValidationError({"member_ids": [f"Members not found: {', '.join(map(str, missing))}."]})

    before = [
        {"member_id": row.member_id, "role": row.role}
        for row in models.PolicyInsured.query.filter_by(policy_id=policy.id).all()
    ]
    models.PolicyInsured.query.filter_by(policy_id=policy.id).delete()
    db.session.add_all([
        models.PolicyInsured(policy_id=policy.id, member_id=member_id, role="named_insured")
        for member_id in member_ids
    ])
    create_audit_log(
        db, operation="update", entity_type="policy_insureds", entity_id=policy.id,
        changes={"insureds": {"old": before, "new": member_ids}},
    )
