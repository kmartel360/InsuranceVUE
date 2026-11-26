"""Regression guard for the Policy/PolicyTerm split in the document-template
field resolver (`app/utils/documents/field_resolver.py`).

`policy_id` flowing through document generation (`Document.policy_id`,
`PolicyInsured.policy_id`) is always a `PolicyTerm.id`, not the thin `Policy`
identity/cache row's id. `FieldResolver.TABLE_MODEL_MAP['policy']` must map to
`PolicyTerm` so that `start_date`/`expiry_date`, the live `insurance_company_id`,
and the `policy_insureds` relationship resolve correctly.
"""
import models
from app.utils.documents.field_resolver import FieldResolver
from tests.factories import make_account, make_member, make_policy


def _make_insurance_company(db, name="Test Insurer Co"):
    company = models.InsuranceCompany(name=name)
    db.session.add(company)
    db.session.commit()
    return company


def test_resolve_policy_start_and_expiry_dates(app, db):
    policy = make_policy(db)

    start = FieldResolver.resolve('policy', 'start_date', policy_id=policy.id)
    expiry = FieldResolver.resolve('policy', 'expiry_date', policy_id=policy.id)

    assert start == policy.start_date.isoformat()
    assert expiry == policy.expiry_date.isoformat()


def test_resolve_insurance_company_uses_policy_term_not_identity(app, db):
    company = _make_insurance_company(db, name="Acme Insurance Co")
    policy = make_policy(db, insurance_company_id=company.id)
    name = FieldResolver.resolve('insurance_company', 'name', policy_id=policy.id)

    assert name == "Acme Insurance Co"


def test_resolve_named_insureds_display(app, db):
    account = make_account(db)
    member = make_member(db, account, first_name="John", last_name="Smith")
    policy = make_policy(db, account=account)

    link = models.PolicyInsured(policy_id=policy.id, member_id=member.id, role='named_insured')
    db.session.add(link)
    db.session.commit()

    display = FieldResolver.resolve('policy', 'named_insureds_display', policy_id=policy.id)

    assert display == "John Smith"
