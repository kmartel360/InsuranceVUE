from datetime import date, timedelta
from decimal import Decimal

import models

from tests.test_policy_rewrite_auto_quotes import _quote_payload, _rewrite_auto_setup


def home_contract():
    return {
        "schema_version": 2,
        "locations": [{
            "location_id": "location-1",
            "policy_type": "homeowner",
            "property": {
                "risk_address": "10 Main Street",
                "risk_city": "Toronto",
                "risk_province": "ON",
                "risk_postal_code": "M1M 1M1",
                "year_built": 2000,
            },
            "coverages": [{
                "code": "dwelling",
                "label": "Residence",
                "status": "included",
                "limit_amount": 600000,
                "premium": 1200,
                "source_pages": [4],
            }],
        }],
    }


def first_location(contract_data):
    return contract_data["locations"][0]


def test_home_quote_create_review_issue_uses_shared_lifecycle_without_legacy_writes(
    compat_asgi_client, db, make_user, admin_headers,
):
    account, member, company, line, agreement = _rewrite_auto_setup(db, make_user)
    line.name = "Rewrite Home"
    line.coverage_type = "home"
    line.business_segment = "personal"
    agreement.commission_rate = Decimal("0.15")
    models.UserCommissionAgreement.query.one().user_percentage = Decimal("65")
    db.session.commit()

    payload = _quote_payload(member, company, line, agreement)
    start_date = date.today() - timedelta(days=30)
    expiry_date = start_date + timedelta(days=365)
    payload["start_date"] = start_date.isoformat()
    payload["expiry_date"] = expiry_date.isoformat()
    payload["contract_data"] = home_contract()
    client = compat_asgi_client
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    response = client.post(
        base,
        json=payload,
        headers=admin_headers,
    )
    assert response.status_code == 201, response.json
    quote = response.json["data"]
    assert first_location(quote["contract_data"])["policy_type"] == "homeowner"
    assert "auto_contract" not in quote
    assert first_location(models.PolicyRewriteQuote.query.one().contract_data)["policy_type"] == "homeowner"

    incomplete_contract = home_contract()
    first_location(incomplete_contract)["property"]["risk_city"] = " "
    payload["version"] = quote["version"]
    payload["contract_data"] = incomplete_contract
    incomplete_update = client.put(
        f"{base}/{quote['id']}",
        json=payload,
        headers=admin_headers,
    )
    assert incomplete_update.status_code == 200, incomplete_update.json
    quote = incomplete_update.json["data"]
    blocked_review = client.post(
        f"{base}/{quote['id']}/review",
        json={"version": quote["version"]},
        headers=admin_headers,
    )
    assert blocked_review.status_code == 422, blocked_review.json
    assert "City" in blocked_review.json["message"]
    assert models.PolicyRewriteRevision.query.count() == 0

    payload["version"] = quote["version"]
    payload["contract_data"] = home_contract()
    updated = client.put(
        f"{base}/{quote['id']}",
        json=payload,
        headers=admin_headers,
    )
    assert updated.status_code == 200, updated.json
    quote = updated.json["data"]
    assert first_location(quote["contract_data"])["property"]["risk_city"] == "Toronto"

    reviewed = client.post(
        f"{base}/{quote['id']}/review",
        json={"version": quote["version"]},
        headers=admin_headers,
    )
    assert reviewed.status_code == 200, reviewed.json
    revision = models.PolicyRewriteRevision.query.one()
    snapshot_location = first_location(revision.contract_snapshot["contract_data"])
    assert snapshot_location["policy_type"] == "homeowner"
    assert snapshot_location["property"]["year_built"] == 2000
    assert "auto_contract" not in revision.contract_snapshot

    issued = client.post(
        f"{base}/{quote['id']}/issue",
        json={"version": quote["version"], "financials": None},
        headers=admin_headers,
    )
    assert issued.status_code == 200, issued.json
    assert issued.json["data"]["status"] == "issued"
    assert issued.json["data"]["transaction"]["transaction_type"] == "NBS"
    assert issued.json["data"]["transaction"]["status"] == "pending"
    assert models.PolicyRewriteQuote.query.one().status == "issued"
    assert models.PolicyTerm.query.count() == 0
    assert models.HomePolicy.query.count() == 0
    assert models.PolicyRewriteTransaction.query.count() == 1

    assert len(client.get(base, headers=admin_headers).json["data"]) == 1
    auto_list = client.get(base, query_string={"coverage_type": "auto"}, headers=admin_headers)
    assert auto_list.status_code == 200, auto_list.json
    assert auto_list.json["data"] == []
    home_list = client.get(base, query_string={"coverage_type": "home"}, headers=admin_headers)
    assert home_list.status_code == 200, home_list.json
    assert [row["id"] for row in home_list.json["data"]] == [quote["id"]]

    path = f"{base}/{quote['id']}"
    change_start = start_date + timedelta(days=10)
    started = client.post(
        f"{path}/changes",
        json={
            "version": issued.json["data"]["version"],
            "effective_at": f"{change_start.isoformat()}T12:00",
        },
        headers=admin_headers,
    )
    assert started.status_code == 201, started.json
    change = started.json["data"]["change"]
    contract = home_contract()
    first_location(contract)["property"]["year_built"] = 2001
    changed = client.put(
        f"{path}/changes/{change['id']}",
        json={
            "version": started.json["data"]["version"],
            "effective_at": change["effective_at"],
            "named_insured_ids": [member.id],
            "contract_data": contract,
            "policy_information": change["contract_snapshot"]["policy_information"],
            "premium": None,
        },
        headers=admin_headers,
    )
    assert changed.status_code == 200, changed.json
    changed_snapshot = changed.json["data"]["change"]["contract_snapshot"]
    assert first_location(changed_snapshot["contract_data"])["property"]["year_built"] == 2001
    reviewed_change = client.post(
        f"{path}/changes/{change['id']}/review",
        json={"version": changed.json["data"]["version"]},
        headers=admin_headers,
    )
    assert reviewed_change.status_code == 200, reviewed_change.json
    issued_change = client.post(
        f"{path}/changes/{change['id']}/issue",
        json={"version": changed.json["data"]["version"], "financials": None},
        headers=admin_headers,
    )
    assert issued_change.status_code == 200, issued_change.json
    assert issued_change.json["data"]["change"]["status"] == "issued"

    renewal_expiry = expiry_date + timedelta(days=365)
    renewal_agreement = models.CommissionCompanyAgreement(
        insurance_company_id=company.id,
        line_of_business_id=line.id,
        transaction_types="RWL",
        commission_rate=Decimal("0.15"),
        effective_date=expiry_date,
    )
    db.session.add_all([
        renewal_agreement,
        models.BrokerageBranchAgreement(
            brokerage_id=account.brokerage_id,
            branch_id=account.branch_id,
            transaction_type="RWL",
            brokerage_percentage=Decimal("10"),
        ),
        models.UserCommissionAgreement(
            branch_id=account.branch_id,
            user_id=account.writing_user_id,
            transaction_type="RWL",
            user_percentage=Decimal("65"),
        ),
    ])
    db.session.commit()
    renewal = client.post(
        f"{path}/renewals",
        json={
            "version": issued_change.json["data"]["version"],
            "commission_agreement_id": renewal_agreement.id,
            "expiry_date": renewal_expiry.isoformat(),
            "premium": "1300.00",
        },
        headers=admin_headers,
    )
    assert renewal.status_code == 201, renewal.json
    renewed_location = first_location(renewal.json["data"]["renewal"]["contract_data"])
    assert renewed_location["property"]["year_built"] == 2001
    assert renewed_location["coverages"][0]["premium"] is None
    assert renewed_location["coverages"][0]["source_pages"] == []
    renewal_row = models.PolicyRewriteQuote.query.filter_by(renewal_of_id=quote["id"]).one()
    source_location = first_location(renewal_row.renewal_source_snapshot["contract_data"])
    assert source_location["coverages"][0]["source_pages"] == [4]

    cancellation_date = date.today() + timedelta(days=1)
    cancellation_effective = f"{cancellation_date.isoformat()}T12:00"
    cancellation_preview = client.post(
        f"{path}/cancellations/preview",
        json={
            "version": renewal.json["data"]["version"],
            "effective_at": cancellation_effective,
        },
        headers=admin_headers,
    )
    assert cancellation_preview.status_code == 200, cancellation_preview.json
    preview_snapshot = cancellation_preview.json["data"]["contract_snapshot"]
    assert first_location(preview_snapshot["contract_data"])["property"]["year_built"] == 2001
    cancellation = client.post(
        f"{path}/cancellations",
        json={
            "version": renewal.json["data"]["version"],
            "effective_at": cancellation_effective,
            "affected_change_ids": cancellation_preview.json["data"]["affected_change_ids"],
            "premium": "-1300.00",
            "financials": None,
        },
        headers=admin_headers,
    )
    assert cancellation.status_code == 201, cancellation.json
    cancelled_snapshot = cancellation.json["data"]["cancellations"][0]["contract_snapshot"]
    assert first_location(cancelled_snapshot["contract_data"])["property"]["year_built"] == 2001