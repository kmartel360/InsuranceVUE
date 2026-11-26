from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

import models
from tests.auth_support import established_session_headers
from tests.test_account_reset import enable, preview as reset_preview, reset
from tests.test_policy_rewrite_pdf_lifecycle import (
    pdf_quote, clock, issued_policy, data, version, listing, change, bind,
    finalize, evidence, assert_amounts, MONEY,
)


@pytest.fixture(autouse=True)
def cancellation_clock(clock, monkeypatch):
    from app.services.policy import rewrite_cancellation_service

    now = datetime.combine(clock + timedelta(days=30), datetime.min.time(), timezone.utc).replace(hour=17)

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz) if tz else now.replace(tzinfo=None)

    monkeypatch.setattr(rewrite_cancellation_service, "datetime", FixedDatetime)
    return now


def cancel(client, path, headers, effective, premium=None, financials=None):
    preview = data(client.post(path + "/cancellations/preview", headers=headers, json={
        "version": version(client, path, headers), "effective_at": effective,
    }))
    return data(client.post(path + "/cancellations", headers=headers, json={
        "version": preview["version"], "effective_at": effective,
        "affected_change_ids": preview["affected_change_ids"], "premium": premium,
        "financials": financials,
    }), 201)


def restore(client, path, headers, result, action, financials=None):
    return data(client.post(f"{path}/cancellations/{result['cancellations'][-1]['id']}/restore",
                            headers=headers, json={"version": result["version"], "action": action,
                                                   "financials": financials}))


def confirm(client, path, headers, row, premium, month="2026-12"):
    return data(client.post(f"{path}/cancellations/transactions/{row['id']}/finalize", headers=headers, json={
        "version": version(client, path, headers), "premium": premium, "statement_month": month,
    }))


def test_future_cancellation_blocks_pch_immediately_and_rescinds_exactly(issued_policy, admin_headers, clock):
    client, path, opening, _, _ = issued_policy
    draft = change(client, path, admin_headers, f"{clock + timedelta(days=35)}T00:01", "10", "3000000")
    frozen = evidence()
    result = cancel(client, path, admin_headers, f"{clock + timedelta(days=45)}T00:01", "-300.01",
                    {"statement_month": "2026-11"})
    assert result["recorded_status"] == "cancelled"
    assert result["in_force"] is True
    cancellation_version = result["version"]
    assert_amounts(result["transactions"][0], "-300.01")
    quote = data(client.get(path, headers=admin_headers))
    assert quote["recorded_status"] == "cancelled"
    assert quote["financial_summary"]["net_term_premium"] == float(Decimal(str(opening["premium"])) - Decimal("300.01"))
    for endpoint, payload in [
        (path + "/changes", {"effective_at": f"{clock + timedelta(days=10)}T00:01"}),
        (f"{path}/changes/{draft['change']['id']}/review", {}),
        (f"{path}/changes/{draft['change']['id']}/issue", {"financials": None}),
    ]:
        response = client.post(endpoint, headers=admin_headers, json={"version": result["version"], **payload})
        assert response.status_code == 409, response.json
    blocked_update = client.put(f"{path}/changes/{draft['change']['id']}", headers=admin_headers, json={
        "version": result["version"], "effective_at": draft["change"]["effective_at"],
        "premium": "10", "named_insured_ids": [row["member_id"] for row in opening["named_insureds"]],
        "contract_data": {
            **draft["change"]["contract_snapshot"]["contract_data"],
            "drivers": [
                {key: value for key, value in driver.items() if key != "member_snapshot"}
                for driver in draft["change"]["contract_snapshot"]["contract_data"]["drivers"]
            ],
        },
        "policy_information": draft["change"]["contract_snapshot"]["policy_information"],
    })
    assert blocked_update.status_code == 409, blocked_update.json
    assert version(client, path, admin_headers) == cancellation_version
    restored = restore(client, path, admin_headers, result, "rescind", {"statement_month": "2026-12"})
    assert restored["recorded_status"] == "issued"
    assert restored["in_force"] is True
    assert restored["net_term_premium"] == opening["premium"]
    original, inverse = restored["transactions"]
    assert inverse["inverse_of_id"] == original["id"]
    for field in ("premium", *MONEY):
        assert Decimal(str(original[field])) == -Decimal(str(inverse[field]))
    stale = client.post(f"{path}/changes/{draft['change']['id']}/review", headers=admin_headers,
                        json={"version": restored["version"]})
    assert stale.status_code == 409
    change(client, path, admin_headers, f"{clock + timedelta(days=35)}T00:01", "10", "3000000")
    assert evidence() == frozen


def test_cancellation_reverses_later_changes_and_restores_pending_financial_chain(issued_policy, admin_headers, clock):
    client, path, opening, _, _ = issued_policy
    first = bind(client, path, admin_headers, change(
        client, path, admin_headers, f"{clock + timedelta(days=10)}T00:01", "0", "3000000",
    ), {"statement_month": "2026-11"})
    later = bind(client, path, admin_headers, change(
        client, path, admin_headers, f"{clock + timedelta(days=60)}T00:01", None, "5000000",
    ))
    before = listing(client, path, admin_headers)
    frozen = evidence()
    result = cancel(client, path, admin_headers, f"{clock + timedelta(days=20)}T00:01")
    assert result["in_force"] is False
    assert result["cancellations"][0]["affected_change_ids"] == [later["change"]["id"]]
    assert listing(client, path, admin_headers)["latest_change_id"] == first["change"]["id"]
    assert result["premium_complete"] is False
    result = restore(client, path, admin_headers, result, "reinstate")
    assert result["in_force"] is True
    current = listing(client, path, admin_headers)
    assert current["latest_contract"] == before["latest_contract"]
    assert current["applicable_contract"] == before["applicable_contract"]
    assert all(row["status"] == "pending" for row in result["transactions"])
    assert [(row["transaction_type"], row["premium"]) for row in result["transactions"]] == [
        ("PCH_VOID", None), ("XLC", 0), ("PCH_RESTORE", None), ("XLC_REV", 0),
    ]
    finalize(client, path, admin_headers, later["change"]["transactions"][0]["id"], "100.01", "2026-11")
    result = data(client.get(path + "/cancellations", headers=admin_headers))
    for row in result["transactions"]:
        result = confirm(client, path, admin_headers, row, {
            "PCH_VOID": "-100.01", "XLC": "0", "PCH_RESTORE": "100.01", "XLC_REV": "0",
        }[row["transaction_type"]])
    assert result["pending_transactions"] == 0
    assert result["net_term_premium"] == opening["premium"] + 100.01
    assert evidence() == frozen
    assert models.PolicyTerm.query.count() == models.AutoPolicy.query.count() == 0


def test_unknown_refund_becomes_pending_zero_late_adjustments_are_separate(issued_policy, admin_headers, clock):
    client, path, opening, _, agreement = issued_policy
    result = cancel(client, path, admin_headers, f"{clock + timedelta(days=20)}T00:01")
    result = restore(client, path, admin_headers, result, "reinstate")
    original, inverse = result["transactions"]
    assert original["premium"] == inverse["premium"] == 0
    assert original["status"] == inverse["status"] == "pending"
    wrong = client.post(f"{path}/cancellations/transactions/{original['id']}/finalize", headers=admin_headers, json={
        "version": result["version"], "premium": "-300", "statement_month": "2026-12",
    })
    assert wrong.status_code == 409
    premature = client.post(f"{path}/cancellations/transactions/{inverse['id']}/finalize", headers=admin_headers, json={
        "version": result["version"], "premium": "0", "statement_month": "2026-12",
    })
    assert premature.status_code == 409
    confirm(client, path, admin_headers, original, "0", "2026-11")
    confirmed = confirm(client, path, admin_headers, inverse, "0", "2026-12")
    originals = deepcopy(confirmed["transactions"])
    agreement.commission_rate = Decimal(".99")
    models.db.session.commit()
    adjusted = data(client.post(f"{path}/cancellations/transactions/{original['id']}/adjust",
                               headers=admin_headers, json={
        "version": confirmed["version"], "premium": "-300", "reason": "Insurer statement received",
        "financials": {"statement_month": "2027-01"},
    }), 201)
    assert adjusted["transactions"][:2] == originals
    assert len(adjusted["transactions"]) == 3
    assert_amounts(adjusted["transactions"][-1], "-300")
    assert adjusted["net_term_premium"] == opening["premium"] - 300
    counterpart = data(client.post(f"{path}/cancellations/transactions/{inverse['id']}/adjust",
                                  headers=admin_headers, json={
        "version": adjusted["version"], "premium": "300", "reason": "Restoration statement received",
        "financials": None,
    }), 201)
    assert counterpart["transactions"][-1]["status"] == "pending"
    final = confirm(client, path, admin_headers, counterpart["transactions"][-1], "300", "2027-02")
    assert final["net_term_premium"] == opening["premium"]


def test_restore_historical_term_does_not_extend_expiry(issued_policy, admin_headers, clock, monkeypatch):
    from app.services.policy import rewrite_cancellation_service as service

    client, path, opening, _, _ = issued_policy
    result = cancel(client, path, admin_headers, f"{clock + timedelta(days=20)}T00:01", "0")
    after_expiry = datetime.fromisoformat(opening["expiry_date"]).replace(tzinfo=timezone.utc) + timedelta(days=7)

    class AfterExpiry(datetime):
        @classmethod
        def now(cls, tz=None):
            return after_expiry.astimezone(tz)

    monkeypatch.setattr(service, "datetime", AfterExpiry)
    result = restore(client, path, admin_headers, result, "reinstate")
    assert result["in_force"] is False
    assert result["recorded_status"] == "issued"
    assert data(client.get(path, headers=admin_headers))["expiry_date"] == opening["expiry_date"]


def test_stale_impact_invalid_dates_and_audit_failure_leave_no_cancellation(issued_policy, admin_headers, clock, monkeypatch):
    from app.routers import policy_rewrite_cancellations as api

    client, path, _, _, _ = issued_policy
    result = bind(client, path, admin_headers, change(
        client, path, admin_headers, f"{clock + timedelta(days=60)}T00:01", "100", "3000000",
    ))
    payload = {
        "version": result["version"], "effective_at": f"{clock + timedelta(days=20)}T00:01",
        "affected_change_ids": [], "premium": None, "financials": None,
    }
    assert client.post(path + "/cancellations", headers=admin_headers, json=payload).status_code == 409
    payload["affected_change_ids"] = [result["change"]["id"]]

    def fail(*args, **kwargs):
        raise RuntimeError("audit failure")

    monkeypatch.setattr(api, "create_audit_log", fail)
    assert client.post(path + "/cancellations", headers=admin_headers, json=payload).status_code == 500
    assert models.PolicyRewriteCancellation.query.count() == models.PolicyRewriteLifecycleTransaction.query.count() == 0
    assert version(client, path, admin_headers) == result["version"]
    assert listing(client, path, admin_headers)["latest_change_id"] == result["change"]["id"]


@pytest.mark.parametrize("premium", ["-300.01", "0", "100.01"])
def test_cancellation_known_amount_can_confirm_later_and_restore_exactly(issued_policy, admin_headers, clock, premium):
    client, path, opening, _, _ = issued_policy
    result = cancel(client, path, admin_headers, f"{clock + timedelta(days=20)}T00:01", premium)
    assert result["transactions"][0]["status"] == "pending"
    result = confirm(client, path, admin_headers, result["transactions"][0], premium)
    result = restore(client, path, admin_headers, result, "reinstate", {"statement_month": "2027-01"})
    assert_amounts(result["transactions"][0], premium)
    for field in ("premium", *MONEY):
        assert Decimal(str(result["transactions"][1][field])) == -Decimal(str(result["transactions"][0][field]))
    assert result["net_term_premium"] == opening["premium"]


def test_cancellation_effective_minute_and_action_distinction(issued_policy, admin_headers, clock, monkeypatch):
    from app.services.policy import rewrite_cancellation_service as service

    client, path, _, _, _ = issued_policy
    effective = f"{clock + timedelta(days=45)}T00:01"
    result = cancel(client, path, admin_headers, effective)
    wrong_action = client.post(f"{path}/cancellations/{result['cancellations'][0]['id']}/restore",
                               headers=admin_headers, json={
        "version": result["version"], "action": "reinstate", "financials": None,
    })
    assert wrong_action.status_code == 409
    instant = service.changes.toronto_instant(datetime.fromisoformat(effective))
    as_of = instant - timedelta(seconds=1)

    class Boundary(datetime):
        @classmethod
        def now(cls, tz=None):
            return as_of.astimezone(tz)

    monkeypatch.setattr(service, "datetime", Boundary)
    assert data(client.get(path + "/cancellations", headers=admin_headers))["in_force"] is True
    as_of = instant
    assert data(client.get(path + "/cancellations", headers=admin_headers))["in_force"] is False
    result = restore(client, path, admin_headers, result, "reinstate")
    assert result["in_force"] is True


def test_cancellation_rejects_outside_term_duplicate_stale_and_wrong_scope(issued_policy, admin_headers, clock, make_user):
    client, path, opening, _, _ = issued_policy
    outsider = make_user(email="outside-cancellation@example.test")
    outside_headers = established_session_headers(outsider)
    for endpoint in ("/cancellations", "/revisions"):
        assert client.get(path + endpoint, headers=outside_headers).status_code == 404
    assert client.post(path + "/cancellations/preview", headers=outside_headers, json={
        "version": opening["version"], "effective_at": f"{clock}T00:01",
    }).status_code == 404
    assert client.get(path + "/cancellations").status_code == 401
    for effective in (f"{clock - timedelta(days=1)}T00:01", opening["expiry_date"] + "T00:01",
                      "2027-03-14T02:30", "2026-11-01T01:30"):
        response = client.post(path + "/cancellations/preview", headers=admin_headers, json={
            "version": opening["version"], "effective_at": effective,
        })
        assert response.status_code == 422, response.json
    result = cancel(client, path, admin_headers, f"{clock + timedelta(days=20)}T00:01", "0")
    assert client.post(path + "/cancellations/preview", headers=admin_headers, json={
        "version": result["version"], "effective_at": f"{clock + timedelta(days=21)}T00:01",
    }).status_code == 409
    stale = client.post(f"{path}/cancellations/{result['cancellations'][0]['id']}/restore",
                        headers=admin_headers, json={
        "version": opening["version"], "action": "reinstate", "financials": None,
    })
    assert stale.status_code == 409
    result = restore(client, path, admin_headers, result, "reinstate")
    duplicate = client.post(f"{path}/cancellations/{result['cancellations'][0]['id']}/restore",
                            headers=admin_headers, json={
        "version": result["version"], "action": "reinstate", "financials": None,
    })
    assert duplicate.status_code == 409
    assert models.PolicyRewriteCancellation.query.count() == 1
    assert models.PolicyRewriteLifecycleTransaction.query.count() == 2


def test_repeated_cancellation_restore_then_guarded_reset_removes_all_owned_history(
    issued_policy, admin_headers, clock, db, tmp_path, monkeypatch,
):
    from app.utils.documents.file_storage import FileStorageService

    client, path, opening, account, _ = issued_policy
    monkeypatch.setattr(FileStorageService, "BASE_UPLOAD_DIR", tmp_path)
    later = bind(client, path, admin_headers, change(
        client, path, admin_headers, f"{clock + timedelta(days=60)}T00:01", "100.01", "3000000",
    ), {"statement_month": "2026-11"})
    for _ in range(2):
        result = cancel(client, path, admin_headers, f"{clock + timedelta(days=20)}T00:01", "0")
        result = restore(client, path, admin_headers, result, "reinstate")
    assert len(result["cancellations"]) == 2
    assert len(result["transactions"]) == 8
    assert result["net_term_premium"] == opening["premium"] + 100.01
    assert listing(client, path, admin_headers)["latest_change_id"] == later["change"]["id"]
    for row in result["transactions"]:
        result = confirm(client, path, admin_headers, row, str(row["premium"]))
    original = next(row for row in result["transactions"] if row["transaction_type"] == "XLC")
    result = data(client.post(f"{path}/cancellations/transactions/{original['id']}/adjust",
                             headers=admin_headers, json={
        "version": result["version"], "premium": "-10", "reason": "Statement adjustment", "financials": None,
    }), 201)
    enable(db)
    account.is_test_data = True
    db.session.commit()
    code = account.customer_code
    loaded = reset_preview(client, code, admin_headers)
    data(reset(client, code, admin_headers, loaded))
    for model in (models.PolicyRewriteCancellation, models.PolicyRewriteLifecycleTransaction,
                  models.PolicyRewriteQuote, models.PolicyRewriteChange, models.PolicyRewriteRevision,
                  models.PolicyRewriteTransaction):
        assert model.query.count() == 0
    assert models.AuditLog.query.filter_by(entity_type="policy_rewrite_cancellation").count() > 0


@pytest.mark.parametrize("operation", ["restore", "finalize", "adjust"])
def test_financial_and_restoration_audit_failures_are_atomic(
    issued_policy, admin_headers, clock, monkeypatch, operation,
):
    from app.routers import policy_rewrite_cancellations as api

    client, path, _, _, _ = issued_policy
    result = cancel(client, path, admin_headers, f"{clock + timedelta(days=20)}T00:01",
                    "0" if operation == "adjust" else None,
                    {"statement_month": "2026-11"} if operation == "adjust" else None)
    if operation == "restore":
        endpoint = f"{path}/cancellations/{result['cancellations'][0]['id']}/restore"
        payload = {"action": "reinstate", "financials": None}
    else:
        endpoint = f"{path}/cancellations/transactions/{result['transactions'][0]['id']}/{operation}"
        payload = {"premium": "-300", **(
            {"reason": "Statement received", "financials": {"statement_month": "2026-12"}}
            if operation == "adjust" else {"statement_month": "2026-12"}
        )}
    frozen = evidence()

    def fail(*args, **kwargs):
        raise RuntimeError("audit failure")

    monkeypatch.setattr(api, "create_audit_log", fail)
    response = client.post(endpoint, headers=admin_headers, json={"version": result["version"], **payload})
    assert response.status_code == 500
    assert data(client.get(path + "/cancellations", headers=admin_headers)) == result
    assert evidence() == frozen
