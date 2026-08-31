"""
One-time backfill: create AutoPolicy records for existing auto-LOB policies
that have no linked AutoPolicy (auto_policy_id IS NULL and no reverse FK match).

Usage:
    source .venv/bin/activate
    python backfill_auto_policies.py [--dry-run]
"""
import sys
from datetime import datetime

dry_run = "--dry-run" in sys.argv

from run import app
from app.extensions import db
import models

with app.app_context():
    # All auto-LOB policies without an auto_policy_id set
    orphans = (
        db.session.query(models.Policy)
        .join(models.LineOfBusiness, models.Policy.line_of_business_id == models.LineOfBusiness.id)
        .filter(
            models.LineOfBusiness.coverage_type == "auto",
            models.Policy.auto_policy_id.is_(None),
        )
        .all()
    )

    already_linked_ids = {
        r[0]
        for r in db.session.query(models.AutoPolicy.linked_policy_id)
        .filter(models.AutoPolicy.linked_policy_id.isnot(None))
        .all()
    }

    to_create = [p for p in orphans if p.id not in already_linked_ids]

    print(f"Found {len(orphans)} auto policies missing auto_policy_id.")
    print(f"  {len(orphans) - len(to_create)} already have a reverse-linked AutoPolicy (will just set auto_policy_id).")
    print(f"  {len(to_create)} need a new AutoPolicy record created.")

    created = 0
    linked = 0

    for policy in orphans:
        account = models.Account.query.filter_by(customer_code=policy.client_customer_code).first()
        insured_name = (account.name if account else None) or policy.client_customer_code

        if policy.id in already_linked_ids:
            # AutoPolicy already exists — just wire up Policy.auto_policy_id
            existing = models.AutoPolicy.query.filter_by(linked_policy_id=policy.id).first()
            if existing and not dry_run:
                policy.auto_policy_id = existing.id
            linked += 1
            print(f"  [link]   policy {policy.id} ({policy.policy_number}) → AutoPolicy {existing.id if existing else '?'}")
        else:
            auto_policy = models.AutoPolicy(
                policy_number=policy.policy_number,
                insured_name=insured_name,
                insurance_company_id=policy.insurance_company_id,
                start_date=policy.start_date,
                expiry_date=policy.expiry_date,
                premium=policy.premium,
                client_customer_code=policy.client_customer_code,
                linked_policy_id=policy.id,
                policy_status=policy.policy_status if policy.policy_status in ("active", "cancelled", "expired") else "active",
            )
            if not dry_run:
                db.session.add(auto_policy)
                db.session.flush()
                policy.auto_policy_id = auto_policy.id
            created += 1
            print(f"  [create] policy {policy.id} ({policy.policy_number}) → new AutoPolicy")

    if dry_run:
        print("\nDry run — no changes written.")
    else:
        db.session.commit()
        print(f"\nDone. Created {created} AutoPolicy records, linked {linked} existing.")
