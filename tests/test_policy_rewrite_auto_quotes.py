from datetime import date
from decimal import Decimal

import pytest
from marshmallow import ValidationError

import models
from app.api.schemas import RewriteAutoDriverInputSchema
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


@pytest.mark.parametrize("licence_class", ["G", "G1", "G2", "M1", "M2", "M"])
def test_rewrite_driver_accepts_the_six_editor_licence_classes(licence_class):
    loaded = RewriteAutoDriverInputSchema().load({
        "member_id": 1, "licence_class": licence_class,
    })
    assert loaded["licence_class"] == licence_class


@pytest.mark.parametrize("licence_class", ["A", "B", "C", "D", "E", "F", "Other"])
def test_rewrite_driver_rejects_unsupported_licence_classes(licence_class):
    with pytest.raises(ValidationError):
        RewriteAutoDriverInputSchema().load({
            "member_id": 1, "licence_class": licence_class,
        })


def test_transplanted_auto_editor_fields_roundtrip_and_issue_the_reviewed_addresses(
    app, db, make_user, admin_headers
):
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    account.address1 = "10 Account Street"
    account.city = "Ottawa"
    account.province = "ON"
    db.session.commit()
    client = app.test_client()
    path = f"/api/accounts/{account.customer_code}/policy-rewrite/auto-quotes"
    payload = _quote_payload(member, company, lob, agreement)
    payload["policy_information"] = {
        "mailing_same_as_account": True,
        "mailing_address1": "Retain hidden custom address",
        "risk_same_as_mailing": False,
        "risk_address1": "20 Risk Street",
        "risk_address2": "Unit 3",
        "risk_city": "Toronto",
        "risk_province": "ON",
        "risk_postal_code": "M1M 1M1",
    }
    payload["auto_contract"]["drivers"][0].update({
        "licence_class": "M2", "first_name": "Quote name", "last_name": "Snapshot",
        "licence_number": "M222", "licence_province": "ON",
        "suspensions": [{"date": "2025-01-01", "duration_months": 0}],
        "vehicle_assignments": [{"vehicle_key": "vehicle-1", "role": "secondary"}],
    })
    payload["auto_contract"]["vehicles"][0]["coverages"] = [
        {"coverage_code": "tpl", "state": "included", "limit_amount": "3000000"},
        {"coverage_code": "dcpd", "state": "included", "deductible": 0},
        *[
            {
                "coverage_code": code, "state": "included",
                "notes": "48" if code == "opcf_43" else None,
            }
            for code in (
                "opcf_44", "opcf_5a", "opcf_23a", "opcf_43", "opcf_28a",
                "conviction_protection", "accident_forgiveness",
            )
        ],
    ]
    legacy_counts = (models.PolicyTerm.query.count(), models.AutoPolicy.query.count())
    created = client.post(path, json=payload, headers=admin_headers)
    assert created.status_code == 201, created.get_json()
    quote = created.json["data"]
    information = quote["policy_information"]
    assert information["mailing_same_as_account"] is True
    assert information["risk_address2"] == "Unit 3"
    assert quote["auto_contract"]["drivers"][0]["first_name"] == "Quote name"
    assert quote["auto_contract"]["drivers"][0]["licence_class"] == "M2"
    assert quote["auto_contract"]["drivers"][0]["suspensions"][0]["duration_months"] == 0
    assert quote["auto_contract"]["drivers"][0]["vehicle_assignments"] == [{"vehicle_key": "vehicle-1", "role": "secondary"}]
    assert next(row for row in quote["auto_contract"]["vehicles"][0]["coverages"]
                if row["coverage_code"] == "opcf_28a")["state"] == "excluded"
    assert member.first_name != "Quote name"
    assert quote["auto_contract"]["vehicles"][0]["coverages"][1]["deductible"] == "0.00"

    # Older clients omit the optional address object; their updates must preserve it.
    del payload["policy_information"]
    updated = client.put(
        f"{path}/{quote['id']}", json={**payload, "version": quote["version"]},
        headers=admin_headers,
    )
    assert updated.status_code == 200, updated.get_json()
    quote = updated.json["data"]
    assert quote["policy_information"] == information
    reviewed = client.post(
        f"{path}/{quote['id']}/review", json={"version": quote["version"]},
        headers=admin_headers,
    )
    assert reviewed.status_code == 200, reviewed.get_json()
    review = models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote["id"], revision_type="review",
    ).one()
    assert review.contract_snapshot["resolved_addresses"]["mailing"]["address1"] == "10 Account Street"
    assert review.contract_snapshot["resolved_addresses"]["risk"]["address1"] == "20 Risk Street"
    account.address1 = "Changed after review"
    db.session.commit()
    issued = client.post(
        f"{path}/{quote['id']}/issue", json={"version": quote["version"]},
        headers=admin_headers,
    )
    assert issued.status_code == 200, issued.get_json()
    issue = models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote["id"], revision_type="issue",
    ).one()
    assert issue.contract_snapshot == review.contract_snapshot
    assert (models.PolicyTerm.query.count(), models.AutoPolicy.query.count()) == legacy_counts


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
    assert "billing_type" not in quote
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
    assert "billing_type" not in issued.json["data"]
    assert all(
        "billing_type" not in revision.contract_snapshot
        for revision in models.PolicyRewriteRevision.query.filter_by(quote_id=quote["id"])
    )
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
