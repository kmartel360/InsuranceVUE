from datetime import date
from decimal import Decimal

import models
from tests.factories import make_account, make_branch, make_member


def _rewrite_auto_setup(db, make_user, *, enrolled=True):
    brokerage = models.Brokerage(name="Rewrite test brokerage")
    db.session.add(brokerage)
    db.session.flush()
    branch = make_branch(db, brokerage=brokerage)
    writer = make_user(
        email="rewrite-writer@example.test",
        brokerage_id=brokerage.id,
        branch_id=branch.id,
    )
    account = make_account(
        db,
        brokerage_id=brokerage.id,
        branch_id=branch.id,
        writing_user_id=writer.id,
        policy_rewrite_enabled=enrolled,
    )
    member = make_member(db, account)
    company = models.InsuranceCompany(name="Rewrite test insurer")
    lob = models.LineOfBusiness(
        name="Rewrite Auto",
        coverage_type="auto",
        business_segment="personal",
    )
    db.session.add_all([company, lob])
    db.session.flush()
    company_agreement = models.CommissionCompanyAgreement(
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        transaction_types="NBS",
        commission_rate=Decimal("0.12"),
        effective_date=date(2020, 1, 1),
    )
    brokerage_agreement = models.BrokerageBranchAgreement(
        brokerage_id=brokerage.id,
        branch_id=branch.id,
        transaction_type="NBS",
        brokerage_percentage=Decimal("10"),
    )
    user_agreement = models.UserCommissionAgreement(
        branch_id=branch.id,
        user_id=writer.id,
        transaction_type="NBS",
        user_percentage=Decimal("60"),
    )
    setting = models.SystemSettings(
        key="policy_rewrite.enabled",
        value="true",
        value_type="bool",
        category="system",
        description="Global policy rewrite pilot switch.",
        is_editable=True,
    )
    db.session.add_all([
        company_agreement,
        brokerage_agreement,
        user_agreement,
        setting,
    ])
    db.session.commit()
    return account, member, company, lob, company_agreement


def _quote_payload(member, company, lob, agreement, **overrides):
    payload = {
        "insurance_company_id": company.id,
        "line_of_business_id": lob.id,
        "commission_agreement_id": agreement.id,
        "start_date": "2026-12-01",
        "expiry_date": "2027-12-01",
        "named_insured_ids": [member.id],
        "auto_contract": {
            "vehicles": [{
                "vehicle_key": "vehicle-1",
                "year": 2022,
                "make": "Honda",
                "model": "Civic",
                "coverages": [{
                    "coverage_code": "collision",
                    "state": "unknown",
                }],
            }],
            "drivers": [{
                "member_id": member.id,
                "role": "principal",
                "principal_vehicle_key": "vehicle-1",
            }],
        },
        "policy_number": "RW-AUTO-001",
        "premium": "0.00",
    }
    payload.update(overrides)
    return payload


def test_new_rewrite_quotes_are_gated_by_enrollment_and_global_switch(
    app, db, make_user, admin_headers
):
    account, member, company, lob, agreement = _rewrite_auto_setup(
        db, make_user, enrolled=False
    )
    response = app.test_client().post(
        f"/api/accounts/{account.customer_code}/policy-rewrite/auto-quotes",
        json=_quote_payload(member, company, lob, agreement),
        headers=admin_headers,
    )
    assert response.status_code == 403
    assert models.PolicyRewriteQuote.query.count() == 0

    account.policy_rewrite_enabled = True
    db.session.commit()
    setting = models.SystemSettings.query.filter_by(key="policy_rewrite.enabled").one()
    setting.set_typed_value(False)
    db.session.commit()

    response = app.test_client().post(
        f"/api/accounts/{account.customer_code}/policy-rewrite/auto-quotes",
        json=_quote_payload(member, company, lob, agreement),
        headers=admin_headers,
    )
    assert response.status_code == 409
    assert models.PolicyRewriteQuote.query.count() == 0


def test_rewrite_auto_quote_review_and_issue_are_isolated_and_pending_without_statement_month(
    app, db, make_user, admin_headers
):
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    client = app.test_client()
    legacy_counts = (models.PolicyTerm.query.count(), models.AutoPolicy.query.count())

    created = client.post(
        f"/api/accounts/{account.customer_code}/policy-rewrite/auto-quotes",
        json=_quote_payload(member, company, lob, agreement),
        headers=admin_headers,
    )
    assert created.status_code == 201, created.get_json()
    quote = created.json["data"]
    assert quote["premium"] == 0
    assert quote["writing_user_id"] == account.writing_user_id
    assert quote["commission_basis"]["transaction_type"] == "NBS"
    assert (models.PolicyTerm.query.count(), models.AutoPolicy.query.count()) == legacy_counts

    reviewed = client.post(
        f"/api/accounts/{account.customer_code}/policy-rewrite/auto-quotes/{quote['id']}/review",
        json={"version": quote["version"]},
        headers=admin_headers,
    )
    assert reviewed.status_code == 200, reviewed.get_json()

    issued = client.post(
        f"/api/accounts/{account.customer_code}/policy-rewrite/auto-quotes/{quote['id']}/issue",
        json={"version": quote["version"]},
        headers=admin_headers,
    )
    assert issued.status_code == 200, issued.get_json()
    assert issued.json["data"]["status"] == "issued"
    assert issued.json["data"]["transaction"]["status"] == "pending"
    assert issued.json["data"]["transaction"]["premium"] == 0
    assert models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote["id"], revision_type="issue"
    ).count() == 1
    assert (models.PolicyTerm.query.count(), models.AutoPolicy.query.count()) == legacy_counts


def test_rewrite_auto_quote_requires_exact_nbs_agreement_chain(
    app, db, make_user, admin_headers
):
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    duplicate = models.BrokerageBranchAgreement(
        brokerage_id=account.brokerage_id,
        branch_id=account.branch_id,
        transaction_type="NBS",
        brokerage_percentage=Decimal("15"),
    )
    db.session.add(duplicate)
    db.session.commit()

    response = app.test_client().post(
        f"/api/accounts/{account.customer_code}/policy-rewrite/auto-quotes",
        json=_quote_payload(member, company, lob, agreement),
        headers=admin_headers,
    )
    assert response.status_code == 422
    assert "Exactly one active NBS brokerage/branch agreement" in response.json["message"]
    assert models.PolicyRewriteQuote.query.count() == 0


def test_rewrite_quote_versioning_and_commission_snapshot_survive_global_shutdown(
    app, db, make_user, admin_headers
):
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    client = app.test_client()
    path = f"/api/accounts/{account.customer_code}/policy-rewrite/auto-quotes"
    created = client.post(
        path,
        json=_quote_payload(
            member,
            company,
            lob,
            agreement,
            premium="1000.00",
            statement_month="2026-12",
        ),
        headers=admin_headers,
    )
    assert created.status_code == 201, created.get_json()
    quote = created.json["data"]

    updated = client.put(
        f"{path}/{quote['id']}",
        json=_quote_payload(
            member,
            company,
            lob,
            agreement,
            premium="1000.00",
            statement_month="2026-12",
            notes="Updated quote note",
            version=quote["version"],
        ),
        headers=admin_headers,
    )
    assert updated.status_code == 200, updated.get_json()
    current_version = updated.json["data"]["version"]
    assert current_version > quote["version"]

    stale = client.put(
        f"{path}/{quote['id']}",
        json=_quote_payload(
            member,
            company,
            lob,
            agreement,
            premium="1000.00",
            statement_month="2026-12",
            version=quote["version"],
        ),
        headers=admin_headers,
    )
    assert stale.status_code == 409

    reviewed = client.post(
        f"{path}/{quote['id']}/review",
        json={"version": current_version},
        headers=admin_headers,
    )
    assert reviewed.status_code == 200, reviewed.get_json()
    setting = models.SystemSettings.query.filter_by(key="policy_rewrite.enabled").one()
    setting.set_typed_value(False)
    db.session.commit()
    options = client.get(
        f"/api/accounts/{account.customer_code}/policy-rewrite/auto-options",
        query_string={"start_date": "2026-12-01"},
        headers=admin_headers,
    )
    assert options.status_code == 200
    assert options.json["data"]["agreements"][0]["eligible"] is True

    issued = client.post(
        f"{path}/{quote['id']}/issue",
        json={"version": current_version},
        headers=admin_headers,
    )
    assert issued.status_code == 200, issued.get_json()
    transaction = issued.json["data"]["transaction"]
    assert transaction["status"] == "confirmed"
    assert transaction["gross_commission"] == 120
    assert transaction["brokerage_amount"] == 12
    assert transaction["branch_amount"] == 36
    assert transaction["agent_amount"] == 72

    listed = client.get(path, headers=admin_headers)
    assert listed.status_code == 200
    assert listed.json["data"][0]["id"] == quote["id"]
