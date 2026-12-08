from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

import models
from app.extensions import db
from app.services.policy import rewrite_lines
from tests.test_policy_rewrite_pdf_lifecycle import (
    pdf_quote, clock, issued_policy, data, version, change, bind, evidence, MONEY,
)
from tests.test_account_reset import enable, preview, reset


def expected_renewal_contract(contract_data):
    line = models.LineOfBusiness.query.filter_by(coverage_type="auto").one()
    return rewrite_lines.copy_contract_for_renewal(line, contract_data)


@pytest.fixture(autouse=True)
def renewal_clock(clock, pdf_quote, monkeypatch):
    from app.services.policy import rewrite_renewal_service
    from app.services.policy import rewrite_cancellation_service

    renewal_date = datetime.fromisoformat(pdf_quote[0]["expiry"]).date() if pdf_quote[0]["expiry"] else clock.replace(year=clock.year + 1)
    now = datetime.combine(renewal_date - timedelta(days=30), datetime.min.time(), timezone.utc).replace(hour=17)

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz) if tz else now.replace(tzinfo=None)

    monkeypatch.setattr(rewrite_renewal_service, "datetime", FixedDatetime)
    monkeypatch.setattr(rewrite_cancellation_service, "datetime", FixedDatetime)


@pytest.fixture
def renewal_agreements(issued_policy, clock):
    _, _, _, account, original = issued_policy
    early = models.CommissionCompanyAgreement(
        insurance_company_id=original.insurance_company_id, line_of_business_id=original.line_of_business_id,
        transaction_types="RWL", commission_rate=Decimal(".15"),
        effective_date=clock,
    )
    successor = models.CommissionCompanyAgreement(
        insurance_company_id=original.insurance_company_id, line_of_business_id=original.line_of_business_id,
        transaction_types="RWL", commission_rate=Decimal(".20"),
        effective_date=clock + timedelta(days=28),
    )
    db.session.add_all([
        early, successor,
        models.BrokerageBranchAgreement(
            brokerage_id=account.brokerage_id, branch_id=account.branch_id, transaction_type="RWL",
            brokerage_percentage=Decimal("10"),
        ),
        models.UserCommissionAgreement(
            branch_id=account.branch_id, user_id=account.writing_user_id, transaction_type="RWL",
            user_percentage=Decimal("65"),
        ),
    ])
    db.session.commit()
    return early, successor


def prepare(client, path, headers, opening, agreement, issuance, premium="5000"):
    expiry = datetime.fromisoformat(opening["expiry_date"]).date()
    return data(client.post(path + "/renewals", headers=headers, json={
        "version": version(client, path, headers), "commission_agreement_id": agreement.id,
        "insurer_issued_at": issuance, "premium": premium,
        "expiry_date": expiry.replace(year=expiry.year + 1).isoformat(),
    }), 201)["renewal"]


def issue(client, path, headers, renewal, financials=None):
    new_path = path.rsplit("/", 1)[0] + f"/{renewal['id']}"
    data(client.post(new_path + "/review", headers=headers, json={"version": renewal["version"]}))
    return new_path, data(client.post(new_path + "/issue", headers=headers,
                                     json={"version": renewal["version"], "financials": financials}))


def test_renewal_date_selection_loads_automatically_and_preserves_current_eligible_agreement(issued_policy, renewal_agreements, admin_headers):
    client, path, opening, _, current = issued_policy
    _, successor = renewal_agreements
    current.transaction_types = "NBS,RWL"
    db.session.commit()
    options = data(client.get(path + "/renewals/options", headers=admin_headers))
    assert options["insurer_agreement_date"] == opening["expiry_date"]
    assert options["selected_agreement_id"] == current.id
    assert next(row for row in options["agreements"] if row["id"] == successor.id)["eligible"]
    start = datetime.fromisoformat(opening["expiry_date"]).date()
    renewal = data(client.post(path + "/renewals", headers=admin_headers, json={
        "version": version(client, path, admin_headers), "premium": "1000",
        "expiry_date": start.replace(year=start.year + 1).isoformat(),
    }), 201)["renewal"]
    assert renewal["commission_agreement_id"] == current.id
    assert renewal["insurer_issued_at"] is None


def test_direct_renewal_resolves_agreement_without_an_issuance_date_or_manual_selection(issued_policy, renewal_agreements, admin_headers):
    client, path, opening, _, current = issued_policy
    current.transaction_types = "NBS,RWL"
    db.session.commit()
    start = datetime.fromisoformat(opening["expiry_date"]).date()
    result = data(client.post(path + "/renewals/issue", headers=admin_headers, json={
        "version": version(client, path, admin_headers), "premium": "1000",
        "expiry_date": start.replace(year=start.year + 1).isoformat(), "financials": None,
    }), 201)["renewal"]
    assert result["status"] == "issued"
    assert result["insurer_issued_at"] is None
    assert result["commission_agreement_id"] == current.id
    assert result["commission_basis"]["insurer_agreement_date"] == opening["expiry_date"]


def test_unique_named_renewal_successor_is_selected_without_guessing_other_rates(issued_policy, renewal_agreements):
    from types import SimpleNamespace
    from app.services.policy import rewrite_renewal_service as service
    _, _, opening, account, current = issued_policy
    other, successor = renewal_agreements
    other.label = "Other Commercial"
    successor.label = "Totten Commercial"
    db.session.commit()
    basis = deepcopy(opening["commission_basis"])
    basis["company"]["label"] = "Totten Commercial"
    predecessor = SimpleNamespace(insurance_company_id=current.insurance_company_id, line_of_business_id=current.line_of_business_id,
        commission_agreement_id=current.id, expiry_date=datetime.fromisoformat(opening["expiry_date"]).date(), commission_basis=basis)
    _, selected = service.agreement_options(predecessor, account)
    assert selected == successor.id


def test_renewal_date_selection_rejects_expired_override_and_accepts_valid_override(issued_policy, renewal_agreements, admin_headers):
    client, path, opening, _, _ = issued_policy
    expired, valid = renewal_agreements
    start = datetime.fromisoformat(opening["expiry_date"]).date()
    expired.end_date = start - timedelta(days=1)
    db.session.commit()
    body = {"version": version(client, path, admin_headers), "premium": "1000", "expiry_date": start.replace(year=start.year + 1).isoformat(), "commission_agreement_id": expired.id}
    assert client.post(path + "/renewals", headers=admin_headers, json=body).status_code == 422
    body["commission_agreement_id"] = valid.id
    renewal = data(client.post(path + "/renewals", headers=admin_headers, json=body), 201)["renewal"]
    assert renewal["commission_agreement_id"] == valid.id
    assert renewal["commission_basis"]["company"]["rate"] == "0.2000"
    assert renewal["commission_basis"]["insurer_agreement_date"] == opening["expiry_date"]


def test_renewal_issue_window_boundary_allows_45_days_but_not_46(clock):
    from app.services.policy import rewrite_renewal_service as service
    now = service.datetime.now(service.changes.TORONTO).date()
    service.require_issue_window(now + timedelta(days=45))
    with pytest.raises(service.PolicyRewriteQuoteError, match="45 days before renewal"):
        service.require_issue_window(now + timedelta(days=46))


def test_renewal_starts_all_application_remarks_blank_without_erasing_predecessor(
    issued_policy, renewal_agreements, admin_headers, clock,
):
    from app.services.policy.rewrite_change_service import active_tip, issued_snapshot
    client, path, opening, _, _ = issued_policy
    agreement, _ = renewal_agreements
    quote = db.session.get(models.PolicyRewriteQuote, opening["id"])
    correction = deepcopy(issued_snapshot(quote, active_tip(quote))["contract_data"])
    for driver in correction.get("drivers", []):
        driver.pop("member_snapshot", None)
    correction["application_remarks"] = {
        "underwriter_name": "Previous term approval",
        "home_cross_file": "applicable", "home_policy_number": "HOME-OLD",
        "ownership_reviewed": True,
        "vehicle_records": [{"vehicle_key": correction["vehicles"][0]["vehicle_key"],
                             "coverage_discussions": {"collision": "declined"}}],
    }
    data(client.put(path + "/assets", headers=admin_headers, json={
        "version": version(client, path, admin_headers), "contract_data": correction,
    }))
    db.session.expire_all()
    corrected_source = deepcopy(issued_snapshot(quote, active_tip(quote)))
    renewal = prepare(client, path, admin_headers, opening, agreement, f"{clock}T12:00")
    assert "application_remarks" not in renewal["contract_data"]
    renewed = db.session.get(models.PolicyRewriteQuote, renewal["id"])
    assert renewed.renewal_source_snapshot["contract_data"]["application_remarks"] == correction["application_remarks"]
    assert issued_snapshot(quote, active_tip(quote)) == corrected_source


@pytest.mark.parametrize("financials", [None, {"statement_month": "2027-01"}])
def test_one_step_renewal_issues_current_contract_without_a_persisted_draft(issued_policy, renewal_agreements, admin_headers, clock, financials):
    client, path, opening, _, _ = issued_policy
    agreement, _ = renewal_agreements
    start = datetime.fromisoformat(opening["expiry_date"]).date()
    frozen = evidence()
    response = client.post(path + "/renewals/issue", headers=admin_headers, json={
        "version": version(client, path, admin_headers), "commission_agreement_id": agreement.id,
        "insurer_issued_at": f"{clock + timedelta(days=12)}T12:00", "premium": "0.00",
        "expiry_date": start.replace(year=start.year + 1).isoformat(), "financials": financials,
    })
    result = data(response, 201)["renewal"]
    assert result["status"] == "issued"
    assert result["contract_data"] == expected_renewal_contract(opening["contract_data"])
    assert result["named_insureds"] == opening["named_insureds"]
    assert result["transaction"]["transaction_type"] == "RWL"
    assert result["transaction"]["status"] == ("confirmed" if financials else "pending")
    assert models.PolicyRewriteQuote.query.filter_by(renewal_of_id=opening["id"], status="quote").count() == 0
    assert models.PolicyRewriteQuote.query.filter_by(renewal_of_id=opening["id"], status="issued").count() == 1
    assert all(evidence()[key] == value for key, value in frozen.items())


def test_one_step_renewal_rolls_back_creation_and_issue_on_audit_failure(issued_policy, renewal_agreements, admin_headers, clock, monkeypatch):
    from app.routers import policy_rewrite_renewals as api
    client, path, opening, _, _ = issued_policy
    agreement, _ = renewal_agreements
    start = datetime.fromisoformat(opening["expiry_date"]).date()
    loaded_version = version(client, path, admin_headers)
    def fail(*args, **kwargs):
        raise RuntimeError("audit failed")
    monkeypatch.setattr(api, "create_audit_log", fail)
    response = client.post(path + "/renewals/issue", headers=admin_headers, json={
        "version": loaded_version, "commission_agreement_id": agreement.id,
        "insurer_issued_at": f"{clock + timedelta(days=12)}T12:00", "premium": "1000",
        "expiry_date": start.replace(year=start.year + 1).isoformat(), "financials": None,
    })
    assert response.status_code == 500
    assert models.PolicyRewriteQuote.query.filter_by(renewal_of_id=opening["id"]).count() == 0
    assert version(client, path, admin_headers) == loaded_version
    assert models.PolicyRewriteTransaction.query.filter_by(transaction_type="RWL").count() == 0


def test_one_step_renewal_copies_latest_issued_change_and_rejects_duplicate_or_stale_requests(issued_policy, renewal_agreements, admin_headers, clock):
    client, path, opening, _, _ = issued_policy
    agreement, _ = renewal_agreements
    bind(client, path, admin_headers, change(client, path, admin_headers, f"{clock + timedelta(days=40)}T00:01", "0", "3000000"))
    current = data(client.get(path + "/changes", headers=admin_headers))["latest_contract"]
    start = datetime.fromisoformat(opening["expiry_date"]).date()
    payload = {"version": version(client, path, admin_headers), "commission_agreement_id": agreement.id,
               "insurer_issued_at": f"{clock + timedelta(days=12)}T12:00", "premium": "1000",
               "expiry_date": start.replace(year=start.year + 1).isoformat(), "financials": None}
    renewed = data(client.post(path + "/renewals/issue", headers=admin_headers, json=payload), 201)["renewal"]
    assert renewed["contract_data"] == expected_renewal_contract(current["contract_data"])
    assert renewed["named_insureds"] == current["named_insureds"]
    assert renewed["policy_information"] == current["policy_information"]
    assert client.post(path + "/renewals/issue", headers=admin_headers, json=payload).status_code == 409
    payload["version"] = version(client, path, admin_headers)
    assert client.post(path + "/renewals/issue", headers=admin_headers, json=payload).status_code == 409
    assert models.PolicyRewriteQuote.query.filter_by(renewal_of_id=opening["id"]).count() == 1


def test_one_step_renewal_invalid_financials_do_not_create_a_term(issued_policy, renewal_agreements, admin_headers, clock):
    client, path, opening, _, _ = issued_policy
    agreement, _ = renewal_agreements
    start = datetime.fromisoformat(opening["expiry_date"]).date()
    loaded_version = version(client, path, admin_headers)
    response = client.post(path + "/renewals/issue", headers=admin_headers, json={
        "version": loaded_version, "commission_agreement_id": agreement.id,
        "insurer_issued_at": f"{clock + timedelta(days=12)}T12:00", "premium": "1000",
        "expiry_date": start.replace(year=start.year + 1).isoformat(), "financials": {"statement_month": "2027-13"},
    })
    assert response.status_code == 422
    assert models.PolicyRewriteQuote.query.filter_by(renewal_of_id=opening["id"]).count() == 0
    assert version(client, path, admin_headers) == loaded_version


def test_withdraw_renewal_draft_retains_review_and_leaves_predecessor_issued(issued_policy, renewal_agreements, admin_headers, clock):
    client, path, opening, _, _ = issued_policy
    agreement, _ = renewal_agreements
    renewal = prepare(client, path, admin_headers, opening, agreement, f"{clock + timedelta(days=12)}T12:00")
    renewal_path = path.rsplit("/", 1)[0] + f"/{renewal['id']}"
    reviewed = client.post(renewal_path + "/review", headers=admin_headers, json={"version": renewal["version"]})
    assert reviewed.status_code == 200
    snapshot = models.PolicyRewriteRevision.query.filter_by(quote_id=renewal["id"], revision_type="review").one().contract_snapshot
    response = client.post(renewal_path + "/withdraw", headers=admin_headers, json={"version": renewal["version"]})
    assert response.status_code == 200, response.json
    assert response.json["data"]["quote"]["status"] == "withdrawn"
    assert models.PolicyRewriteRevision.query.filter_by(quote_id=renewal["id"], revision_type="review").one().contract_snapshot == snapshot
    assert models.PolicyRewriteQuote.query.filter_by(id=opening["id"]).one().status == "issued"
    assert models.PolicyRewriteTransaction.query.filter_by(quote_id=renewal["id"]).count() == 0


def test_real_pdf_renewal_uses_renewal_date_and_explicit_rate_override(
    issued_policy, renewal_agreements, admin_headers, clock,
):
    client, path, opening, _, _ = issued_policy
    early, _ = renewal_agreements
    frozen = evidence()
    options = data(client.get(path + "/renewals/options", headers=admin_headers, query_string={
        "insurer_issued_at": f"{clock + timedelta(days=12)}T12:00",
    }))
    assert options["insurer_agreement_date"] == opening["expiry_date"]
    assert early.id in [row["id"] for row in options["agreements"] if row["eligible"]]
    renewal = prepare(client, path, admin_headers, opening, early, f"{clock + timedelta(days=12)}T12:00")
    assert renewal["commission_basis"]["company"]["rate"] == "0.1500"
    assert renewal["start_date"] == opening["expiry_date"]
    assert renewal["premium"] == 5000
    assert renewal["contract_data"] == expected_renewal_contract(opening["contract_data"])
    assert renewal["opening_type"] == "RWL"
    new_path, renewal = issue(client, path, admin_headers, renewal)
    assert renewal["transaction"]["transaction_type"] == "RWL"
    assert renewal["transaction"]["status"] == "pending"
    confirmed = data(client.post(new_path + "/finalize-financials", headers=admin_headers,
                                json={"version": renewal["version"], "statement_month": "2027-01"}))
    assert tuple(confirmed["transaction"][field] for field in MONEY) == (750, 75, 187.5, 487.5)
    assert data(client.get(new_path, headers=admin_headers))["financial_summary"]["net_term_premium"] == 5000
    assert all(evidence()[key] == value for key, value in frozen.items())
    assert data(client.get(path, headers=admin_headers))["financial_summary"]["net_term_premium"] == opening["premium"]
    reviews = models.PolicyRewriteRevision.query.filter_by(quote_id=renewal["id"]).order_by(models.PolicyRewriteRevision.id).all()
    assert reviews[0].contract_snapshot == reviews[1].contract_snapshot
    assert reviews[1].contract_snapshot["_renewal"]["renewal_of_id"] == opening["id"]


def test_stale_renewal_requires_new_draft_and_never_overwrites_old_edits(
    issued_policy, renewal_agreements, admin_headers, clock,
):
    client, path, opening, _, _ = issued_policy
    early, _ = renewal_agreements
    renewal = prepare(client, path, admin_headers, opening, early, f"{clock + timedelta(days=12)}T12:00")
    stale_contract = deepcopy(renewal["contract_data"])
    bind(client, path, admin_headers, change(
        client, path, admin_headers, f"{clock + timedelta(days=40)}T00:01", "0", "3000000",
    ))
    new_path = path.rsplit("/", 1)[0] + f"/{renewal['id']}"
    response = client.post(new_path + "/review", headers=admin_headers, json={"version": renewal["version"]})
    assert response.status_code == 409
    assert data(client.get(new_path, headers=admin_headers))["contract_data"] == stale_contract
    fresh = prepare(client, path, admin_headers, opening, early, f"{clock + timedelta(days=12)}T12:00")
    assert fresh["id"] != renewal["id"]
    assert fresh["contract_data"] != stale_contract
    issue(client, path, admin_headers, fresh)


def test_expiry_at_toronto_boundary_does_not_historicize_predecessor_early(
    issued_policy, renewal_agreements, admin_headers, clock, monkeypatch,
):
    from app.services.policy import rewrite_cancellation_service as cancellation_service
    from app.services.policy.rewrite_change_service import TORONTO

    client, path, opening, _, _ = issued_policy
    early, _ = renewal_agreements
    renewal = prepare(client, path, admin_headers, opening, early, f"{clock + timedelta(days=12)}T12:00")
    new_path, _ = issue(client, path, admin_headers, renewal)
    boundary = datetime.fromisoformat(opening["expiry_date"] + "T00:01").replace(tzinfo=TORONTO).astimezone(timezone.utc)
    now = boundary - timedelta(seconds=1)

    class Boundary(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz)

    monkeypatch.setattr(cancellation_service, "datetime", Boundary)
    assert data(client.get(path, headers=admin_headers))["term_state"] == "in_force"
    assert data(client.get(new_path, headers=admin_headers))["term_state"] == "future"
    now = boundary
    assert data(client.get(path, headers=admin_headers))["term_state"] == "expired"
    assert data(client.get(new_path, headers=admin_headers))["term_state"] == "in_force"


def test_renewal_rejects_future_issuance_unknown_premium_wrong_agreement_and_duplicate(
    issued_policy, renewal_agreements, admin_headers, clock,
):
    client, path, opening, _, _ = issued_policy
    early, successor = renewal_agreements
    early.end_date = datetime.fromisoformat(opening["expiry_date"]).date() - timedelta(days=1)
    db.session.commit()
    payload = {
        "version": opening["version"], "commission_agreement_id": early.id,
        "insurer_issued_at": f"{clock + timedelta(days=12)}T12:00", "premium": "5000",
        "expiry_date": datetime.fromisoformat(opening["expiry_date"]).date().replace(year=2028).isoformat(),
    }
    assert client.post(path + "/renewals", headers=admin_headers, json=payload).status_code == 422
    payload["commission_agreement_id"] = successor.id
    from app.services.policy import rewrite_renewal_service as service
    future = service.datetime.now(service.changes.TORONTO).date() + timedelta(days=1)
    for patch in ({"premium": None}, {"insurer_issued_at": f"{future}T12:00"}):
        assert client.post(path + "/renewals", headers=admin_headers, json={**payload, **patch}).status_code == 422
    renewal = prepare(client, path, admin_headers, opening, successor, f"{clock + timedelta(days=29)}T12:00", "0")
    assert renewal["commission_basis"]["company"]["rate"] == "0.2000"
    issue(client, path, admin_headers, renewal, {"statement_month": "2027-01"})
    payload["version"] = version(client, path, admin_headers)
    assert client.post(path + "/renewals", headers=admin_headers, json=payload).status_code == 409


def test_renewal_reset_removes_chain_without_nulling_constrained_context(
    issued_policy, renewal_agreements, admin_headers, clock, tmp_path, monkeypatch,
):
    from app.utils.documents.file_storage import FileStorageService

    client, path, opening, account, _ = issued_policy
    early, _ = renewal_agreements
    renewal = prepare(client, path, admin_headers, opening, early, f"{clock + timedelta(days=12)}T12:00")
    issue(client, path, admin_headers, renewal)
    monkeypatch.setattr(FileStorageService, "BASE_UPLOAD_DIR", tmp_path)
    enable(db)
    account.is_test_data = True
    db.session.commit()
    code = account.customer_code
    data(reset(client, code, admin_headers, preview(client, code, admin_headers)))
    assert models.PolicyRewriteQuote.query.count() == models.PolicyRewriteTransaction.query.count() == 0


def test_cancelled_predecessor_blocks_renewal_but_issued_child_is_independent(
    issued_policy, renewal_agreements, admin_headers, clock,
):
    from tests.test_policy_rewrite_cancellations import cancel, restore

    client, path, opening, _, _ = issued_policy
    early, _ = renewal_agreements
    draft = prepare(client, path, admin_headers, opening, early, f"{clock + timedelta(days=12)}T12:00")
    result = cancel(client, path, admin_headers, f"{clock + timedelta(days=20)}T00:01", "0")
    payload = {
        "version": result["version"], "commission_agreement_id": early.id,
        "insurer_issued_at": f"{clock + timedelta(days=12)}T12:00", "premium": "5000",
        "expiry_date": datetime.fromisoformat(opening["expiry_date"]).date().replace(year=2028).isoformat(),
    }
    assert client.post(path + "/renewals", headers=admin_headers, json=payload).status_code == 409
    new_path = path.rsplit("/", 1)[0] + f"/{draft['id']}"
    assert client.post(new_path + "/review", headers=admin_headers, json={"version": draft["version"]}).status_code == 409
    restore(client, path, admin_headers, result, "reinstate")
    new_path, issued = issue(client, path, admin_headers, draft)
    frozen = deepcopy(issued)
    # Predecessor cannot be cancelled while an active issued renewal term exists.
    blocked_preview = client.post(
        path + "/cancellations/preview",
        headers=admin_headers,
        json={"version": version(client, path, admin_headers), "effective_at": f"{clock + timedelta(days=20)}T00:01"},
    )
    assert blocked_preview.status_code == 409
    assert data(client.get(new_path, headers=admin_headers))["version"] == frozen["version"]
    assert data(client.get(new_path, headers=admin_headers))["recorded_status"] == "issued"
    # Once the renewal is cancelled, cancelling the predecessor is permitted without altering renewal history.
    cancel_renewal = client.post(
        new_path + "/renewal-cancellation",
        headers=admin_headers,
        json={"version": frozen["version"], "affected_change_ids": [], "financials": None},
    )
    assert cancel_renewal.status_code == 201, cancel_renewal.json
    cancel(client, path, admin_headers, f"{clock + timedelta(days=20)}T00:01", "0")
    assert data(client.get(new_path, headers=admin_headers))["recorded_status"] == "cancelled"


def test_renewal_change_and_cancellation_use_renewal_basis_not_old_nbs(
    issued_policy, renewal_agreements, admin_headers, clock, monkeypatch,
):
    from app.services.policy import rewrite_change_service as changes
    from app.services.policy import rewrite_cancellation_service as cancellations
    from tests.test_policy_rewrite_cancellations import cancel, restore

    client, path, opening, _, _ = issued_policy
    early, _ = renewal_agreements
    renewal = prepare(client, path, admin_headers, opening, early, f"{clock + timedelta(days=12)}T12:00")
    new_path, renewal = issue(client, path, admin_headers, renewal, {"statement_month": "2027-01"})
    start = datetime.fromisoformat(renewal["start_date"])
    now = (start + timedelta(days=30)).replace(tzinfo=timezone.utc, hour=17)

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz)

    monkeypatch.setattr(changes, "datetime", FixedDatetime)
    monkeypatch.setattr(cancellations, "datetime", FixedDatetime)
    result = bind(client, new_path, admin_headers, change(
        client, new_path, admin_headers, f"{(start + timedelta(days=10)).date()}T00:01", "100", "3000000",
    ), {"statement_month": "2027-01"})
    assert result["change"]["transactions"][0]["gross_commission"] == 15
    cancelled = cancel(client, new_path, admin_headers, f"{(start + timedelta(days=20)).date()}T00:01",
                       "-100", {"statement_month": "2027-02"})
    assert cancelled["transactions"][0]["gross_commission"] == -15
    restored = restore(client, new_path, admin_headers, cancelled, "reinstate", {"statement_month": "2027-03"})
    assert restored["net_term_premium"] == 5100
    assert data(client.get(path, headers=admin_headers))["premium"] == opening["premium"]


def test_renewal_creation_audit_failure_rolls_back_parent_version_and_child(
    issued_policy, renewal_agreements, admin_headers, clock, monkeypatch,
):
    from app.routers import policy_rewrite_renewals as api

    client, path, opening, _, _ = issued_policy
    early, _ = renewal_agreements
    def fail(*args, **kwargs):
        raise RuntimeError("audit failed")
    monkeypatch.setattr(api, "create_audit_log", fail)
    response = client.post(path + "/renewals", headers=admin_headers, json={
        "version": opening["version"], "commission_agreement_id": early.id,
        "insurer_issued_at": f"{clock + timedelta(days=12)}T12:00", "premium": "5000",
        "expiry_date": datetime.fromisoformat(opening["expiry_date"]).date().replace(year=2028).isoformat(),
    })
    assert response.status_code == 500
    assert version(client, path, admin_headers) == opening["version"]
    assert models.PolicyRewriteQuote.query.count() == 1


def test_renewal_edit_retains_continuity_and_known_premium(
    issued_policy, renewal_agreements, admin_headers, clock,
):
    client, path, opening, _, _ = issued_policy
    early, _ = renewal_agreements
    renewal = prepare(client, path, admin_headers, opening, early, f"{clock + timedelta(days=12)}T12:00")
    new_path = path.rsplit("/", 1)[0] + f"/{renewal['id']}"
    fields = (
        "insurance_company_id", "line_of_business_id", "commission_agreement_id",
        "start_date", "expiry_date", "policy_number", "premium", "policy_information",
    )
    payload = {key: renewal[key] for key in fields}
    payload.update(
        version=renewal["version"],
        named_insured_ids=[row["member_id"] for row in renewal["named_insureds"]],
        contract_data=deepcopy(renewal["contract_data"]),
    )
    for driver in payload["contract_data"]["drivers"]:
        driver.pop("member_snapshot", None)
    for patch in (
        {"premium": None}, {"policy_number": "DIFFERENT"},
        {"start_date": (datetime.fromisoformat(renewal["start_date"]) + timedelta(days=1)).date().isoformat()},
    ):
        assert client.put(new_path, headers=admin_headers, json={**payload, **patch}).status_code == 422
    payload["premium"] = "6000"
    payload["contract_data"]["vehicles"][0]["model"] = "Renewal test amendment"
    saved = data(client.put(new_path, headers=admin_headers, json=payload))
    _, issued = issue(client, path, admin_headers, saved, {"statement_month": "2027-01"})
    assert issued["transaction"]["gross_commission"] == 900
    assert data(client.get(path, headers=admin_headers))["contract_data"] == opening["contract_data"]


def test_expiry_without_renewal_is_natural_and_writes_no_event(
    issued_policy, admin_headers, monkeypatch,
):
    from app.services.policy import rewrite_cancellation_service as service
    from app.services.policy.rewrite_change_service import TORONTO

    client, path, opening, _, _ = issued_policy
    now = datetime.fromisoformat(opening["expiry_date"] + "T00:01").replace(tzinfo=TORONTO)
    class ExpiredDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz)
    monkeypatch.setattr(service, "datetime", ExpiredDatetime)
    frozen = evidence()
    quote = data(client.get(path, headers=admin_headers))
    assert quote["term_state"] == "expired"
    assert quote["in_force"] is False
    assert quote["version"] == opening["version"]
    assert models.PolicyRewriteQuote.query.count() == 1
    assert models.PolicyRewriteTransaction.query.count() == 1
    assert models.PolicyRewriteCancellation.query.count() == 0
    assert evidence() == frozen


def test_renewal_requires_rwl_internal_tiers_no_nbs_fallback(
    issued_policy, renewal_agreements, admin_headers, clock,
):
    client, path, opening, _, _ = issued_policy
    early, _ = renewal_agreements
    models.UserCommissionAgreement.query.filter_by(transaction_type="RWL").delete()
    db.session.commit()
    response = client.post(path + "/renewals", headers=admin_headers, json={
        "version": opening["version"], "commission_agreement_id": early.id,
        "insurer_issued_at": f"{clock + timedelta(days=12)}T12:00", "premium": "5000",
        "expiry_date": datetime.fromisoformat(opening["expiry_date"]).date().replace(year=2028).isoformat(),
    })
    assert response.status_code == 422
    assert models.PolicyRewriteQuote.query.count() == 1
    assert version(client, path, admin_headers) == opening["version"]


def test_renewal_migration_downgrade_refuses_retained_drafts(
    issued_policy, renewal_agreements, admin_headers, clock, monkeypatch,
):
    from importlib import import_module

    client, path, opening, _, _ = issued_policy
    early, _ = renewal_agreements
    prepare(client, path, admin_headers, opening, early, f"{clock + timedelta(days=12)}T12:00")
    migration = import_module("migrations.versions.rewrite_renewal_001")
    monkeypatch.setattr(migration.op, "get_bind", lambda: db.session.connection())
    with pytest.raises(RuntimeError, match="renewal history"):
        migration.downgrade()
    assert models.PolicyRewriteQuote.query.count() == 2


def test_direct_renewal_succeeds_without_recorded_assets_or_vehicles(
    issued_policy, renewal_agreements, admin_headers,
):
    client, path, opening, _, _ = issued_policy
    early, _ = renewal_agreements
    predecessor = db.session.get(models.PolicyRewriteQuote, opening["id"])
    predecessor.assets_unrecorded = True
    predecessor.contract_data = {"vehicles": [], "drivers": []}
    for rev in models.PolicyRewriteRevision.query.filter_by(quote_id=predecessor.id).all():
        snap = deepcopy(rev.contract_snapshot)
        snap["contract_data"] = {"vehicles": [], "drivers": []}
        rev.contract_snapshot = snap
    db.session.commit()

    expiry = datetime.fromisoformat(opening["expiry_date"]).date()
    result = data(
        client.post(
            path + "/renewals/issue",
            headers=admin_headers,
            json={
                "version": version(client, path, admin_headers),
                "commission_agreement_id": early.id,
                "premium": "1450",
                "expiry_date": expiry.replace(year=expiry.year + 1).isoformat(),
                "financials": None,
            },
        ),
        201,
    )
    renewal = result["renewal"]
    assert renewal["status"] == "issued"
    assert renewal["assets_unrecorded"] is True
    assert renewal["contract_data"]["vehicles"] == []
    tx = models.PolicyRewriteTransaction.query.filter_by(quote_id=renewal["id"]).one()
    assert tx.transaction_type == "RWL"


def test_renewal_draft_review_and_issue_succeeds_without_recorded_assets(
    issued_policy, renewal_agreements, admin_headers, clock,
):
    client, path, opening, _, _ = issued_policy
    early, _ = renewal_agreements
    predecessor = db.session.get(models.PolicyRewriteQuote, opening["id"])
    predecessor.assets_unrecorded = True
    predecessor.contract_data = {"vehicles": [], "drivers": []}
    for rev in models.PolicyRewriteRevision.query.filter_by(quote_id=predecessor.id).all():
        snap = deepcopy(rev.contract_snapshot)
        snap["contract_data"] = {"vehicles": [], "drivers": []}
        rev.contract_snapshot = snap
    db.session.commit()

    draft = prepare(client, path, admin_headers, opening, early, f"{clock + timedelta(days=12)}T12:00")
    assert draft["assets_unrecorded"] is True
    _, issued = issue(client, path, admin_headers, draft)
    assert issued["status"] == "issued"
    assert issued["assets_unrecorded"] is True
    tx = models.PolicyRewriteTransaction.query.filter_by(quote_id=issued["id"]).one()
    assert tx.transaction_type == "RWL"
