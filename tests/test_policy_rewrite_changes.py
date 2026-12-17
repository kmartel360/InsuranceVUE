from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal

import pytest

import models
from tests.test_policy_rewrite_auto_quotes import _financial_policy
from tests.auth_support import established_session_headers


def correction_payload(client, path, headers, ledger, transaction_id, **overrides):
    context = client.get(path + "/corrections", headers=headers).json["data"]
    row = next(row for row in context["transactions"] if row["ledger"] == ledger and row["id"] == transaction_id)
    basis = row["agreement_snapshot"]
    return {
        "version": context["version"], "premium": row["premium"],
        "statement_month": row["statement_month"],
        "commission_agreement_id": basis["company"]["id"],
        "reason": "Insurer statement correction", "clear_reconciliation": False,
        **overrides,
    }


def _alt_agreement(db, base_agreement, rate, label="Alternate"):
    alt = models.CommissionCompanyAgreement(
        insurance_company_id=base_agreement.insurance_company_id,
        line_of_business_id=base_agreement.line_of_business_id,
        commission_rate=Decimal(rate),
        effective_date=base_agreement.effective_date,
        transaction_types=base_agreement.transaction_types,
        label=label,
    )
    db.session.add(alt)
    db.session.commit()
    return alt


def test_correction_moves_cancelled_statement_without_premium_activity(app, db, make_user, admin_headers):
    import json
    from app.services.policy import rewrite_analytics

    client, path, opening, account, _ = _financial_policy(
        app, db, make_user, admin_headers, statement_month="2026-09",
    )
    effective = "2027-01-01T00:01"
    preview = client.post(path + "/cancellations/preview", headers=admin_headers, json={
        "version": opening["version"], "effective_at": effective,
    }).json["data"]
    result = client.post(path + "/cancellations", headers=admin_headers, json={
        "version": preview["version"], "effective_at": effective, "affected_change_ids": [],
        "premium": "-100.01", "financials": {"statement_month": "2026-09"},
    })
    assert result.status_code == 201, result.json
    row = models.PolicyRewriteLifecycleTransaction.query.one()
    row.reconciled = True
    row.reconciled_at = datetime(2026, 10, 1)
    row.reconciled_by = account.writing_user_id
    row.agent_amount -= Decimal("0.01")
    row.branch_amount += Decimal("0.01")
    row.agreement_snapshot = {
        **row.agreement_snapshot,
        "branch": {**row.agreement_snapshot["branch"], "percentage": "25.00001"},
    }
    db.session.commit()
    original = {key: getattr(row, key) for key in ("premium", "gross_commission", "brokerage_amount", "branch_amount", "agent_amount")}
    snapshots = [deepcopy(rev.contract_snapshot) for rev in models.PolicyRewriteRevision.query.all()]
    endpoint = f"{path}/transactions/lifecycle/{row.id}"
    payload = correction_payload(client, path, admin_headers, "lifecycle", row.id, statement_month="2026-10")
    assert client.patch(endpoint, headers=admin_headers, json=payload).status_code == 409
    assert models.PolicyRewriteLifecycleTransaction.query.one().reconciled is True
    response = client.patch(endpoint, headers=admin_headers, json={**payload, "clear_reconciliation": True})
    assert response.status_code == 200, response.json
    db.session.expire_all()
    row = models.PolicyRewriteLifecycleTransaction.query.one()
    assert row.statement_month == "2026-10"
    assert row.reconciled is False
    assert row.reconciled_at is row.reconciled_by is None
    assert {key: getattr(row, key) for key in original} == original
    assert models.PolicyRewriteLifecycleTransaction.query.count() == 1
    assert snapshots == [rev.contract_snapshot for rev in models.PolicyRewriteRevision.query.all()]
    assert not any(tx["ledger"] == "lifecycle" for tx in rewrite_analytics._fiscal_transactions(account.writing_user_id, {"2026-09"}))
    assert any(tx["ledger"] == "lifecycle" and tx["id"] == row.id for tx in rewrite_analytics._fiscal_transactions(account.writing_user_id, {"2026-10"}))
    audit = models.AuditLog.query.filter_by(entity_type="policy_rewrite_lifecycle_correction").one()
    detail = json.loads(audit.changes)
    assert detail["before"]["statement_month"] == "2026-09"
    assert detail["after"]["statement_month"] == "2026-10"
    assert detail["before"]["reconciled"] is True
    assert detail["after"]["reconciled"] is False
    assert audit.operator != "anonymous"
    assert detail["reason"] == payload["reason"]


def test_pending_opening_correction_finalizes_without_rewriting_contract(app, db, make_user, admin_headers):
    client, path, opening, _, agreement = setup_policy(app, db, make_user, admin_headers)
    alt = _alt_agreement(db, agreement, "0.15", label="Preferred 15%")
    original = deepcopy(models.PolicyRewriteRevision.query.filter_by(revision_type="issue").one().contract_snapshot)
    tx_id = opening["transaction"]["id"]
    context = client.get(path + "/corrections", headers=admin_headers).json["data"]
    assert {row["id"] for row in context["insurer_agreements"]} >= {agreement.id, alt.id}
    payload = correction_payload(
        client, path, admin_headers, "policy", tx_id,
        premium="1000.01", commission_agreement_id=alt.id,
    )
    response = client.patch(f"{path}/transactions/policy/{tx_id}", headers=admin_headers, json=payload)
    assert response.status_code == 200, response.json
    tx = models.PolicyRewriteTransaction.query.one()
    assert tx.status == "pending" and tx.gross_commission is None and tx.statement_month is None
    assert tx.agreement_snapshot["company"]["id"] == alt.id
    assert Decimal(tx.agreement_snapshot["company"]["rate"]) == Decimal("0.15")
    # Brokerage/branch/agent split remains locked to the original commission setup (10 / 25 / 65).
    assert Decimal(tx.agreement_snapshot["brokerage"]["percentage"]) == Decimal("10")
    assert Decimal(tx.agreement_snapshot["branch"]["percentage"]) == Decimal("25")
    assert Decimal(tx.agreement_snapshot["agent"]["percentage"]) == Decimal("65")
    response = client.post(path + "/finalize-financials", headers=admin_headers, json={
        "version": response.json["data"]["version"], "statement_month": "2026-10",
    })
    assert response.status_code == 200, response.json
    db.session.expire_all()
    tx = models.PolicyRewriteTransaction.query.one()
    assert (tx.premium, tx.gross_commission, tx.brokerage_amount, tx.branch_amount, tx.agent_amount) == (
        Decimal("1000.01"), Decimal("150.00"), Decimal("15.00"), Decimal("37.50"), Decimal("97.50"),
    )
    assert models.PolicyRewriteRevision.query.filter_by(revision_type="issue").one().contract_snapshot == original
    assert models.PolicyRewriteQuote.query.one().premium == Decimal(original["premium"])


def test_correction_propagates_exact_inverses_and_clears_all_affected_reconciliation(app, db, make_user, admin_headers):
    client, path, _, account, agreement = setup_policy(app, db, make_user, admin_headers)
    alt = _alt_agreement(db, agreement, "0.17", label="Preferred 17%")
    result = issue(client, path, admin_headers, edit(client, path, admin_headers, start(
        client, path, admin_headers, "2027-02-01T00:01",
    ), "10.01"), {"statement_month": "2026-09"})
    tx_id = result["change"]["transactions"][0]["id"]
    preview = client.post(path + "/cancellations/preview", headers=admin_headers, json={
        "version": result["version"], "effective_at": "2027-01-01T00:01",
    }).json["data"]
    cancelled = client.post(path + "/cancellations", headers=admin_headers, json={
        "version": preview["version"], "effective_at": "2027-01-01T00:01",
        "affected_change_ids": preview["affected_change_ids"],
        "premium": "-50", "financials": {"statement_month": "2026-10"},
    }).json["data"]
    void = models.PolicyRewriteLifecycleTransaction.query.filter_by(transaction_type="PCH_VOID").one()
    confirmed = client.post(f"{path}/cancellations/transactions/{void.id}/finalize", headers=admin_headers, json={
        "version": cancelled["version"], "premium": "-10.01", "statement_month": "2026-10",
    })
    assert confirmed.status_code == 200, confirmed.json
    restored = client.post(f"{path}/cancellations/{void.cancellation_id}/restore", headers=admin_headers, json={
        "version": confirmed.json["data"]["version"], "action": "rescind",
        "financials": {"statement_month": "2026-11"},
    })
    assert restored.status_code == 200, restored.json
    restored_row = models.PolicyRewriteLifecycleTransaction.query.filter_by(transaction_type="PCH_RESTORE").one()
    response = client.post(f"{path}/cancellations/transactions/{restored_row.id}/finalize", headers=admin_headers, json={
        "version": restored.json["data"]["version"], "premium": "10.01", "statement_month": "2026-11",
    })
    assert response.status_code == 200, response.json
    source = db.session.get(models.PolicyRewriteTransaction, tx_id)
    for row in (source, void, restored_row):
        row.reconciled = True
        row.reconciled_by = account.writing_user_id
        row.reconciled_at = datetime(2026, 11, 1)
    db.session.commit()
    payload = correction_payload(client, path, admin_headers, "policy", tx_id, premium="20.01", commission_agreement_id=alt.id, clear_reconciliation=True)
    response = client.patch(f"{path}/transactions/policy/{tx_id}", headers=admin_headers, json=payload)
    assert response.status_code == 200, response.json
    assert len(response.json["data"]["transactions"]) == 3
    db.session.expire_all()
    for field in ("premium", "gross_commission", "brokerage_amount", "branch_amount", "agent_amount"):
        assert getattr(void, field) == -getattr(source, field)
        assert getattr(restored_row, field) == getattr(source, field)
    assert source.premium == Decimal("20.01")
    assert source.agreement_snapshot["company"]["id"] == alt.id
    assert Decimal(source.agreement_snapshot["company"]["rate"]) == Decimal("0.17")
    assert source.agreement_snapshot == void.agreement_snapshot == restored_row.agreement_snapshot
    assert all(not row.reconciled and row.reconciled_at is row.reconciled_by is None for row in (source, void, restored_row))
    assert [row.statement_month for row in (source, void, restored_row)] == ["2026-09", "2026-10", "2026-11"]
    inverse_payload = correction_payload(client, path, admin_headers, "lifecycle", void.id, premium="-99")
    assert client.patch(f"{path}/transactions/lifecycle/{void.id}", headers=admin_headers, json=inverse_payload).status_code == 409
    inverse_payload = correction_payload(client, path, admin_headers, "lifecycle", void.id, statement_month="2026-12")
    response = client.patch(f"{path}/transactions/lifecycle/{void.id}", headers=admin_headers, json=inverse_payload)
    assert response.status_code == 200, response.json
    assert models.PolicyRewriteLifecycleTransaction.query.filter_by(id=restored_row.id).one().statement_month == "2026-11"


def test_corrected_change_rate_survives_actual_premium_finalization_and_later_reversal(app, db, make_user, admin_headers):
    client, path, _, _, agreement = setup_policy(app, db, make_user, admin_headers)
    alt = _alt_agreement(db, agreement, "0.2", label="Preferred 20%")
    result = issue(client, path, admin_headers, edit(client, path, admin_headers, start(client, path, admin_headers), "10"))
    tx = result["change"]["transactions"][0]
    payload = correction_payload(client, path, admin_headers, "policy", tx["id"], commission_agreement_id=alt.id)
    corrected = client.patch(f"{path}/transactions/policy/{tx['id']}", headers=admin_headers, json=payload)
    assert corrected.status_code == 200, corrected.json
    finalized = client.post(f"{path}/changes/transactions/{tx['id']}/finalize", headers=admin_headers, json={
        "version": corrected.json["data"]["version"], "premium": "50.01", "statement_month": "2026-10",
    })
    assert finalized.status_code == 200, finalized.json
    reversed_tx = client.post(f"{path}/changes/{result['change']['id']}/reverse", headers=admin_headers, json={
        "version": finalized.json["data"]["version"], "financials": {"statement_month": "2026-11"},
    })
    assert reversed_tx.status_code == 200, reversed_tx.json
    rows = models.PolicyRewriteTransaction.query.filter_by(change_id=result["change"]["id"]).order_by(models.PolicyRewriteTransaction.id).all()
    for field in ("premium", "gross_commission", "brokerage_amount", "branch_amount", "agent_amount"):
        assert getattr(rows[0], field) == -getattr(rows[1], field)


def test_transaction_corrections_validate_version_shape_and_atomic_audit(app, db, make_user, admin_headers, monkeypatch):
    from app.services.policy import rewrite_correction_service

    client, path, opening, _, _ = setup_policy(app, db, make_user, admin_headers)
    tx_id = opening["transaction"]["id"]
    endpoint = f"{path}/transactions/policy/{tx_id}"
    payload = correction_payload(client, path, admin_headers, "policy", tx_id, premium="100")
    for invalid in (
        {"reason": " "}, {"effective_date": "2027-02-01"}, {"transaction_type": "XLC"},
        {"insurer_rate": "0.15"}, {"brokerage_percentage": "10"}, {"agent_percentage": "60"},
        {"commission_agreement_id": 999999}, {"premium": "-1"},
    ):
        response = client.patch(endpoint, headers=admin_headers, json={**payload, **invalid})
        assert response.status_code == 422, response.json
    assert client.patch(endpoint, headers=admin_headers, json={**payload, "version": opening["version"] - 1}).status_code == 409
    assert client.patch(path + "/transactions/other/1", headers=admin_headers, json=payload).status_code == 404
    assert client.patch(path + "/transactions/policy/999999", headers=admin_headers, json=payload).status_code == 404
    before = models.PolicyRewriteTransaction.query.one().premium
    def fail(*args, **kwargs):
        raise RuntimeError("audit failure")
    monkeypatch.setattr(rewrite_correction_service, "create_audit_log", fail)
    assert client.patch(endpoint, headers=admin_headers, json=payload).status_code == 500
    assert models.PolicyRewriteTransaction.query.one().premium == before
    assert models.PolicyRewriteQuote.query.one().version == opening["version"]


def test_policy_number_correction_updates_selected_drafts_and_new_document_context_only(app, db, make_user, admin_headers):
    import json
    from app.services.policy.rewrite_documents import build_document_context

    client, path, opening, account, agreement = setup_policy(app, db, make_user, admin_headers)
    agreement.transaction_types = "NBS,RWL"
    db.session.add_all([
        models.BrokerageBranchAgreement(
            brokerage_id=account.brokerage_id, branch_id=account.branch_id,
            transaction_type="RWL", brokerage_percentage=Decimal("10"),
        ),
        models.UserCommissionAgreement(
            branch_id=account.branch_id, user_id=account.writing_user_id,
            transaction_type="RWL", user_percentage=Decimal("65"),
        ),
    ])
    db.session.commit()
    drafts = []
    for _ in range(2):
        response = client.post(path + "/renewals", headers=admin_headers, json={
            "version": client.get(path, headers=admin_headers).json["data"]["version"],
            "premium": "1000", "expiry_date": "2028-12-01",
            "commission_agreement_id": agreement.id,
        })
        assert response.status_code == 201, response.json
        drafts.append(response.json["data"]["renewal"])
    revisions = {rev.id: deepcopy(rev.contract_snapshot) for rev in models.PolicyRewriteRevision.query.all()}
    draft_sources = {draft.id: deepcopy(draft.renewal_source_snapshot) for draft in models.PolicyRewriteQuote.query.filter_by(status="quote").all()}
    context = client.get(path + "/corrections", headers=admin_headers).json["data"]
    assert len(context["draft_renewals"]) == 2
    payload = {
        "version": context["version"], "policy_number": " FINAL-POLICY-123 ",
        "reason": "Replace binder number with insurer policy number",
        "draft_renewals": [{"id": drafts[0]["id"], "version": drafts[0]["version"]}],
    }
    stale = client.patch(path + "/policy-number", headers=admin_headers, json={
        **payload, "draft_renewals": [{"id": drafts[0]["id"], "version": drafts[0]["version"] + 1}],
    })
    assert stale.status_code == 409, stale.json
    assert db.session.get(models.PolicyRewriteQuote, opening["id"]).policy_number == opening["policy_number"]
    response = client.patch(path + "/policy-number", headers=admin_headers, json=payload)
    assert response.status_code == 200, response.json
    db.session.expire_all()
    quote = db.session.get(models.PolicyRewriteQuote, opening["id"])
    assert quote.policy_number == "FINAL-POLICY-123"
    assert db.session.get(models.PolicyRewriteQuote, drafts[0]["id"]).policy_number == "FINAL-POLICY-123"
    assert db.session.get(models.PolicyRewriteQuote, drafts[1]["id"]).policy_number == opening["policy_number"]
    assert revisions == {rev.id: rev.contract_snapshot for rev in models.PolicyRewriteRevision.query.all()}
    assert draft_sources == {draft.id: draft.renewal_source_snapshot for draft in models.PolicyRewriteQuote.query.filter_by(status="quote").all()}
    revision = models.PolicyRewriteRevision.query.filter_by(quote_id=quote.id, revision_type="issue").one()
    context = build_document_context(quote, revision)
    assert context["data"]["policy"]["policy_number"] == "FINAL-POLICY-123"
    assert revision.contract_snapshot["policy_number"] == opening["policy_number"]
    assert client.get(path + "/revisions", headers=admin_headers).json["data"]["policy_number"] == "FINAL-POLICY-123"
    audit = models.AuditLog.query.filter_by(entity_type="policy_rewrite_quote", entity_id=str(quote.id)).order_by(models.AuditLog.id.desc()).first()
    assert json.loads(audit.changes)["before"]["policy_number"] == opening["policy_number"]
    assert json.loads(audit.changes)["after"]["policy_number"] == "FINAL-POLICY-123"
    assert models.PolicyRewriteTransaction.query.one().premium == Decimal(str(opening["transaction"]["premium"]))
    renewed = db.session.get(models.PolicyRewriteQuote, drafts[0]["id"])
    response = client.post(path.rsplit("/", 1)[0] + f"/{renewed.id}/review", headers=admin_headers, json={"version": renewed.version})
    assert response.status_code == 200, response.json


def test_policy_number_correction_rejects_another_chain_and_rolls_back_audit_failure(app, db, make_user, admin_headers, monkeypatch):
    from app.services.policy import rewrite_correction_service
    from tests.test_policy_rewrite_auto_quotes import _quote_payload

    client, path, opening, _, agreement = setup_policy(app, db, make_user, admin_headers)
    member = db.session.get(models.AccountMember, opening["named_insureds"][0]["member_id"])
    company = db.session.get(models.InsuranceCompany, opening["insurance_company_id"])
    line = db.session.get(models.LineOfBusiness, opening["line_of_business_id"])
    base = path.rsplit("/", 1)[0]
    other = client.post(base, headers=admin_headers, json=_quote_payload(
        member, company, line, agreement, policy_number="OCCUPIED-POLICY",
    )).json["data"]
    other_path = f"{base}/{other['id']}"
    assert client.post(other_path + "/review", headers=admin_headers, json={"version": other["version"]}).status_code == 200
    assert client.post(other_path + "/issue", headers=admin_headers, json={"version": other["version"]}).status_code == 200
    payload = {"version": opening["version"], "policy_number": "OCCUPIED-POLICY", "reason": "Correction", "draft_renewals": []}
    assert client.patch(path + "/policy-number", headers=admin_headers, json=payload).status_code == 409
    assert client.patch(path + "/policy-number", headers=admin_headers, json={**payload, "policy_number": " "}).status_code == 422
    def fail(*args, **kwargs):
        raise RuntimeError("audit failure")
    monkeypatch.setattr(rewrite_correction_service, "create_audit_log", fail)
    assert client.patch(path + "/policy-number", headers=admin_headers, json={**payload, "policy_number": "NEW-NUMBER"}).status_code == 500
    quote = db.session.get(models.PolicyRewriteQuote, opening["id"])
    assert quote.policy_number == opening["policy_number"]
    assert quote.version == opening["version"]


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    from app.routers import policy_rewrite_changes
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
    contract = deepcopy(snapshot["contract_data"])
    for driver in contract["drivers"]:
        driver.pop("member_snapshot", None)
        driver.setdefault("suspensions", [])
    contract["vehicles"][0]["make"] = make
    response = client.put(f"{path}/changes/{change['id']}", headers=headers, json={
        "version": result["version"], "effective_at": change["effective_at"],
        "named_insured_ids": [row["member_id"] for row in snapshot["named_insureds"]],
        "contract_data": contract, "policy_information": snapshot["policy_information"],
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
    from app.routers import policy_rewrite_changes as api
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
    assert models.PolicyRewriteQuote.query.one().contract_data == original["contract_data"]
    assert models.PolicyRewriteTransaction.query.filter_by(transaction_type="NBS").count() == 1
    listing = client.get(path + "/changes", headers=admin_headers).json["data"]
    assert listing["latest_contract"]["contract_data"]["vehicles"][0]["make"] == "Toyota"
    assert listing["applicable_contract"]["contract_data"]["vehicles"][0]["make"] == "Honda"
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
    assert listing["latest_contract"]["contract_data"]["vehicles"][0]["make"] == "Honda"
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
    assert earlier["change"]["contract_snapshot"]["contract_data"]["vehicles"][0]["make"] == "Toyota"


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
    from app.routers import policy_rewrite_changes as api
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
def test_review_accepts_financial_only_changes_and_actual_assignment_edits(app, db, make_user, admin_headers, assignment_role):
    client, path, _, _, _ = setup_policy(app, db, make_user, admin_headers)
    original = deepcopy(models.PolicyRewriteRevision.query.filter_by(revision_type="issue").one().contract_snapshot)
    result = edit(client, path, admin_headers, start(client, path, admin_headers), "100", "Honda")
    if assignment_role is not None:
        snapshot = deepcopy(result["change"]["contract_snapshot"])
        for driver in snapshot["contract_data"]["drivers"]:
            driver.pop("member_snapshot", None)
            driver["vehicle_assignments"] = [] if assignment_role == "unassigned" else [{
                "vehicle_key": driver["principal_vehicle_key"], "role": assignment_role,
            }]
        response = client.put(f"{path}/changes/{result['change']['id']}", headers=admin_headers, json={
            "version": result["version"], "effective_at": result["change"]["effective_at"],
            "named_insured_ids": [row["member_id"] for row in snapshot["named_insureds"]],
            "contract_data": snapshot["contract_data"], "policy_information": snapshot["policy_information"],
            "premium": "100",
        })
        assert response.status_code == 200, response.json
        result = response.json["data"]
        if assignment_role == "principal":
            assert result["change"]["contract_snapshot"]["contract_data"] == original["contract_data"]
    response = client.post(f"{path}/changes/{result['change']['id']}/review", headers=admin_headers, json={"version": result["version"]})
    assert response.status_code == 200, response.json
    issued = issue(client, path, admin_headers, result)
    if assignment_role in (None, "principal"):
        assert issued["change"]["contract_snapshot"]["contract_data"] == original["contract_data"]
    else:
        assignments = issued["change"]["contract_snapshot"]["contract_data"]["drivers"][0]["vehicle_assignments"]
        assert assignments == ([] if assignment_role == "unassigned" else [{"vehicle_key": "vehicle-1", "role": assignment_role}])
    assert models.PolicyRewriteRevision.query.filter_by(revision_type="issue").one().contract_snapshot == original


def test_review_rejects_empty_change_without_contract_diff_premium_or_notes(app, db, make_user, admin_headers):
    client, path, _, _, _ = setup_policy(app, db, make_user, admin_headers)
    draft = start(client, path, admin_headers)
    response = client.post(
        f"{path}/changes/{draft['change']['id']}/review",
        headers=admin_headers,
        json={"version": draft["version"]},
    )
    assert response.status_code == 422, response.json
    assert "Enter a contract change, change premium, or notes" in response.json["message"]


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
    assert snapshot["contract_data"]["drivers"][0]["member_snapshot"] == initial["contract_data"]["drivers"][0]["member_snapshot"]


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
    other_path = f"/api/accounts/{other.customer_code}/policy-rewrite/quotes/{result['change']['contract_snapshot']['quote_id']}"
    assert client.get(other_path + "/changes", headers=admin_headers).status_code == 404
    assert client.post(other_path + "/changes", headers=admin_headers, json={"version": result["version"], "effective_at": "2027-02-01T00:01"}).status_code == 404
    invalid = client.post(f"{path}/changes/999999/reverse", headers=admin_headers, json={"version": result["version"], "financials": None})
    assert invalid.status_code == 404
    invalid = client.post(f"{path}/changes/transactions/999999/finalize", headers=admin_headers, json={"version": result["version"], "premium": 10, "statement_month": "2027-01"})
    assert invalid.status_code == 404


@pytest.mark.parametrize(
    ("coverage_type", "empty_contract"),
    [
        ("auto", {"vehicles": [], "drivers": []}),
        ("home", {"schema_version": 2, "locations": []}),
        ("garage_auto", {"schema_version": 1, "locations": []}),
    ],
)
def test_policy_changes_succeed_without_recorded_assets(
    client, db, make_user, admin_headers, coverage_type, empty_contract,
):
    from datetime import date
    from tests.factories import make_account, make_branch, make_member, make_rewrite_quote

    branch = make_branch(db)
    user = make_user(
        username=f"writer_{coverage_type}",
        is_admin=True,
        brokerage_id=branch.brokerage_id,
        branch_id=branch.id,
    )
    account = make_account(db, brokerage_id=user.brokerage_id, branch_id=user.branch_id, writing_user_id=user.id)
    insured = make_member(db, account, first_name="Alex", last_name="Holder", is_primary=True)
    quote = make_rewrite_quote(
        db,
        account,
        user,
        status="issued",
        policy_number=f"POL-{coverage_type.upper()}-001",
        start_date=date(2026, 11, 5),
        expiry_date=date(2027, 11, 5),
        assets_unrecorded=True,
        named_insureds=[
            {
                "member_id": insured.id,
                "company_name": None,
                "first_name": "Alex",
                "last_name": "Holder",
                "date_of_birth": None,
            }
        ],
        contract_data=deepcopy(empty_contract),
        policy_information={
            "mailing_same_as_account": True,
            "mailing_address1": None,
            "mailing_address2": None,
            "mailing_city": None,
            "mailing_province": None,
            "mailing_postal_code": None,
            "risk_same_as_mailing": True,
            "risk_address1": None,
            "risk_address2": None,
            "risk_city": None,
            "risk_province": None,
            "risk_postal_code": None,
        },
    )
    lob = db.session.get(models.LineOfBusiness, quote.line_of_business_id)
    lob.coverage_type = coverage_type
    if coverage_type == "garage_auto":
        lob.business_segment = "commercial"
    db.session.add(
        models.PolicyRewriteRevision(
            quote_id=quote.id,
            quote_version=quote.version,
            revision_type="issue",
            contract_snapshot={
                "quote_id": quote.id,
                "policy_number": quote.policy_number,
                "insurance_company_id": quote.insurance_company_id,
                "line_of_business_id": quote.line_of_business_id,
                "start_date": quote.start_date.isoformat(),
                "expiry_date": quote.expiry_date.isoformat(),
                "premium": "1200.00",
                "named_insureds": deepcopy(quote.named_insureds),
                "contract_data": deepcopy(empty_contract),
                "policy_information": deepcopy(quote.policy_information),
                "resolved_addresses": {"mailing": {}, "risk": {}},
                "commission_basis": deepcopy(quote.commission_basis),
            },
            created_by_user_id=user.id,
        )
    )
    db.session.commit()

    path = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes/{quote.id}"
    started = client.post(
        path + "/changes",
        headers=admin_headers,
        json={"version": quote.version, "effective_at": "2027-01-01T00:01"},
    )
    assert started.status_code == 201, started.json
    change_id = started.json["data"]["change"]["id"]
    version = started.json["data"]["version"]

    updated = client.put(
        f"{path}/changes/{change_id}",
        headers=admin_headers,
        json={
            "version": version,
            "effective_at": "2027-01-01T00:01",
            "premium": "25.00",
            "notes": "Mailing address update without assets yet",
            "named_insured_ids": [insured.id],
            "contract_data": deepcopy(empty_contract),
            "policy_information": {
                "mailing_same_as_account": False,
                "mailing_address1": "500 Main St",
                "mailing_address2": None,
                "mailing_city": "Ottawa",
                "mailing_province": "ON",
                "mailing_postal_code": "K1A 0B1",
                "risk_same_as_mailing": True,
                "risk_address1": None,
                "risk_address2": None,
                "risk_city": None,
                "risk_province": None,
                "risk_postal_code": None,
            },
        },
    )
    assert updated.status_code == 200, updated.json
    version = updated.json["data"]["version"]

    reviewed = client.post(
        f"{path}/changes/{change_id}/review",
        headers=admin_headers,
        json={"version": version},
    )
    assert reviewed.status_code == 200, reviewed.json

    issued = client.post(
        f"{path}/changes/{change_id}/issue",
        headers=admin_headers,
        json={"version": reviewed.json["data"]["version"], "financials": None},
    )
    assert issued.status_code == 200, issued.json
    assert issued.json["data"]["change"]["status"] == "issued"
    assert (
        issued.json["data"]["change"]["contract_snapshot"]["resolved_addresses"]["mailing"]["address1"]
        == "500 Main St"
    )


def test_policy_change_refreshes_account_address_when_requested(app, db, make_user, admin_headers):
    client, path, _, account, _ = setup_policy(app, db, make_user, admin_headers)
    account.address1 = "99 Updated Account Ave"
    account.city = "Kingston"
    account.postal_code = "K7L 1A1"
    db.session.commit()

    started = start(client, path, admin_headers)
    change = started["change"]
    snapshot = change["contract_snapshot"]
    contract_data = deepcopy(snapshot["contract_data"])
    for driver in contract_data.get("drivers", []):
        driver.pop("member_snapshot", None)
    updated = client.put(
        f"{path}/changes/{change['id']}",
        headers=admin_headers,
        json={
            "version": started["version"],
            "effective_at": change["effective_at"],
            "named_insured_ids": [row["member_id"] for row in snapshot["named_insureds"]],
            "contract_data": contract_data,
            "policy_information": snapshot["policy_information"],
            "refresh_account_address": True,
            "premium": None,
            "notes": None,
        },
    )
    assert updated.status_code == 200, updated.json
    updated_data = updated.json["data"]
    assert updated_data["change"]["contract_snapshot"]["resolved_addresses"]["mailing"]["address1"] == "99 Updated Account Ave"
    assert updated_data["change"]["contract_snapshot"]["resolved_addresses"]["risk"]["address1"] == "99 Updated Account Ave"

    # An address-only refresh counts as a valid contract change for review and issue
    reviewed = client.post(
        f"{path}/changes/{change['id']}/review",
        headers=admin_headers,
        json={"version": updated_data["version"]},
    )
    assert reviewed.status_code == 200, reviewed.json
    issued = client.post(
        f"{path}/changes/{change['id']}/issue",
        headers=admin_headers,
        json={"version": reviewed.json["data"]["version"], "financials": None},
    )
    assert issued.status_code == 200, issued.json
    final_snapshot = issued.json["data"]["change"]["contract_snapshot"]
    assert final_snapshot["resolved_addresses"]["mailing"]["address1"] == "99 Updated Account Ave"
    assert final_snapshot["resolved_addresses"]["mailing"]["city"] == "Kingston"
    assert final_snapshot["resolved_addresses"]["risk"]["address1"] == "99 Updated Account Ave"
