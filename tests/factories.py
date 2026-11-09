"""Lightweight model factories for tests — plain functions, no extra dependency.

Each factory takes the shared `db` session fixture plus overrides, and commits
immediately so the caller gets back a persisted instance with an id.
"""
import itertools
from datetime import date
from decimal import Decimal

import sqlalchemy as sa

import models

_seq = itertools.count(1)


def make_account(db, **overrides):
    n = next(_seq)
    defaults = dict(
        customer_code=f"{100000 + n:06d}",
        name=f"Test Account {n}",
        customer_type="personal",
        active=True,
    )
    defaults.update(overrides)
    account = models.Account(**defaults)
    db.session.add(account)
    db.session.commit()
    return account


def make_member(db, account, **overrides):
    link_fields = {'member_type', 'is_primary', 'relationship', 'end_date', 'customer_code'}
    link_overrides = {k: v for k, v in overrides.items() if k in link_fields}
    member_overrides = {k: v for k, v in overrides.items() if k not in link_fields}

    defaults = dict(
        first_name="Jane",
        last_name="Doe",
    )
    defaults.update(member_overrides)
    member = models.AccountMember(**defaults)
    db.session.add(member)
    db.session.flush()

    # customer_code=None means "driver-only member with no account link" —
    # skip creating the AccountMemberLink in that case.
    if link_overrides.get('customer_code', account.customer_code) is None:
        db.session.commit()
        return member

    link_defaults = dict(
        customer_code=account.customer_code,
        member_id=member.id,
        member_type="insured",
        is_primary=False,
    )
    link_defaults.update(link_overrides)
    link = models.AccountMemberLink(**link_defaults)
    db.session.add(link)
    db.session.commit()
    return member


def make_policy(db, account=None, **overrides):
    """Create a `Policy` identity + its initial `PolicyTerm`, returning the term
    (routes under `/api/policies/<id>` resolve against `PolicyTerm.id`)."""
    account = account or make_account(db)
    n = next(_seq)
    defaults = dict(
        client_customer_code=account.customer_code,
        policy_number=f"POL-{n:05d}",
        start_date=date(2026, 1, 1),
        expiry_date=date(2027, 1, 1),
        policy_status="active",
    )
    defaults.update(overrides)
    term = models.PolicyTerm(**defaults)
    models.Policy.create_for_new_term(term)
    db.session.commit()
    return term


def make_policy_event(db, policy, **overrides):
    defaults = dict(
        policy_id=policy.id,
        client_customer_code=policy.client_customer_code,
        policy_number=policy.policy_number,
        transaction_type="NBS",
        start_date=policy.start_date,
        expiry_date=policy.expiry_date,
        premium=1000,
        actual_commission=100,
        statement_month="2026-01",
    )
    defaults.update(overrides)
    event = models.PolicyTransaction(**defaults)
    db.session.add(event)
    db.session.commit()
    return event


def make_brokerage(db, **overrides):
    n = next(_seq)
    defaults = dict(name=f"Test Brokerage {n}")
    defaults.update(overrides)
    brokerage = models.Brokerage(**defaults)
    db.session.add(brokerage)
    db.session.commit()
    return brokerage


def make_branch(db, brokerage=None, **overrides):
    brokerage = brokerage or make_brokerage(db)
    n = next(_seq)
    defaults = dict(
        brokerage_id=brokerage.id,
        office_code=f"BR-{n:05d}",
        name=f"Test Branch {n}",
    )
    defaults.update(overrides)
    branch = models.Branch(**defaults)
    db.session.add(branch)
    db.session.commit()
    return branch


def make_auto_policy(db, **overrides):
    n = next(_seq)
    defaults = dict(
        policy_number=f"AUTO-{n:05d}",
        insured_name=f"Test Insured {n}",
        start_date=date(2026, 1, 1),
        expiry_date=date(2027, 1, 1),
        policy_status="quote",
    )
    defaults.update(overrides)
    auto_policy = models.AutoPolicy(**defaults)
    db.session.add(auto_policy)
    db.session.commit()
    return auto_policy


def make_home_policy(db, **overrides):
    n = next(_seq)
    defaults = dict(
        policy_number=f"HOME-{n:05d}",
        insured_name=f"Test Insured {n}",
        start_date=date(2026, 1, 1),
        expiry_date=date(2027, 1, 1),
        policy_status="quote",
    )
    defaults.update(overrides)
    home_policy = models.HomePolicy(**defaults)
    db.session.add(home_policy)
    db.session.commit()
    return home_policy


def make_rewrite_quote(db, account, user, **overrides):
    """Draft rewrite quote with the insurer, line and three commission agreements it requires."""
    n = next(_seq)
    company = models.InsuranceCompany(name=f"Test Rewrite Insurer {n}")
    lob = models.LineOfBusiness(
        name=f"Test Rewrite Line {n}", business_segment="personal", coverage_type="auto",
    )
    db.session.add_all([company, lob])
    db.session.flush()
    agreements = [
        models.CommissionCompanyAgreement(
            insurance_company_id=company.id, line_of_business_id=lob.id,
            transaction_types="NBS,RWL", commission_rate=Decimal("0.12"),
            effective_date=date(2020, 1, 1),
        ),
        models.BrokerageBranchAgreement(
            brokerage_id=user.brokerage_id, branch_id=user.branch_id,
            transaction_type="NBS", brokerage_percentage=Decimal("10"),
        ),
        models.UserCommissionAgreement(
            branch_id=user.branch_id, user_id=user.id,
            transaction_type="NBS", user_percentage=Decimal("60"),
        ),
    ]
    db.session.add_all(agreements)
    db.session.flush()
    defaults = dict(
        client_customer_code=account.customer_code,
        status="quote",
        renewal_source_snapshot=sa.null(),
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        commission_agreement_id=agreements[0].id,
        brokerage_branch_agreement_id=agreements[1].id,
        user_commission_agreement_id=agreements[2].id,
        brokerage_id=user.brokerage_id,
        branch_id=user.branch_id,
        writing_user_id=user.id,
        start_date=date(2026, 1, 1),
        expiry_date=date(2027, 1, 1),
        named_insureds=[],
        contract_data={},
        policy_information={},
        commission_basis={
            "company": {"rate": "0.12"},
            "brokerage": {"percentage": "10"},
            "branch": {"percentage": "30"},
            "agent": {"percentage": "60"},
        },
    )
    defaults.update(overrides)
    quote = models.PolicyRewriteQuote(**defaults)
    db.session.add(quote)
    db.session.commit()
    return quote
