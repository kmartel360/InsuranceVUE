from copy import deepcopy
from decimal import Decimal

import pytest

import models
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_lines import commercial
from tests.test_policy_rewrite_auto_quotes import _quote_payload, _rewrite_auto_setup


def _setup(db, make_user):
    account, member, company, line, agreement = _rewrite_auto_setup(db, make_user)
    line.name = "Commercial core"
    line.coverage_type = None
    line.business_segment = "commercial"
    account.address1 = "10 Original Road"
    db.session.add(models.PersonalInfo(
        user_id=account.writing_user_id, first_name="Assigned", last_name="Broker",
        phone="613-555-0101",
    ))
    db.session.commit()
    payload = _quote_payload(
        member, company, line, agreement,
        contract_type="commercial",
        contract_data={
            "commercial_schema_version": 1,
            "postal_address": {"address1": "Untrusted submitted address"},
            "broker_declaration": {
                "applicant_since": "2021-03",
                "new_business_to_office": False,
            },
            "credit_consent": {
                "received": True, "first_name": "Example", "last_name": "Insured",
                "date_of_birth": "1980-02-29", "phone": "613-555-0102",
                "home_address": {"address1": "20 Home Street"},
            },
        },
    )
    return account, line, agreement, payload


@pytest.mark.parametrize("month", ["2021-00", "2021-13", "03 2021", "2021-03-01"])
def test_commercial_declaration_requires_month_and_year_only(month):
    with pytest.raises(PolicyRewriteQuoteError, match="applicant_since"):
        commercial._load({
            "commercial_schema_version": 1,
            "broker_declaration": {"applicant_since": month},
        })


def test_commercial_core_uses_assigned_broker_and_preserves_information_through_lifecycle(
    app, db, make_user, admin_headers, auth_headers,
):
    account, line, agreement, payload = _setup(db, make_user)
    client = app.test_client()
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    options = client.get(
        base.rsplit("/", 1)[0] + "/quote-options",
        query_string={"coverage_type": "commercial", "start_date": payload["start_date"]},
        headers=admin_headers,
    )
    assert options.status_code == 200, options.json
    assert options.json["data"]["lines_of_business"] == [{"id": line.id, "name": line.name}]
    broker = options.json["data"]["broker_information"]
    assert broker["broker_name"] == "Assigned Broker"
    assert broker["broker_phone"] == "613-555-0101"
    assert broker["branch_name"] == db.session.get(models.Branch, account.branch_id).name

    created = client.post(base, json=payload, headers=admin_headers)
    assert created.status_code == 201, created.json
    quote = created.json["data"]
    assert quote["contract_type"] == "commercial"
    assert quote["broker_information"] == broker
    assert quote["contract_data"]["postal_address"]["address1"] == "10 Original Road"
    assert quote["contract_data"]["broker_declaration"]["new_business_to_office"] is False
    assert quote["contract_data"]["credit_consent"]["date_of_birth"] == "1980-02-29"
    path = f"{base}/{quote['id']}"

    # Optional commercial answers do not become universal issue requirements.
    for contract in (
        {"commercial_schema_version": 1},
        quote["contract_data"],
    ):
        updated = client.put(
            path, json={**payload, "contract_data": contract, "version": quote["version"]},
            headers=admin_headers,
        )
        assert updated.status_code == 200, updated.json
        quote = updated.json["data"]
    assert quote["contract_data"]["broker_declaration"] == payload["contract_data"]["broker_declaration"]
    assert client.post(path + "/review", json={"version": quote["version"]}, headers=admin_headers).status_code == 200
    issued = client.post(
        path + "/issue", json={"version": quote["version"], "financials": None},
        headers=admin_headers,
    )
    assert issued.status_code == 200, issued.json
    quote = issued.json["data"]
    current = client.get(path + "/changes", headers=admin_headers).json["data"]
    issued_contract = deepcopy(current["latest_contract"]["contract_data"])

    account.address1 = "99 Changed Account Road"
    db.session.commit()
    current = client.get(path + "/changes", headers=admin_headers).json["data"]
    assert current["latest_contract"]["contract_data"] == issued_contract

    corrected = deepcopy(issued_contract)
    corrected["credit_consent"]["phone"] = "613-555-0103"
    denied = client.put(path + "/assets", json={
        "version": quote["version"], "contract_data": corrected,
    }, headers=auth_headers)
    assert denied.status_code == 403
    saved = client.put(path + "/assets", json={
        "version": quote["version"], "contract_data": corrected,
    }, headers=admin_headers)
    assert saved.status_code == 200, saved.json
    stale = client.put(path + "/assets", json={
        "version": quote["version"], "contract_data": corrected,
    }, headers=admin_headers)
    assert stale.status_code == 409, stale.json
    assert models.PolicyRewriteTransaction.query.filter_by(quote_id=quote["id"]).count() == 1
    current = client.get(path + "/changes", headers=admin_headers).json["data"]
    assert current["latest_contract"]["contract_data"]["credit_consent"]["phone"] == "613-555-0103"

    started = client.post(path + "/changes", json={
        "version": current["version"], "effective_at": "2027-01-01T00:01",
    }, headers=admin_headers)
    assert started.status_code == 201, started.json
    change = started.json["data"]
    snapshot = change["change"]["contract_snapshot"]
    change_contract = deepcopy(snapshot["contract_data"])
    change_contract["broker_declaration"]["applicant_since"] = "2020-05"
    change_path = f"{path}/changes/{change['change']['id']}"
    edited = client.put(change_path, json={
        "version": change["version"], "effective_at": change["change"]["effective_at"],
        "named_insured_ids": payload["named_insured_ids"],
        "contract_data": change_contract, "policy_information": snapshot["policy_information"],
        "premium": None,
    }, headers=admin_headers)
    assert edited.status_code == 200, edited.json
    version = edited.json["data"]["version"]
    assert client.post(change_path + "/review", json={"version": version}, headers=admin_headers).status_code == 200
    changed = client.post(change_path + "/issue", json={
        "version": version, "financials": None,
    }, headers=admin_headers)
    assert changed.status_code == 200, changed.json

    agreement.transaction_types = "NBS,RWL"
    db.session.add_all([
        models.BrokerageBranchAgreement(
            brokerage_id=account.brokerage_id, branch_id=account.branch_id,
            transaction_type="RWL", brokerage_percentage=Decimal("10"),
        ),
        models.UserCommissionAgreement(
            branch_id=account.branch_id, user_id=account.writing_user_id,
            transaction_type="RWL", user_percentage=Decimal("60"),
        ),
    ])
    db.session.commit()
    version = client.get(path, headers=admin_headers).json["data"]["version"]
    renewed = client.post(path + "/renewals", json={
        "version": version, "commission_agreement_id": agreement.id,
        "expiry_date": "2028-12-01", "premium": 1000,
    }, headers=admin_headers)
    assert renewed.status_code == 201, renewed.json
    renewal = renewed.json["data"]["renewal"]
    assert renewal["contract_type"] == "commercial"
    assert renewal["contract_data"]["broker_declaration"]["applicant_since"] == "2020-05"
    assert renewal["contract_data"]["credit_consent"]["phone"] == "613-555-0103"
    assert models.Policy.query.count() == 0


def test_commercial_override_cannot_convert_existing_quotes_or_target_auto(
    app, db, make_user, admin_headers,
):
    account, line, agreement, payload = _setup(db, make_user)
    client = app.test_client()
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    line.coverage_type = "auto"
    line.business_segment = "personal"
    db.session.commit()
    rejected = client.post(base, json=payload, headers=admin_headers)
    assert rejected.status_code == 422, rejected.json
    assert models.PolicyRewriteQuote.query.count() == 0

    auto_payload = _quote_payload(
        models.AccountMember.query.one(), models.InsuranceCompany.query.one(), line, agreement,
    )
    created = client.post(base, json=auto_payload, headers=admin_headers)
    assert created.status_code == 201, created.json
    quote = created.json["data"]
    rejected = client.put(f"{base}/{quote['id']}", json={
        **payload, "version": quote["version"],
    }, headers=admin_headers)
    assert rejected.status_code == 409, rejected.json
    assert client.get(f"{base}/{quote['id']}", headers=admin_headers).json["data"]["contract_type"] == "auto"


def test_commercial_and_existing_builder_form_quotes_remain_separate_on_the_same_line(
    app, db, make_user, admin_headers,
):
    from tests.test_coverage_builder_rewrite_forms import (
        _create_form, _placement, _publish_component, _publish_form, _publish_page,
    )

    account, line, _, payload = _setup(db, make_user)
    client = app.test_client()
    component = _publish_component(client, admin_headers, "Existing commercial details")
    page = _publish_page(client, admin_headers, [component], name="Existing commercial page")
    form = _create_form(client, admin_headers, [_placement(page, "details")])
    published = _publish_form(client, admin_headers, form)
    assert published.status_code == 200, published.json
    line.coverage_builder_rewrite_form_id = form["id"]
    db.session.commit()
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"

    form_payload = {key: value for key, value in payload.items() if key != "contract_type"}
    form_payload["contract_data"] = {"policy_answers": {}, "locations": []}
    old = client.post(base, json=form_payload, headers=admin_headers)
    assert old.status_code == 201, old.json
    old_quote = old.json["data"]
    before = deepcopy(old_quote["contract_data"])
    coded = client.post(base, json=payload, headers=admin_headers)
    assert coded.status_code == 201, coded.json
    assert coded.json["data"]["contract_type"] == "commercial"
    assert old_quote["contract_type"] == "form"
    assert client.get(f"{base}/{old_quote['id']}", headers=admin_headers).json["data"]["contract_data"] == before
    rejected = client.put(f"{base}/{old_quote['id']}", json={
        **payload, "version": old_quote["version"],
    }, headers=admin_headers)
    assert rejected.status_code == 409, rejected.json
    updated = client.put(f"{base}/{old_quote['id']}", json={
        **form_payload, "version": old_quote["version"], "notes": "Still a builder-form quote",
    }, headers=admin_headers)
    assert updated.status_code == 200, updated.json
    assert updated.json["data"]["contract_type"] == "form"
    assert updated.json["data"]["contract_data"] == before
