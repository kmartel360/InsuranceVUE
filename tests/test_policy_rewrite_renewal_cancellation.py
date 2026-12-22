from datetime import datetime, timedelta, timezone
from decimal import Decimal
from importlib import import_module

import pytest

import models
from app.extensions import db
from tests.auth_support import established_session_headers
from tests.test_account_reset import enable, preview as reset_preview, reset
from tests.test_policy_rewrite_pdf_lifecycle import (
    pdf_quote, clock, issued_policy, data, version, change, bind, listing, evidence, MONEY,
)
from tests.test_policy_rewrite_renewals import renewal_clock, renewal_agreements, prepare, issue
from tests.test_policy_rewrite_cancellations import confirm, restore


@pytest.fixture
def renewal_policy(issued_policy, renewal_agreements, admin_headers, clock):
    client, path, original, account, _ = issued_policy
    early, _ = renewal_agreements
    draft = prepare(client, path, admin_headers, original, early,
                    f"{clock + timedelta(days=12)}T12:00", "5000.01")
    renewal_path, renewal = issue(client, path, admin_headers, draft)
    return client, renewal_path, renewal, path, original, account


def cancel_renewal(client, path, headers, financials=None, reason=None):
    impact = data(client.post(path + "/renewal-cancellation/preview", headers=headers,
                             json={"version": version(client, path, headers)}))
    return data(client.post(path + "/renewal-cancellation", headers=headers, json={
        "version": impact["version"], "affected_change_ids": impact["affected_change_ids"],
        "financials": financials, "reason": reason,
    }), 201)


def set_clock(monkeypatch, now):
    from app.services.policy import rewrite_cancellation_service, rewrite_change_service
    from app.routers import policy_rewrite_changes

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz) if tz else now.replace(tzinfo=None)

    for module in (rewrite_cancellation_service, rewrite_change_service, policy_rewrite_changes):
        monkeypatch.setattr(module, "datetime", FixedDatetime)


def assert_inverse(source, inverse):
    for field in ("premium", *MONEY):
        assert Decimal(str(inverse[field])) == -Decimal(str(source[field]))


def test_renewal_full_inverse_pending_financials_and_same_term_withdrawal(
    renewal_policy, admin_headers,
):
    client, path, renewal, predecessor_path, predecessor, _ = renewal_policy
    frozen = evidence()
    before = data(client.get(predecessor_path, headers=admin_headers))
    impact = data(client.post(path + "/renewal-cancellation/preview", headers=admin_headers,
                             json={"version": renewal["version"]}))
    assert impact["premium"] == -5000.01
    assert impact["effective_at"] == renewal["start_date"] + "T00:01"
    assert impact["opening_transaction"]["id"] == renewal["transaction"]["id"]
    result = cancel_renewal(client, path, admin_headers)
    assert result["cancellations"][0]["cancellation_type"] == "renewal"
    cancellation = result["transactions"][0]
    assert cancellation["renewal_transaction_id"] == renewal["transaction"]["id"]
    assert cancellation["premium"] == -5000.01
    assert cancellation["status"] == "pending"
    assert result["net_term_premium"] == 0
    assert result["recorded_status"] == "cancelled"
    assert result["in_force"] is False
    failed = client.post(f"{path}/cancellations/transactions/{cancellation['id']}/finalize",
                         headers=admin_headers, json={
        "version": result["version"], "premium": "-5000.01", "statement_month": "2027-01",
    })
    assert failed.status_code == 409
    # Withdrawal before start restores this same term; financial readiness is separate.
    result = restore(client, path, admin_headers, result, "rescind")
    assert result["recorded_status"] == "issued"
    assert result["net_term_premium"] == 5000.01
    original = data(client.post(path + "/finalize-financials", headers=admin_headers, json={
        "version": result["version"], "statement_month": "2027-01",
    }))["transaction"]
    result = confirm(client, path, admin_headers, cancellation, "-5000.01", "2027-02")
    inverse = result["transactions"][1]
    result = confirm(client, path, admin_headers, inverse, "5000.01", "2027-03")
    assert_inverse(original, result["transactions"][0])
    assert_inverse(result["transactions"][0], result["transactions"][1])
    assert result["pending_transactions"] == 0
    assert data(client.get(predecessor_path, headers=admin_headers)) == before
    assert data(client.get(path, headers=admin_headers))["id"] == renewal["id"]
    assert evidence() == frozen


@pytest.mark.parametrize("premium", ["0", "5000.01"])
def test_confirmed_renewal_cancel_exact_saved_commissions(
    issued_policy, renewal_agreements, admin_headers, clock, premium,
):
    client, path, original, _, _ = issued_policy
    early, _ = renewal_agreements
    draft = prepare(client, path, admin_headers, original, early,
                    f"{clock + timedelta(days=12)}T12:00", premium)
    path, renewal = issue(client, path, admin_headers, draft, {"statement_month": "2027-01"})
    early.commission_rate = Decimal(".99")
    db.session.commit()
    db.session.refresh(early)
    assert early.commission_rate == Decimal(".99")
    result = cancel_renewal(client, path, admin_headers, {"statement_month": "2027-02"})
    assert_inverse(renewal["transaction"], result["transactions"][0])
    assert result["net_term_premium"] == 0
    result = restore(client, path, admin_headers, result, "rescind", {"statement_month": "2027-03"})
    assert result["net_term_premium"] == float(premium)
    assert result["pending_transactions"] == 0
    # Each explicit cycle links back to the same RWL; no replacement term is created.
    result = cancel_renewal(client, path, admin_headers, {"statement_month": "2027-04"})
    assert result["net_term_premium"] == 0
    result = restore(client, path, admin_headers, result, "rescind", {"statement_month": "2027-05"})
    assert result["net_term_premium"] == float(premium)
    assert len(result["cancellations"]) == 2
    assert models.PolicyRewriteQuote.query.count() == 2


@pytest.mark.parametrize("when", ["before", "start", "expired"])
def test_renewal_withdrawal_effective_minute_and_expiry(
    renewal_policy, admin_headers, monkeypatch, when,
):
    from app.services.policy.rewrite_change_service import TORONTO

    client, path, renewal, predecessor_path, _, _ = renewal_policy
    result = cancel_renewal(client, path, admin_headers)
    start = datetime.fromisoformat(renewal["start_date"] + "T00:01").replace(tzinfo=TORONTO)
    expiry = datetime.fromisoformat(renewal["expiry_date"] + "T00:01").replace(tzinfo=TORONTO)
    now = {"before": start - timedelta(microseconds=1), "start": start, "expired": expiry}[when]
    set_clock(monkeypatch, now)
    action = "rescind" if when == "before" else "reinstate"
    wrong = "reinstate" if action == "rescind" else "rescind"
    assert client.post(f"{path}/cancellations/{result['cancellations'][0]['id']}/restore",
                       headers=admin_headers, json={
        "version": result["version"], "action": wrong, "financials": None,
    }).status_code == 409
    result = restore(client, path, admin_headers, result, action)
    assert result["in_force"] is (when == "start")
    assert result["term_state"] == {"before": "future", "start": "in_force", "expired": "expired"}[when]
    assert data(client.get(path, headers=admin_headers))["expiry_date"] == renewal["expiry_date"]
    assert data(client.get(predecessor_path, headers=admin_headers))["in_force"] is (when == "before")


def test_later_changes_void_and_restore_at_start_without_mutating_evidence(
    renewal_policy, admin_headers, monkeypatch,
):
    client, path, renewal, old_path, _, _ = renewal_policy
    start = datetime.fromisoformat(renewal["start_date"]).replace(tzinfo=timezone.utc)
    set_clock(monkeypatch, start + timedelta(days=30, hours=17))
    opening = data(client.post(path + "/finalize-financials", headers=admin_headers, json={
        "version": version(client, path, admin_headers), "statement_month": "2027-01",
    }))["transaction"]
    first = bind(client, path, admin_headers, change(
        client, path, admin_headers, f"{(start + timedelta(days=5)).date()}T00:01", "100.01", "3000000",
    ), {"statement_month": "2027-01"})
    second = bind(client, path, admin_headers, change(
        client, path, admin_headers, f"{(start + timedelta(days=10)).date()}T00:01", None, "4000000",
    ))
    draft = change(client, path, admin_headers, f"{(start + timedelta(days=20)).date()}T00:01", "0", "5000000")
    before = listing(client, path, admin_headers)
    frozen = evidence()
    result = cancel_renewal(client, path, admin_headers, {"statement_month": "2027-02"})
    assert result["cancellations"][0]["affected_change_ids"] == [second["change"]["id"], first["change"]["id"]]
    assert result["cancellations"][0]["contract_snapshot"] == before["opening_contract"]
    assert listing(client, path, admin_headers)["latest_change_id"] is None
    assert result["net_term_premium"] is None
    assert client.post(path + "/changes", headers=admin_headers, json={
        "version": result["version"], "effective_at": f"{(start + timedelta(days=25)).date()}T00:01",
    }).status_code == 409
    result = restore(client, path, admin_headers, result, "reinstate", {"statement_month": "2027-03"})
    assert listing(client, path, admin_headers)["latest_contract"] == before["latest_contract"]
    from tests.test_policy_rewrite_pdf_lifecycle import finalize
    finalize(client, path, admin_headers, second["change"]["transactions"][0]["id"], "-50.01", "2027-01")
    result = data(client.get(path + "/cancellations", headers=admin_headers))
    for row in result["transactions"]:
        if row["status"] == "pending":
            result = confirm(client, path, admin_headers, row, str(row["premium"]), "2027-04")
    assert result["net_term_premium"] == 5050.01
    assert result["pending_transactions"] == 0
    xlc = next(row for row in result["transactions"] if row["transaction_type"] == "XLC")
    assert_inverse(opening, xlc)
    assert evidence() == frozen
    assert client.post(f"{path}/changes/{draft['change']['id']}/review", headers=admin_headers,
                       json={"version": result["version"]}).status_code == 409


def test_renewal_cancellation_rejects_overrides_wrong_terms_and_duplicate_commands(
    renewal_policy, admin_headers, make_user,
):
    client, path, renewal, root_path, root, _ = renewal_policy
    assert client.post(root_path + "/renewal-cancellation/preview", headers=admin_headers,
                       json={"version": root["version"]}).status_code == 409
    outsider = make_user(email="renewal-cancel-outsider@example.test")
    assert client.post(path + "/renewal-cancellation/preview",
                       headers=established_session_headers(outsider),
                       json={"version": renewal["version"]}).status_code == 404
    assert client.post(path + "/renewal-cancellation/preview",
                       json={"version": renewal["version"]}).status_code == 401
    payload = {"version": renewal["version"], "affected_change_ids": [], "financials": None}
    for patch in ({"premium": "-1"}, {"effective_at": renewal["expiry_date"] + "T00:01"}):
        assert client.post(path + "/renewal-cancellation", headers=admin_headers,
                           json={**payload, **patch}).status_code == 422
    result = cancel_renewal(client, path, admin_headers)
    assert client.post(path + "/renewal-cancellation", headers=admin_headers, json=payload).status_code == 409
    assert client.post(path + "/renewal-cancellation", headers=admin_headers,
                       json={**payload, "version": result["version"]}).status_code == 409
    assert models.PolicyRewriteCancellation.query.count() == 1
    opening = data(client.post(path + "/finalize-financials", headers=admin_headers, json={
        "version": result["version"], "statement_month": "2027-01",
    }))["transaction"]
    cancellation = result["transactions"][0]
    assert client.post(f"{path}/cancellations/transactions/{cancellation['id']}/finalize",
                       headers=admin_headers, json={
        "version": version(client, path, admin_headers), "premium": "-5000", "statement_month": "2027-02",
    }).status_code == 409
    result = confirm(client, path, admin_headers, cancellation, "-5000.01", "2027-02")
    assert_inverse(opening, result["transactions"][0])


def test_renewal_cancel_audit_failure_and_populated_reset(
    renewal_policy, admin_headers, monkeypatch, tmp_path,
):
    from app.routers import policy_rewrite_cancellations as api
    from app.utils.documents.file_storage import FileStorageService

    client, path, renewal, _, _, account = renewal_policy
    payload = {"version": renewal["version"], "affected_change_ids": [], "financials": None}
    with monkeypatch.context() as patch:
        def fail(*args, **kwargs):
            raise RuntimeError("audit failure")
        patch.setattr(api, "create_audit_log", fail)
        response = client.post(path + "/renewal-cancellation", headers=admin_headers, json=payload)
        assert response.status_code == 500
    assert version(client, path, admin_headers) == renewal["version"]
    assert models.PolicyRewriteCancellation.query.count() == 0
    result = cancel_renewal(client, path, admin_headers)
    result = restore(client, path, admin_headers, result, "rescind")
    migration = import_module("migrations.versions.rewrite_renewal_cancel_001")
    with monkeypatch.context() as patch:
        patch.setattr(migration.op, "get_bind", lambda: db.session.connection())
        with pytest.raises(RuntimeError, match="renewal cancellation history"):
            migration.downgrade()
    monkeypatch.setattr(FileStorageService, "BASE_UPLOAD_DIR", tmp_path)
    enable(db)
    account.is_test_data = True
    db.session.commit()
    code = account.customer_code
    data(reset(client, code, admin_headers, reset_preview(client, code, admin_headers)))
    assert models.PolicyRewriteQuote.query.count() == models.PolicyRewriteLifecycleTransaction.query.count() == 0


def test_draft_and_stale_impact_rejected_without_partial_cancellation(
    issued_policy, renewal_agreements, admin_headers, clock, monkeypatch,
):
    client, path, original, _, _ = issued_policy
    early, _ = renewal_agreements
    draft = prepare(client, path, admin_headers, original, early,
                    f"{clock + timedelta(days=12)}T12:00", "5000.01")
    draft_path = path.rsplit("/", 1)[0] + f"/{draft['id']}"
    assert client.post(draft_path + "/renewal-cancellation/preview", headers=admin_headers,
                       json={"version": draft["version"]}).status_code == 409
    path, renewal = issue(client, path, admin_headers, draft)
    start = datetime.fromisoformat(renewal["start_date"]).replace(tzinfo=timezone.utc)
    set_clock(monkeypatch, start + timedelta(days=30, hours=17))
    impact = data(client.post(path + "/renewal-cancellation/preview", headers=admin_headers,
                             json={"version": renewal["version"]}))
    later = bind(client, path, admin_headers, change(
        client, path, admin_headers, f"{(start + timedelta(days=5)).date()}T00:01", "100.01", "3000000",
    ))
    for supplied_version in (impact["version"], later["version"]):
        assert client.post(path + "/renewal-cancellation", headers=admin_headers, json={
            "version": supplied_version, "affected_change_ids": [], "financials": None,
        }).status_code == 409
    assert models.PolicyRewriteCancellation.query.count() == 0
    assert models.PolicyRewriteLifecycleTransaction.query.count() == 0
