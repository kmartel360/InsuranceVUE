from copy import deepcopy
from datetime import date, timedelta
from uuid import uuid4

import models
from app.services import coverage_builder_rewrite_source
from tests.test_coverage_builder_rewrite_forms import (
    _create_form,
    _placement,
    _publish_component,
    _publish_form,
    _publish_page,
)
from tests.test_policy_rewrite_auto_quotes import _quote_payload, _rewrite_auto_setup


def _source_field(key, label, field_type, source):
    return {
        "id": str(uuid4()),
        "key": key,
        "label": label,
        "type": field_type,
        "required": False,
        "checkbox_label_position": "left",
        "options": [],
        "source": source,
    }


def _location_component_payload():
    fields = [
        _source_field(
            "account_name",
            "Account name",
            "text",
            {"entity": "account", "attribute": "name"},
        ),
        _source_field(
            "account_address",
            "Account address",
            "address",
            {"entity": "account", "attribute": "address"},
        ),
    ]
    return {
        "name": "Commercial location",
        "description": "",
        "definition": {
            "schema_version": 1,
            "layout": "compact",
            "sections": [{
                "id": str(uuid4()),
                "title": "Location",
                "columns": 1,
                "groups": [{
                    "id": str(uuid4()),
                    "title": "Insured details",
                    "column": 1,
                    "fields": fields,
                }],
            }],
        },
    }


def test_form_quote_freezes_location_values_and_admin_correction_preserves_financials(
    compat_asgi_client, db, make_user, admin_headers, auth_headers, monkeypatch,
):
    account, member, company, line, agreement = _rewrite_auto_setup(db, make_user)
    line.name = "Rewrite Commercial Property"
    line.coverage_type = None

    client = compat_asgi_client
    component = _publish_component(
        client,
        admin_headers,
        "Commercial location",
        payload=_location_component_payload(),
    )
    field_ids = {
        field["key"]: field["id"]
        for field in component["definition"]["sections"][0]["groups"][0]["fields"]
    }
    page = _publish_page(client, admin_headers, [component], name="Location details")
    page_placement = _placement(page, "location")
    page_placement["scope"] = "location"
    form_response = _create_form(
        client, admin_headers, [page_placement], name="Commercial property form"
    )
    published_form = _publish_form(client, admin_headers, form_response)
    assert published_form.status_code == 200, published_form.get_json()
    line.coverage_builder_rewrite_form_id = published_form.get_json()["data"]["id"]
    db.session.commit()

    source_context = {
        "account": {
            "customer_code": account.customer_code,
            "name": "Example Holdings",
            "phone": None,
            "email": None,
            "address": {
                "address1": "18 Main Street",
                "address2": None,
                "city": "Ottawa",
                "province": "ON",
                "postal_code": "K1A 0A1",
            },
        },
        "members": [],
        "primary_insured_id": None,
    }
    monkeypatch.setattr(
        coverage_builder_rewrite_source,
        "build_source_context",
        lambda _customer_code: source_context,
    )

    start_date = date.today() + timedelta(days=10)
    payload = _quote_payload(
        member,
        company,
        line,
        agreement,
        start_date=start_date.isoformat(),
        expiry_date=(start_date + timedelta(days=365)).isoformat(),
        contract_data={
            "policy_answers": {},
            "locations": [{
                "location_id": str(uuid4()),
                "address": {"address1": "18 Main Street", "city": "Ottawa", "province": "ON"},
                "answers": {},
            }],
        },
    )
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    created = client.post(base, json=payload, headers=admin_headers)
    assert created.status_code == 201, created.json
    quote = created.json["data"]

    reviewed = client.post(
        f"{base}/{quote['id']}/review",
        json={"version": quote["version"]},
        headers=admin_headers,
    )
    assert reviewed.status_code == 200, reviewed.json
    review_revision = models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote["id"], revision_type="review",
    ).one()
    location_contract = review_revision.contract_snapshot["contract_data"]["locations"][0]
    block_id = page["definition"]["components"][0]["id"]
    frozen_block = location_contract["locked_answers"][page_placement["id"]][block_id]
    assert frozen_block[field_ids["account_name"]] == "Example Holdings"
    assert frozen_block[f'{field_ids["account_address"]}:address1'] == "18 Main Street"

    issued = client.post(
        f"{base}/{quote['id']}/issue",
        json={"version": quote["version"], "financials": None},
        headers=admin_headers,
    )
    assert issued.status_code == 200, issued.json
    issued_quote = issued.json["data"]
    issue_revision = models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote["id"], revision_type="issue",
    ).one()
    before_contract = deepcopy(issue_revision.contract_snapshot["contract_data"])
    transaction = models.PolicyRewriteTransaction.query.filter_by(
        quote_id=quote["id"]
    ).one()
    before_financials = (
        transaction.transaction_type,
        transaction.premium,
        transaction.gross_commission,
        transaction.brokerage_amount,
        transaction.branch_amount,
        transaction.agent_amount,
        transaction.status,
    )
    transaction_count = models.PolicyRewriteTransaction.query.filter_by(
        quote_id=quote["id"]
    ).count()

    assets_path = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes/{quote['id']}/assets"
    denied = client.put(
        assets_path,
        json={"version": issued_quote["version"], "contract_data": before_contract},
        headers=auth_headers,
    )
    assert denied.status_code == 403

    source_context["account"]["address"]["address1"] = "99 Updated Road"
    corrected = deepcopy(before_contract)
    corrected["locations"][0]["address"]["address1"] = "99 Updated Road"
    saved = client.put(
        assets_path,
        json={"version": issued_quote["version"], "contract_data": corrected},
        headers=admin_headers,
    )
    assert saved.status_code == 200, saved.json
    assert saved.json["data"]["revision_type"] == "asset_baseline"
    assert saved.json["data"]["quote"]["version"] == issued_quote["version"] + 1

    asset_revision = models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote["id"], revision_type="asset_baseline",
    ).one()
    saved_location = asset_revision.contract_snapshot["contract_data"]["locations"][0]
    saved_block = saved_location["locked_answers"][page_placement["id"]][block_id]
    assert saved_location["address"]["address1"] == "99 Updated Road"
    assert saved_block[f'{field_ids["account_address"]}:address1'] == "99 Updated Road"
    assert models.PolicyRewriteChange.query.filter_by(quote_id=quote["id"]).count() == 0
    assert models.PolicyRewriteTransaction.query.filter_by(quote_id=quote["id"]).count() == transaction_count
    transaction = models.PolicyRewriteTransaction.query.filter_by(
        quote_id=quote["id"]
    ).one()
    assert (
        transaction.transaction_type,
        transaction.premium,
        transaction.gross_commission,
        transaction.brokerage_amount,
        transaction.branch_amount,
        transaction.agent_amount,
        transaction.status,
    ) == before_financials

    stale = client.put(
        assets_path,
        json={"version": issued_quote["version"], "contract_data": corrected},
        headers=admin_headers,
    )
    assert stale.status_code == 409, stale.json
