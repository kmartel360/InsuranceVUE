"""Ensure a Policy has a linked AutoPolicy record in the new Auto Policy module.

The legacy AutoCoverage JSON-blob table has been fully retired (all dev data
migrated/discarded) — this module now only creates the AutoPolicy stub
on-demand the first time a broker opens coverage for a policy whose
`Policy.auto_policy_id` is still null. Kept as its own module/route
(`POST /auto-policy/convert-legacy/<policy_id>`) since the frontend already
calls it as a "make sure this policy has an Auto Policy" step.
"""
from app.extensions import db
import models


def convert_legacy_policy(policy_id: int) -> models.AutoPolicy:
    """Create (or reuse) the AutoPolicy linked to a Policy. Idempotent."""
    policy = models.PolicyTerm.query.get(policy_id)
    if not policy:
        raise ValueError("Policy not found")

    if policy.auto_policy_id:
        auto_policy = models.AutoPolicy.query.get(policy.auto_policy_id)
        if not auto_policy:
            raise ValueError("Policy.auto_policy_id points to a missing AutoPolicy")
        return auto_policy

    client = models.Client.query.filter_by(customer_code=policy.client_customer_code).first()
    auto_policy = models.AutoPolicy(
        policy_number=policy.policy_number,
        insured_name=(client.name if client else None) or policy.client_customer_code,
        insurance_company_id=policy.insurance_company_id,
        start_date=policy.start_date,
        expiry_date=policy.expiry_date,
        premium=policy.premium,
        client_customer_code=policy.client_customer_code,
        linked_policy_id=policy.id,
        policy_status="active" if policy.issued_at is not None else "quote",
        branch_id=policy.branch_id,
    )
    db.session.add(auto_policy)
    db.session.flush()
    policy.auto_policy_id = auto_policy.id
    return auto_policy
