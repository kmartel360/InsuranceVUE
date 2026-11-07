from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal

import pytest

import models
from tests.test_policy_rewrite_auto_quotes import _financial_policy
from tests.auth_support import established_session_headers


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    from app.api import policy_rewrite_changes
    from app.services.policy import rewrite_change_service

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 6, 20, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(rewrite_change_service, "datetime", FixedDatetime)
    monkeypatch.setattr(policy_rewrite_changes, "datetime", FixedDatetime)


def setup_policy(app, db, make_user, headers):
    client, path, quote, account, agreement = _financial_policy(app, db, make_user, headers)
    return client, path, quote, account, agreement


def start(client, path, headers, effective_at="2027-01-01T00:01"):
    version = client.get(path, headers=headers).json["data"]["version"]
    response = client.post(path + "/changes", headers=headers, json={"version": version, "effective_at": effective_at})
    assert response.status_code == 201, response.json
    return response.json["data"]


def edit(client, path, headers, result, premium=None, make="Toyota"):
    change = result["change"]
    snapshot = change["contract_snapshot"]
    contract = deepcopy(snapshot["auto_contract"])
    for driver in contract["drivers"]:
        driver.pop("member_snapshot", None)
        driver.setdefault("suspensions", [])
    contract["vehicles"][0]["make"] = make
    response = client.put(f"{path}/changes/{change['id']}", headers=headers, json={
        "version": result["version"], "effective_at": change["effective_at"],
        "named_insured_ids": [row["member_id"] for row in snapshot["named_insureds"]],
        "auto_contract": contract, "policy_information": snapshot["policy_information"],
        "premium": premium,
    })
    assert response.status_code == 200, response.json
    return response.json["data"]


def issue(client, path, headers, result, financials=None):
    endpoint = f"{path}/changes/{result['change']['id']}"
    reviewed = client.post(endpoint + "/review", headers=headers, json={"version": result["version"]})
    assert reviewed.status_code == 200, reviewed.json
    response = client.post(endpoint + "/issue", headers=headers, json={"version": result["version"], "financials": financials})
    assert response.status_code == 200, response.json
    return response.json["data"]


def test_withdraw_draft_retains_review_and_does_not_change_coverage_or_finances(app, db, make_user, admin_headers):
    client, path, quote, _, _ = setup_policy(app, db, make_user, admin_headers)
    result = edit(client, path, admin_headers, start(client, path, admin_headers), "10")
    endpoint = f"{path}/changes/{result['change']['id']}"
    reviewed = client.post(endpoint + "/review", headers=admin_headers, json={"version": result["version"]})
    assert reviewed.status_code == 200
    saved_review = deepcopy(models.PolicyRewriteRevision.query.filter_by(revision_type="change_review").one().contract_snapshot)
    before = client.get(path + "/changes", headers=admin_headers).json["data"]
    response = client.post(endpoint + "/withdraw", headers=admin_headers, json={"version": result["version"]})
    assert response.status_code == 200, response.json
    assert response.json["data"]["change"]["status"] == "withdrawn"
    assert response.json["data"]["version"] > result["version"]
    assert models.PolicyRewriteRevision.query.filter_by(revision_type="change_review").one().contract_snapshot == saved_review
    assert models.PolicyRewriteTransaction.query.filter_by(transaction_type="PCH").count() == 0
    after = client.get(path + "/changes", headers=admin_headers).json["data"]
    for field in ("latest_change_id", "latest_contract", "applicable_contract", "net_term_premium"):
        assert after[field] == before[field]
    for command in ("review", "issue"):
        body = {"version": response.json["data"]["version"]}
        if command == "issue":
            body["financials"] = None
        assert client.post(endpoint + "/" + command, headers=admin_headers, json=body).status_code == 409


def test_withdraw_requires_current_version_and_rejects_issued_changes(app, db, make_user, admin_headers):
    client, path, quote, _, _ = setup_policy(app, db, make_user, admin_headers)
    draft = start(client, path, admin_headers)
    endpoint = f"{path}/changes/{draft['change']['id']}/withdraw"
    assert client.post(endpoint, headers=admin_headers, json={}).status_code == 422
    assert client.post(endpoint, headers=admin_headers, json={"version": quote["version"]}).status_code == 409
    assert models.PolicyRewriteChange.query.one().status == "draft"
    issued = issue(client, path, admin_headers, edit(client, path, admin_headers, draft))
    response = client.post(endpoint, headers=admin_headers, json={"version": issued["version"]})
    assert response.status_code == 409
    assert models.PolicyRewriteChange.query.one().status == "issued"


def test_withdraw_rolls_back_when_audit_fails(app, db, make_user, admin_headers, monkeypatch):
    from app.api import policy_rewrite_changes as api
    client, path, _, _, _ = setup_policy(app, db, make_user, admin_headers)
    draft = start(client, path, admin_headers)
    def fail(*args, **kwargs):
        raise RuntimeError("audit failed")
    monkeypatch.setattr(api, "create_audit_log", fail)
    response = client.post(f"{path}/changes/{draft['change']['id']}/withdraw", headers=admin_headers, json={"version": draft["version"]})
    assert response.status_code == 500
    assert models.PolicyRewriteChange.query.one().status == "draft"
    assert models.PolicyRewriteQuote.query.one().version == draft["version"]


def test_withdraw_rejects_financial_transactions_even_if_a_change_is_marked_draft(app, db, make_user, admin_headers):
    client, path, _, _, _ = setup_policy(app, db, make_user, admin_headers)
    result = issue(client, path, admin_headers, edit(client, path, admin_headers, start(client, path, admin_headers)))
    recorded = models.PolicyRewriteChange.query.one()
    recorded.status = "draft"
    recorded.issued_at = None
    db.session.commit()
    response = client.post(f"{path}/changes/{recorded.id}/withdraw", headers=admin_headers, json={"version": result["version"]})
    assert response.status_code == 409
    assert "financial transactions" in response.json["message"]
    assert models.PolicyRewriteTransaction.query.filter_by(transaction_type="PCH").count() == 1
    assert models.PolicyRewriteChange.query.one().status == "draft"


@pytest.mark.parametrize("premium", [None, "0.00", "100.01", "-100.01"])
def test_change_issue_keeps_original_contract_and_pending_finances(app, db, make_user, admin_headers, premium):
    client, path, quote, _, _ = setup_policy(app, db, make_user, admin_headers)
    original = deepcopy(models.PolicyRewriteRevision.query.filter_by(revision_type="issue").one().contract_snapshot)
    result = edit(client, path, admin_headers, start(client, path, admin_headers), premium)
    result = issue(client, path, admin_headers, result)
    transaction = result["change"]["transactions"][0]
    assert transaction["status"] == "pending"
    assert transaction["premium"] == (float(premium) if premium else None)
    assert transaction["gross_commission"] is None
    assert models.PolicyRewriteRevision.query.filter_by(revision_type="issue").one().contract_snapshot == original
    assert models.PolicyRewriteQuote.query.one().auto_contract == original["auto_contract"]
    assert models.PolicyRewriteTransaction.query.filter_by(transaction_type="NBS").count() == 1
    assert models.PolicyTerm.query.count() == models.AutoPolicy.query.count() == 0
    listing = client.get(path + "/changes", headers=admin_headers).json["data"]
    assert listing["latest_contract"]["auto_contract"]["vehicles"][0]["make"] == "Toyota"
    assert listing["applicable_contract"]["auto_contract"]["vehicles"][0]["make"] == "Honda"
    assert listing["premium_complete"] == (premium is not None)
    assert client.get(path, headers=admin_headers).json["data"]["transaction"]["transaction_type"] == "NBS"


@pytest.mark.parametrize("premium", ["0.00", "-100.01", "100.01"])
def test_change_uses_saved_term_basis_and_exact_reversal(app, db, make_user, admin_headers, premium):
    client, path, quote, _, agreement = setup_policy(app, db, make_user, admin_headers)
    result = edit(client, path, admin_headers, start(client, path, admin_headers), premium)
    agreement.commission_rate = Decimal(".99")
    db.session.commit()
    result = issue(client, path, admin_headers, result, {"statement_month": "2027-01"})
    transaction = result["change"]["transactions"][0]
    assert transaction["status"] == "confirmed"
    assert transaction["gross_commission"] == (0 if premium == "0.00" else (-12.50 if premium.startswith("-") else 12.50))
    reviewed = models.PolicyRewriteRevision.query.filter_by(revision_type="change_review").one()
    issued = models.PolicyRewriteRevision.query.filter_by(revision_type="change_issue").one()
    assert issued.contract_snapshot == reviewed.contract_snapshot
    response = client.post(f"{path}/changes/{result['change']['id']}/reverse", headers=admin_headers, json={
        "version": result["version"], "financials": {"statement_month": "2027-02"},
    })
    assert response.status_code == 200, response.json
    reversal = response.json["data"]["change"]["transactions"][1]
    assert reversal["reversal_of_id"] == transaction["id"]
    for field in ("premium", "gross_commission", "brokerage_amount", "branch_amount", "agent_amount"):
        assert reversal[field] == -transaction[field]
    assert response.json["data"]["change"]["status"] == "reversed"
    listing = client.get(path + "/changes", headers=admin_headers).json["data"]
    assert listing["latest_change_id"] is None
    assert listing["latest_contract"]["auto_contract"]["vehicles"][0]["make"] == "Honda"
    assert listing["net_term_premium"] == 6611


def test_later_changes_must_be_explicitly_reversed_first_and_drafts_remain_independent(app, db, make_user, admin_headers):
    client, path, _, _, _ = setup_policy(app, db, make_user, admin_headers)
    old_draft = start(client, path, admin_headers)
    first = issue(client, path, admin_headers, edit(client, path, admin_headers, start(client, path, admin_headers)))
    second = issue(client, path, admin_headers, edit(client, path, admin_headers,
        start(client, path, admin_headers, "2027-02-01T15:30"), "20", "Ford"))
    version = second["version"]
    early = client.post(path + "/changes", headers=admin_headers, json={"version": version, "effective_at": "2027-01-15T00:01"})
    assert early.status_code == 409
    assert "Reverse later change" in early.json["message"]
    wrong_order = client.post(f"{path}/changes/{first['change']['id']}/reverse", headers=admin_headers, json={"version": version, "financials": None})
    assert wrong_order.status_code == 409
    stale = client.post(f"{path}/changes/{old_draft['change']['id']}/review", headers=admin_headers, json={"version": version})
    assert stale.status_code == 409
    assert models.PolicyRewriteChange.query.filter_by(status="draft").count() == 1
    reverse = client.post(f"{path}/changes/{second['change']['id']}/reverse", headers=admin_headers, json={"version": version, "financials": None})
    assert reverse.status_code == 200
    earlier = start(client, path, admin_headers, "2027-01-15T00:01")
    assert earlier["change"]["source_change_id"] == first["change"]["id"]
    assert earlier["change"]["contract_snapshot"]["auto_contract"]["vehicles"][0]["make"] == "Toyota"


def test_unknown_premium_finalizes_original_then_exact_pending_reversal(app, db, make_user, admin_headers):
    client, path, _, _, _ = setup_policy(app, db, make_user, admin_headers)
    result = issue(client, path, admin_headers, edit(client, path, admin_headers, start(client, path, admin_headers)))
    response = client.post(f"{path}/changes/{result['change']['id']}/reverse", headers=admin_headers, json={"version": result["version"], "financials": None})
    assert response.status_code == 200
    result = response.json["data"]
    original, reversal = result["change"]["transactions"]
    endpoint = path + "/changes/transactions"
    premature = client.post(f"{endpoint}/{reversal['id']}/finalize", headers=admin_headers, json={"version": result["version"], "premium": "-100.01", "statement_month": "2027-02"})
    assert premature.status_code == 409
    confirmed = client.post(f"{endpoint}/{original['id']}/finalize", headers=admin_headers, json={"version": result["version"], "premium": "100.01", "statement_month": "2027-01"})
    assert confirmed.status_code == 200, confirmed.json
    version = confirmed.json["data"]["version"]
    summary = client.get(path, headers=admin_headers).json["data"]["financial_summary"]
    assert summary["net_term_premium"] == 6611
    assert summary["pending_transactions"] == 2  # NBS plus reversal; amounts are known.
    wrong = client.post(f"{endpoint}/{reversal['id']}/finalize", headers=admin_headers, json={"version": version, "premium": "-99", "statement_month": "2027-02"})
    assert wrong.status_code == 409
    correct = client.post(f"{endpoint}/{reversal['id']}/finalize", headers=admin_headers, json={"version": version, "premium": "-100.01", "statement_month": "2027-02"})
    assert correct.status_code == 200, correct.json
    assert correct.json["data"]["transaction"]["gross_commission"] == -12.50


@pytest.mark.parametrize("effective_at", ["2026-11-30T00:01", "2027-12-01T00:01", "2027-03-14T02:30", "2027-11-07T01:30"])
def test_change_rejects_outside_term_and_dst_ambiguity(app, db, make_user, admin_headers, effective_at):
    client, path, quote, _, _ = setup_policy(app, db, make_user, admin_headers)
    response = client.post(path + "/changes", headers=admin_headers, json={"version": quote["version"], "effective_at": effective_at})
    assert response.status_code == 422, response.json
    assert models.PolicyRewriteChange.query.count() == 0


def test_change_requires_review_and_rolls_back_issue_when_audit_fails(app, db, make_user, admin_headers, monkeypatch):
    from app.api import policy_rewrite_changes as api
    client, path, _, _, _ = setup_policy(app, db, make_user, admin_headers)
    result = edit(client, path, admin_headers, start(client, path, admin_headers), "10")
    endpoint = f"{path}/changes/{result['change']['id']}"
    payload = {"version": result["version"], "financials": {"statement_month": "2027-01"}}
    assert client.post(endpoint + "/issue", headers=admin_headers, json=payload).status_code == 409
    assert client.post(endpoint + "/review", headers=admin_headers, json={"version": result["version"]}).status_code == 200
    def fail(*args, **kwargs):
        raise RuntimeError("audit failed")
    monkeypatch.setattr(api, "create_audit_log", fail)
    response = client.post(endpoint + "/issue", headers=admin_headers, json=payload)
    assert response.status_code == 500
    assert models.PolicyRewriteChange.query.one().status == "draft"
    assert models.PolicyRewriteTransaction.query.filter_by(transaction_type="PCH").count() == 0
    assert models.PolicyRewriteRevision.query.filter_by(revision_type="change_issue").count() == 0


@pytest.mark.parametrize("assignment_role", [None, "principal", "occasional", "unassigned"])
def test_review_rejects_financial_only_changes_but_accepts_actual_assignment_edits(app, db, make_user, admin_headers, assignment_role):
    client, path, _, _, _ = setup_policy(app, db, make_user, admin_headers)
    original = deepcopy(models.PolicyRewriteRevision.query.filter_by(revision_type="issue").one().contract_snapshot)
    result = edit(client, path, admin_headers, start(client, path, admin_headers), "100", "Honda")
    if assignment_role is not None:
        snapshot = deepcopy(result["change"]["contract_snapshot"])
        for driver in snapshot["auto_contract"]["drivers"]:
            driver.pop("member_snapshot", None)
            driver["vehicle_assignments"] = [] if assignment_role == "unassigned" else [{
                "vehicle_key": driver["principal_vehicle_key"], "role": assignment_role,
            }]
        response = client.put(f"{path}/changes/{result['change']['id']}", headers=admin_headers, json={
            "version": result["version"], "effective_at": result["change"]["effective_at"],
            "named_insured_ids": [row["member_id"] for row in snapshot["named_insureds"]],
            "auto_contract": snapshot["auto_contract"], "policy_information": snapshot["policy_information"],
            "premium": "100",
        })
        assert response.status_code == 200, response.json
        result = response.json["data"]
        if assignment_role == "principal":
            assert result["change"]["contract_snapshot"]["auto_contract"] == original["auto_contract"]
    response = client.post(f"{path}/changes/{result['change']['id']}/review", headers=admin_headers, json={"version": result["version"]})
    if assignment_role in (None, "principal"):
        assert response.status_code == 422, response.json
        assert "no contract changes" in response.json["message"]
    else:
        assert response.status_code == 200, response.json
        issued = issue(client, path, admin_headers, result)
        assignments = issued["change"]["contract_snapshot"]["auto_contract"]["drivers"][0]["vehicle_assignments"]
        assert assignments == ([] if assignment_role == "unassigned" else [{"vehicle_key": "vehicle-1", "role": assignment_role}])
    assert models.PolicyRewriteRevision.query.filter_by(revision_type="issue").one().contract_snapshot == original


@pytest.mark.parametrize("extra", [
    {"version": True}, {"version": "2"}, {"version": 0}, {"effective_at": "2027-01-01"},
    {"effective_at": "2027-01-01T10:00Z"}, {"insurance_company_id": 99},
])
def test_change_start_strict_validation_does_not_write(app, db, make_user, admin_headers, extra):
    client, path, quote, _, _ = setup_policy(app, db, make_user, admin_headers)
    payload = {"version": quote["version"], "effective_at": "2027-01-01T00:01", **extra}
    response = client.post(path + "/changes", headers=admin_headers, json=payload)
    assert response.status_code == 422, response.json
    assert models.PolicyRewriteChange.query.count() == 0


def test_changes_require_account_scope_and_current_version_but_not_rollout(app, db, make_user, admin_headers):
    client, path, quote, account, _ = setup_policy(app, db, make_user, admin_headers)
    other_user = make_user(email="outside@example.com")
    outside = established_session_headers(other_user)
    assert client.get(path + "/changes", headers=outside).status_code == 404
    assert client.post(path + "/changes", headers=outside, json={"version": quote["version"], "effective_at": "2027-01-01T00:01"}).status_code == 404
    assert client.get(path + "/changes").status_code == 401
    account.policy_rewrite_enabled = False
    models.SystemSettings.query.filter_by(key="policy_rewrite.enabled").one().value = "false"
    db.session.commit()
    result = start(client, path, admin_headers)
    withdrawal = f"{path}/changes/{result['change']['id']}/withdraw"
    assert client.post(withdrawal, headers=outside, json={"version": result["version"]}).status_code == 404
    assert client.post(withdrawal, json={"version": result["version"]}).status_code == 401
    assert models.PolicyRewriteChange.query.one().status == "draft"
    conflict = client.post(path + "/changes", headers=admin_headers, json={"version": quote["version"], "effective_at": "2027-01-02T00:01"})
    assert conflict.status_code == 409
    assert conflict.json["error"] == "Version conflict"
    assert models.PolicyRewriteChange.query.count() == 1
    assert result["version"] > quote["version"]


def test_changed_shared_profiles_and_addresses_do_not_refresh_unchanged_contract_data(app, db, make_user, admin_headers):
    client, path, _, account, _ = setup_policy(app, db, make_user, admin_headers)
    initial = deepcopy(models.PolicyRewriteRevision.query.filter_by(revision_type="issue").one().contract_snapshot)
    result = start(client, path, admin_headers)
    member = models.AccountMember.query.one()
    member.first_name = "Current profile"
    account.address1 = "New current address"
    db.session.commit()
    result = edit(client, path, admin_headers, result, "0")
    result = issue(client, path, admin_headers, result)
    snapshot = result["change"]["contract_snapshot"]
    assert snapshot["named_insureds"] == initial["named_insureds"]
    assert snapshot["resolved_addresses"] == initial["resolved_addresses"]
    assert snapshot["auto_contract"]["drivers"][0]["member_snapshot"] == initial["auto_contract"]["drivers"][0]["member_snapshot"]


def test_stale_review_and_repeated_issue_or_reversal_never_add_rows(app, db, make_user, admin_headers):
    client, path, _, _, _ = setup_policy(app, db, make_user, admin_headers)
    result = edit(client, path, admin_headers, start(client, path, admin_headers), "0")
    endpoint = f"{path}/changes/{result['change']['id']}"
    assert client.post(endpoint + "/review", headers=admin_headers, json={"version": result["version"]}).status_code == 200
    updated = edit(client, path, admin_headers, result, "100", "Ford")
    stale = client.post(endpoint + "/issue", headers=admin_headers, json={"version": updated["version"], "financials": None})
    assert stale.status_code == 409
    result = issue(client, path, admin_headers, updated)
    repeated = client.post(endpoint + "/issue", headers=admin_headers, json={"version": result["version"], "financials": None})
    assert repeated.status_code == 409
    reversal = client.post(endpoint + "/reverse", headers=admin_headers, json={"version": result["version"], "financials": None})
    assert reversal.status_code == 200
    repeated = client.post(endpoint + "/reverse", headers=admin_headers, json={"version": reversal.json["data"]["version"], "financials": None})
    assert repeated.status_code == 409
    assert models.PolicyRewriteTransaction.query.filter_by(transaction_type="PCH").count() == 1
    assert models.PolicyRewriteTransaction.query.filter_by(transaction_type="PCH_REV").count() == 1
    revisions = client.get(path + "/revisions", headers=admin_headers).json["data"]["revisions"]
    assert next(row for row in revisions if row["revision_type"] == "change_issue")["change_status"] == "reversed"


def test_changes_and_reversals_are_included_in_guarded_fake_account_reset(app, db, make_user, admin_headers, tmp_path, monkeypatch):
    from tests.test_account_reset import enable, preview, reset
    from app.utils.documents.file_storage import FileStorageService
    monkeypatch.setattr(FileStorageService, "BASE_UPLOAD_DIR", tmp_path)
    enable(db)
    client, path, _, account, _ = setup_policy(app, db, make_user, admin_headers)
    account.is_test_data = True
    db.session.commit()
    result = issue(client, path, admin_headers, edit(client, path, admin_headers, start(client, path, admin_headers), "10"))
    assert client.post(f"{path}/changes/{result['change']['id']}/reverse", headers=admin_headers, json={"version": result["version"], "financials": None}).status_code == 200
    first = edit(client, path, admin_headers, start(client, path, admin_headers), "0")
    second = edit(client, path, admin_headers, start(client, path, admin_headers), "0", "Ford")
    for draft in (first, second):
        reviewed = client.post(f"{path}/changes/{draft['change']['id']}/review", headers=admin_headers, json={"version": second["version"]})
        assert reviewed.status_code == 200, reviewed.json
    loaded = preview(client, account.customer_code, admin_headers)
    assert loaded["counts"]["policy_rewrite_changes"] == 3
    response = reset(client, account.customer_code, admin_headers, loaded)
    assert response.status_code == 200, response.json
    assert models.PolicyRewriteChange.query.count() == models.PolicyRewriteTransaction.query.count() == models.PolicyRewriteRevision.query.count() == 0


def test_backdated_change_over_90_days_requires_admin_including_role_admins(app, db, make_user, admin_headers, monkeypatch):
    from app.services.policy import rewrite_change_service
    client, path, _, _, _ = setup_policy(app, db, make_user, admin_headers)
    class Later(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2030, 1, 1, tzinfo=timezone.utc).astimezone(tz)
    monkeypatch.setattr(rewrite_change_service, "datetime", Later)
    operator = make_user(email="operator@example.com", can_view_all_clients=True)
    headers = established_session_headers(operator)
    version = client.get(path, headers=headers).json["data"]["version"]
    response = client.post(path + "/changes", headers=headers, json={"version": version, "effective_at": "2027-01-01T15:30"})
    assert response.status_code == 403
    assert models.PolicyRewriteChange.query.count() == 0
    operator.roles.append(models.Role(name="admin"))
    db.session.commit()
    response = client.post(path + "/changes", headers=headers, json={"version": version, "effective_at": "2027-01-01T15:30"})
    assert response.status_code == 201, response.json


def test_financial_failure_rolls_back_change_issue_and_nbs_can_finalize_after_change(app, db, make_user, admin_headers, monkeypatch):
    from app.services.policy import rewrite_change_service
    from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
    client, path, _, _, _ = setup_policy(app, db, make_user, admin_headers)
    result = edit(client, path, admin_headers, start(client, path, admin_headers), "10")
    endpoint = f"{path}/changes/{result['change']['id']}"
    assert client.post(endpoint + "/review", headers=admin_headers, json={"version": result["version"]}).status_code == 200
    def fail(*args):
        raise PolicyRewriteQuoteError("Saved calculation failed.", 409)
    with monkeypatch.context() as patch:
        patch.setattr(rewrite_change_service, "change_amounts", fail)
        failed = client.post(endpoint + "/issue", headers=admin_headers, json={"version": result["version"], "financials": {"statement_month": "2027-01"}})
    assert failed.status_code == 409
    assert models.PolicyRewriteChange.query.one().status == "draft"
    assert models.PolicyRewriteTransaction.query.filter_by(transaction_type="PCH").count() == 0
    result = issue(client, path, admin_headers, result)
    nbs = client.post(path + "/finalize-financials", headers=admin_headers, json={"version": result["version"], "statement_month": "2026-12"})
    assert nbs.status_code == 200, nbs.json
    assert nbs.json["data"]["transaction"]["transaction_type"] == "NBS"
    summary = client.get(path.rsplit("/", 1)[0], headers=admin_headers).json["data"][0]["financial_summary"]
    assert summary["net_term_premium"] == 6621
    assert summary["pending_transactions"] == 1


def test_change_bound_time_is_distinct_from_entry_and_effective_time(app, db, make_user, admin_headers):
    client, path, _, _, _ = setup_policy(app, db, make_user, admin_headers)
    result = edit(client, path, admin_headers, start(client, path, admin_headers), "0")
    endpoint = f"{path}/changes/{result['change']['id']}"
    assert client.post(endpoint + "/review", headers=admin_headers, json={"version": result["version"]}).status_code == 200
    response = client.post(endpoint + "/issue", headers=admin_headers, json={"version": result["version"], "financials": None, "bound_at": "2026-11-05T15:30"})
    assert response.status_code == 200, response.json
    change = response.json["data"]["change"]
    assert change["bound_at"] == "2026-11-05T15:30"
    assert change["effective_at"] == "2027-01-01T00:01"
    assert change["issued_at"].startswith("2026-11-")


def test_other_account_change_ids_and_financial_ids_are_not_accepted(app, db, make_user, admin_headers):
    from tests.factories import make_account
    client, path, _, _, _ = setup_policy(app, db, make_user, admin_headers)
    result = issue(client, path, admin_headers, edit(client, path, admin_headers, start(client, path, admin_headers), "10"))
    other = make_account(db)
    other_path = f"/api/accounts/{other.customer_code}/policy-rewrite/auto-quotes/{result['change']['contract_snapshot']['quote_id']}"
    assert client.get(other_path + "/changes", headers=admin_headers).status_code == 404
    assert client.post(other_path + "/changes", headers=admin_headers, json={"version": result["version"], "effective_at": "2027-02-01T00:01"}).status_code == 404
    invalid = client.post(f"{path}/changes/999999/reverse", headers=admin_headers, json={"version": result["version"], "financials": None})
    assert invalid.status_code == 404
    invalid = client.post(f"{path}/changes/transactions/999999/finalize", headers=admin_headers, json={"version": result["version"], "premium": 10, "statement_month": "2027-01"})
    assert invalid.status_code == 404
