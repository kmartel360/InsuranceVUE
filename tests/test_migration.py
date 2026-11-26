"""Regression guard for the Policy/PolicyTerm split in the migration blueprint
(`app/api/migration.py`).

The whole file was written against the pre-split monolithic `Policy` model —
it queried/joined the thin `Policy` identity row using term-level column
names (`premium`, `commission_rate`, `commission_agreement_id`, `start_date`,
`issued_at`, `account_rel`) that don't exist on that model at all, which would
raise `AttributeError`/`InvalidRequestError` the moment any route was hit.
These tests exercise a representative sample of routes end-to-end to prove
they resolve against `PolicyTerm` (the live per-term record) instead.
"""
from datetime import date

import models
from tests.factories import make_policy, make_policy_event


def _make_insurance_company(db, name="Test Insurer Co"):
    company = models.InsuranceCompany(name=name)
    db.session.add(company)
    db.session.commit()
    return company


def _make_lob(db, name="Test LOB"):
    lob = models.LineOfBusiness(name=name)
    db.session.add(lob)
    db.session.commit()
    return lob


def _make_agreement(db, company, lob, rate="0.1000"):
    agreement = models.CommissionCompanyAgreement(
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        commission_rate=rate,
        effective_date=date(2025, 1, 1),
    )
    db.session.add(agreement)
    db.session.commit()
    return agreement


def test_migration_status(client, auth_headers, db):
    make_policy(db)

    resp = client.get("/api/migration/status", headers=auth_headers)

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["policies"]["total"] >= 1


def test_policies_by_company(client, auth_headers, db):
    company = _make_insurance_company(db)
    lob = _make_lob(db)
    policy = make_policy(db, insurance_company_id=company.id, line_of_business_id=lob.id)

    resp = client.get("/api/migration/policies-by-company", headers=auth_headers)

    assert resp.status_code == 200
    rows = resp.get_json()
    row = next(r for r in rows if r["policy_id"] == policy.id)
    assert row["insurance_company_name"] == company.name
    assert row["start_date"] == policy.start_date.isoformat()


def test_update_policy_lob(client, auth_headers, db):
    policy = make_policy(db)
    new_lob = _make_lob(db, name="New LOB")

    resp = client.patch(
        f"/api/migration/policy/{policy.id}/lob",
        json={"line_of_business_id": new_lob.id},
        headers=auth_headers,
    )

    assert resp.status_code == 200
    refreshed = models.PolicyTerm.query.get(policy.id)
    assert refreshed.line_of_business_id == new_lob.id


def test_assign_agreements(client, auth_headers, db):
    company = _make_insurance_company(db)
    lob = _make_lob(db)
    agreement = _make_agreement(db, company, lob)
    policy = make_policy(db, insurance_company_id=company.id, line_of_business_id=lob.id)
    event = make_policy_event(
        db, policy,
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        commission_agreement_id=None,
    )

    resp = client.post("/api/migration/assign-agreements", json={"dry_run": False}, headers=auth_headers)

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["policies"]["matched"] >= 1
    assert body["events"]["matched"] >= 1

    refreshed_policy = models.PolicyTerm.query.get(policy.id)
    refreshed_event = models.PolicyTransaction.query.get(event.id)
    assert refreshed_policy.commission_agreement_id == agreement.id
    assert refreshed_event.commission_agreement_id == agreement.id
