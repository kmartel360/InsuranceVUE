"""Module 6 hardening regression tests: lifecycle RBAC, concurrency/invariants, renewals & work queue."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import pytest

from pydantic import BaseModel

import models
from app.schemas.policy_rewrite_lifecycle import NonNegativeMoneyDecimal, SignedMoneyDecimal
from app.services.policy import rewrite_lines
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.validation.pydantic_base import MoneyDecimal
from tests.auth_support import established_session_headers
from tests.factories import make_account
from tests.test_policy_rewrite_auto_quotes import _financial_policy, _rewrite_auto_setup
from tests.test_policy_rewrite_changes import _alt_agreement, correction_payload
from tests.test_policy_rewrite_slice_b2 import _user_with_permissions
from tests.test_policy_rewrite_work_queue import _work_queue_fixture


def test_negative_zero_money_is_normalized():
    class _Sample(BaseModel):
        pos: MoneyDecimal
        nonneg: NonNegativeMoneyDecimal
        signed: SignedMoneyDecimal

    parsed = _Sample(pos="-0.00", nonneg="-0.00", signed="-0.00")
    assert parsed.pos == Decimal("0.00")
    assert parsed.nonneg == Decimal("0.00")
    assert parsed.signed == Decimal("0.00")
    assert not parsed.pos.is_signed()
    assert not parsed.nonneg.is_signed()
    assert not parsed.signed.is_signed()


def test_auto_renewal_term_allows_month_end_realignment_and_custom_term_with_warning():
    auto_line = models.LineOfBusiness(name="Auto", coverage_type="auto")

    # Standard quote rejects custom 8-month term
    with pytest.raises(PolicyRewriteQuoteError, match="6 months or 1 year"):
        rewrite_lines.validate_term(auto_line, {}, date(2026, 12, 1), date(2027, 8, 1), is_renewal=False)

    # Renewal allows month-end / leap-year realignment without warning
    rewrite_lines.validate_term(auto_line, {}, date(2026, 2, 28), date(2026, 8, 31), is_renewal=True)
    assert rewrite_lines.renewal_term_warnings(auto_line, {}, date(2026, 2, 28), date(2026, 8, 31)) == []
    rewrite_lines.validate_term(auto_line, {}, date(2027, 2, 28), date(2028, 2, 29), is_renewal=True)
    assert rewrite_lines.renewal_term_warnings(auto_line, {}, date(2027, 2, 28), date(2028, 2, 29)) == []

    # Renewal allows custom insurer-issued term length (e.g. 8 months for bundling) with non-blocking warning
    rewrite_lines.validate_term(auto_line, {}, date(2026, 12, 1), date(2027, 8, 1), is_renewal=True)
    warnings = rewrite_lines.renewal_term_warnings(auto_line, {}, date(2026, 12, 1), date(2027, 8, 1))
    assert len(warnings) == 1
    assert "non-standard" in warnings[0].lower() or "months" in warnings[0].lower()


def test_extreme_year_change_effective_at_returns_422_not_500(app, db, make_user, admin_headers):
    client, path, opening, _, _ = _financial_policy(app, db, make_user, admin_headers)
    bad = client.post(
        path + "/changes",
        headers=admin_headers,
        json={"version": opening["version"], "effective_at": "0001-01-01T00:01"},
    )
    assert bad.status_code == 422

    bad_future = client.post(
        path + "/changes",
        headers=admin_headers,
        json={"version": opening["version"], "effective_at": "9999-12-31T23:59"},
    )
    assert bad_future.status_code == 422


def _update_and_issue_change(client, path, headers, version, effective_at):
    ch_resp = client.post(
        path + "/changes",
        headers=headers,
        json={"version": version, "effective_at": effective_at},
    )
    assert ch_resp.status_code == 201, ch_resp.json
    ch = ch_resp.json["data"]
    ch_id = ch["change"]["id"]
    snap = ch["change"]["contract_snapshot"]
    contract_data = {**snap["contract_data"]}
    if contract_data.get("drivers"):
        contract_data["drivers"] = [
            {k: v for k, v in d.items() if k != "member_snapshot"}
            for d in contract_data["drivers"]
        ]
    if contract_data.get("vehicles"):
        vehicles = [dict(v) for v in contract_data["vehicles"]]
        vehicles[0]["make"] = "UpdatedMake"
        contract_data["vehicles"] = vehicles
    upd_resp = client.put(
        f"{path}/changes/{ch_id}",
        headers=headers,
        json={
            "version": ch["version"],
            "effective_at": effective_at,
            "named_insured_ids": [row["member_id"] for row in snap["named_insureds"]],
            "contract_data": contract_data,
            "policy_information": snap["policy_information"],
            "premium": "50.00",
            "notes": "Endorsement update",
        },
    )
    assert upd_resp.status_code == 200, upd_resp.json
    upd = upd_resp.json["data"]
    rev_resp = client.post(
        f"{path}/changes/{ch_id}/review",
        headers=headers,
        json={"version": upd["version"]},
    )
    assert rev_resp.status_code == 200, rev_resp.json
    rev = rev_resp.json["data"]
    iss_resp = client.post(
        f"{path}/changes/{ch_id}/issue",
        headers=headers,
        json={"version": rev["version"], "financials": None, "generate_change_letter": False},
    )
    assert iss_resp.status_code == 200, iss_resp.json
    return iss_resp.json["data"]


def test_strict_financial_and_servicing_rbac_blocks_owning_writer_without_permission(
    app, db, make_user, admin_headers,
):
    client, path, opening, account, _ = _financial_policy(
        app, db, make_user, admin_headers, statement_month="2026-09",
    )
    owner, owner_headers = _user_with_permissions(
        db,
        make_user,
        email="owner-no-fin@example.test",
        permissions=["clients.read", "policies.read", "policies.write"],
        account=account,
    )
    account.writing_user_id = owner.id
    quote = db.session.get(models.PolicyRewriteQuote, opening["id"])
    quote.writing_user_id = owner.id
    db.session.commit()

    # Create a pending change transaction as admin
    issued_ch = _update_and_issue_change(client, path, admin_headers, quote.version, "2027-01-10T00:01")
    ch_id = issued_ch["change"]["id"]
    pch_tx_id = issued_ch["change"]["transactions"][0]["id"]
    v = issued_ch["version"]

    # Owning broker lacking explicit financial/servicing/issue permissions gets 403 on all strict routes
    assert client.get(path + "/corrections", headers=owner_headers).status_code == 403
    assert (
        client.patch(
            path + "/policy-number",
            headers=owner_headers,
            json={"version": v, "policy_number": "NEW-999", "reason": "Test", "draft_renewals": []},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"{path}/transactions/policy/{opening['transaction']['id']}",
            headers=owner_headers,
            json={
                "version": v,
                "premium": 1200,
                "statement_month": "2026-09",
                "commission_agreement_id": opening["commission_agreement_id"],
                "reason": "Test",
                "clear_reconciliation": False,
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"{path}/changes/transactions/{pch_tx_id}/finalize",
            headers=owner_headers,
            json={"version": v, "premium": "50.00", "statement_month": "2027-01"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"{path}/changes/{ch_id}/reverse",
            headers=owner_headers,
            json={"version": v, "financials": None},
        ).status_code
        == 403
    )


def test_corrections_scope_policy_number_per_insurer_propagate_agreement_and_block_stubs(
    app, db, make_user, admin_headers,
):
    client, path, opening, account, base_agreement = _financial_policy(
        app, db, make_user, admin_headers, statement_month="2026-09",
    )
    # Create a second insurer and verify same policy number is allowed on a different insurer
    other_company = models.InsuranceCompany(name="Other Insurer Co")
    db.session.add(other_company)
    db.session.flush()
    other_quote = models.PolicyRewriteQuote(
        client_customer_code=account.customer_code,
        status="issued",
        policy_number="SHARED-POL-1",
        insurance_company_id=other_company.id,
        line_of_business_id=opening["line_of_business_id"],
        commission_agreement_id=base_agreement.id,
        brokerage_id=account.brokerage_id,
        branch_id=account.branch_id,
        writing_user_id=account.writing_user_id,
        start_date=date(2026, 12, 1),
        expiry_date=date(2027, 12, 1),
        premium=Decimal("1000.00"),
        named_insureds=[],
        contract_data={},
        policy_information={},
        commission_basis=opening["commission_basis"],
        issued_at=datetime.now(timezone.utc),
    )
    db.session.add(other_quote)
    db.session.commit()

    # Renaming opening quote to SHARED-POL-1 (different insurer) succeeds!
    rename = client.patch(
        path + "/policy-number",
        headers=admin_headers,
        json={
            "version": opening["version"],
            "policy_number": "SHARED-POL-1",
            "reason": "Final insurer policy number",
            "draft_renewals": [],
        },
    )
    assert rename.status_code == 200, rename.json

    # Opening NBS commission agreement edit propagates to quote.commission_agreement_id & commission_basis
    alt = _alt_agreement(db, base_agreement, "0.1800", label="Corrected 18%")
    tx_id = opening["transaction"]["id"]
    payload = correction_payload(
        client, path, admin_headers, "policy", tx_id, commission_agreement_id=alt.id,
    )
    edited = client.patch(f"{path}/transactions/policy/{tx_id}", headers=admin_headers, json=payload)
    assert edited.status_code == 200, edited.json
    db.session.expire_all()
    quote = db.session.get(models.PolicyRewriteQuote, opening["id"])
    assert quote.commission_agreement_id == alt.id
    assert quote.commission_basis["company"]["id"] == alt.id
    assert Decimal(str(quote.commission_basis["company"]["rate"])) == Decimal("0.1800")

    # Historical stub is blocked from corrections
    quote.is_historical_stub = True
    db.session.commit()
    stub_edit = client.patch(
        path + "/policy-number",
        headers=admin_headers,
        json={
            "version": quote.version,
            "policy_number": "STUB-EDIT",
            "reason": "Should fail",
            "draft_renewals": [],
        },
    )
    assert stub_edit.status_code == 409


def test_predecessor_cancellation_blocked_when_active_issued_renewal_exists_and_auto_renewed_status(
    app, db, make_user, admin_headers,
):
    client, path, opening, account, base_agreement = _financial_policy(
        app, db, make_user, admin_headers, statement_month="2026-09",
    )
    # Place policy within the 45-day renewal issuance window
    quote = db.session.get(models.PolicyRewriteQuote, opening["id"])
    expiry = date.today() + timedelta(days=20)
    start = expiry.replace(year=expiry.year - 1)
    quote.start_date = start
    quote.expiry_date = expiry
    # Add RWL agreements so renewal can be issued
    rwl_co = models.CommissionCompanyAgreement(
        insurance_company_id=base_agreement.insurance_company_id,
        line_of_business_id=base_agreement.line_of_business_id,
        transaction_types="RWL",
        commission_rate=Decimal("0.15"),
        effective_date=start,
    )
    db.session.add_all([
        rwl_co,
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

    # Manual "renewed" status rejected before any issued successor exists
    manual = client.patch(
        f"/api/policy-rewrite/renewals/{opening['id']}/status",
        headers=admin_headers,
        json={"version": quote.version, "renewal_status": "renewed"},
    )
    assert manual.status_code == 409

    # Issue a renewal term -> auto-sets predecessor.renewal_status = "renewed"
    issued_renewal = client.post(
        path + "/renewals/issue",
        headers=admin_headers,
        json={
            "version": quote.version,
            "commission_agreement_id": rwl_co.id,
            "expiry_date": expiry.replace(year=expiry.year + 1).isoformat(),
            "premium": "1500.00",
            "financials": None,
        },
    )
    assert issued_renewal.status_code == 201, issued_renewal.json
    renewal_data = issued_renewal.json["data"]["renewal"]

    db.session.expire_all()
    predecessor = db.session.get(models.PolicyRewriteQuote, opening["id"])
    assert predecessor.renewal_status == "renewed"

    # Attempting to cancel predecessor while active issued renewal exists returns 409
    cancel_pred = client.post(
        path + "/cancellations",
        headers=admin_headers,
        json={
            "version": predecessor.version,
            "effective_at": f"{start.isoformat()}T12:00",
            "affected_change_ids": [],
            "premium": "-500.00",
            "financials": None,
        },
    )
    assert cancel_pred.status_code == 409

    # Cancel the renewal first -> then cancelling predecessor succeeds
    renewal_path = path.rsplit("/", 1)[0] + f"/{renewal_data['id']}"
    cancel_ren = client.post(
        renewal_path + "/renewal-cancellation",
        headers=admin_headers,
        json={
            "version": renewal_data["version"],
            "affected_change_ids": [],
            "financials": None,
        },
    )
    assert cancel_ren.status_code == 201, cancel_ren.json

    db.session.expire_all()
    predecessor = db.session.get(models.PolicyRewriteQuote, opening["id"])
    cancel_pred_after = client.post(
        path + "/cancellations",
        headers=admin_headers,
        json={
            "version": predecessor.version,
            "effective_at": f"{start.isoformat()}T12:00",
            "affected_change_ids": [],
            "premium": "-500.00",
            "financials": None,
        },
    )
    assert cancel_pred_after.status_code == 201, cancel_pred_after.json


def test_deactivated_account_blocks_changes_and_renewals_and_cancelled_beats_expired(
    app, db, make_user, admin_headers,
):
    client, path, opening, account, base_agreement = _financial_policy(
        app, db, make_user, admin_headers, statement_month="2026-09",
    )
    # Deactivate account -> starting a change or creating a renewal is blocked with 409
    account.active = False
    db.session.commit()

    ch_resp = client.post(
        path + "/changes",
        headers=admin_headers,
        json={"version": opening["version"], "effective_at": "2027-01-10T00:01"},
    )
    assert ch_resp.status_code == 409

    ren_resp = client.post(
        path + "/renewals",
        headers=admin_headers,
        json={
            "version": opening["version"],
            "commission_agreement_id": base_agreement.id,
            "expiry_date": "2028-12-01",
            "premium": "1500.00",
        },
    )
    assert ren_resp.status_code == 409

    # Reactivate, cancel, then backdate both term & cancellation -> term_state must still be "cancelled" (not "expired")
    account.active = True
    db.session.commit()
    cancel_resp = client.post(
        path + "/cancellations",
        headers=admin_headers,
        json={
            "version": opening["version"],
            "effective_at": "2027-01-01T00:01",
            "affected_change_ids": [],
            "premium": "-200.00",
            "financials": None,
        },
    )
    assert cancel_resp.status_code == 201, cancel_resp.json
    quote = db.session.get(models.PolicyRewriteQuote, opening["id"])
    quote.start_date = date(2024, 1, 1)
    quote.expiry_date = date(2025, 1, 1)
    cancellation = models.PolicyRewriteCancellation.query.filter_by(quote_id=quote.id).one()
    cancellation.effective_at = datetime(2024, 6, 1, 5, 1, tzinfo=timezone.utc)
    db.session.commit()

    history = client.get(path + "/cancellations", headers=admin_headers)
    assert history.status_code == 200
    assert history.json["data"]["term_state"] == "cancelled"


def test_pipeline_and_work_queue_follow_account_owner_allow_csr_status_and_surface_30d_overdue(
    asgi_client, db, test_user, make_user,
):
    fx = _work_queue_fixture(db, test_user)
    today = date.today()

    broker_b = make_user(
        email="broker-b-reassigned@example.test",
        branch_id=test_user.branch_id,
        brokerage_id=test_user.brokerage_id,
    )
    headers_a = established_session_headers(test_user)
    headers_b = established_session_headers(broker_b)

    # Policy originally written by test_user, expiring in 10 days, plus an overdue renewal (expired 10 days ago)
    # and a stale expired policy (expired 45 days ago -> outside 30-day lookback).
    q_upcoming = fx["make_quote"](number="REASSIGN-UP", expiry=today + timedelta(days=10), writer_id=test_user.id)
    q_overdue = fx["make_quote"](
        number="REASSIGN-OVERDUE",
        start=today - timedelta(days=375),
        expiry=today - timedelta(days=10),
        writer_id=test_user.id,
    )
    q_too_old = fx["make_quote"](
        number="REASSIGN-OLD",
        start=today - timedelta(days=410),
        expiry=today - timedelta(days=45),
        writer_id=test_user.id,
    )

    # Reassign the account to broker_b (without rewriting historical quote.writing_user_id)
    fx["account"].writing_user_id = broker_b.id
    db.session.commit()

    # broker_a no longer sees them in pipeline or work queue
    pipe_a = asgi_client.get("/api/policy-rewrite/renewals?window=30", headers=headers_a).json()["data"]
    assert pipe_a["terms"] == []
    wq_a = asgi_client.get("/api/policy-rewrite/work-queue?kind=renewal", headers=headers_a).json()["data"]
    assert wq_a["items"] == []

    # broker_b sees upcoming in pipeline and BOTH upcoming + 10d-overdue (not 45d-old) in work queue
    pipe_b = asgi_client.get("/api/policy-rewrite/renewals?window=30", headers=headers_b).json()["data"]
    assert [row["id"] for row in pipe_b["terms"]] == [q_upcoming.id]

    wq_b = asgi_client.get("/api/policy-rewrite/work-queue?kind=renewal", headers=headers_b).json()["data"]
    by_quote = {row["quote_id"]: row for row in wq_b["items"]}
    assert set(by_quote.keys()) == {q_upcoming.id, q_overdue.id}
    assert q_too_old.id not in by_quote
    assert by_quote[q_overdue.id]["urgency"] == "overdue"
    assert by_quote[q_overdue.id]["days_delta"] < 0

    # Empty comma-only kind filter returns 422
    bad_kind = asgi_client.get("/api/policy-rewrite/work-queue?kind=,,,", headers=headers_b)
    assert bad_kind.status_code == 422

    # In-scope CSR with policies.write (not the writing_user) can update renewal_status
    _, csr_headers = _user_with_permissions(
        db,
        make_user,
        email="csr-renewals@example.test",
        permissions=["policies.read", "policies.write"],
        account=fx["account"],
    )
    csr_patch = asgi_client.patch(
        f"/api/policy-rewrite/renewals/{q_upcoming.id}/status",
        headers=csr_headers,
        json={"version": q_upcoming.version, "renewal_status": "contacted"},
    )
    assert csr_patch.status_code == 200, csr_patch.json()
    assert csr_patch.json()["data"]["renewal_status"] == "contacted"


def test_reverse_change_requires_admin_when_older_than_90_days(app, db, make_user, admin_headers):
    client, path, opening, account, _ = _financial_policy(
        app, db, make_user, admin_headers, statement_month="2026-09",
    )
    # Issue a change with effective_at 120 days ago
    quote = db.session.get(models.PolicyRewriteQuote, opening["id"])
    old_start = date.today() - timedelta(days=150)
    quote.start_date = old_start
    quote.expiry_date = old_start + timedelta(days=365)
    db.session.commit()

    old_effective = (date.today() - timedelta(days=120)).isoformat() + "T00:01"
    issued = _update_and_issue_change(client, path, admin_headers, quote.version, old_effective)
    ch_id = issued["change"]["id"]

    # Non-admin with policies.issue cannot reverse a >90 day backdated change
    _, issuer_headers = _user_with_permissions(
        db,
        make_user,
        email="issuer-non-admin@example.test",
        permissions=["clients.read", "policies.read", "policies.write", "policies.issue"],
        account=account,
    )
    blocked = client.post(
        f"{path}/changes/{ch_id}/reverse",
        headers=issuer_headers,
        json={"version": issued["version"], "financials": None},
    )
    assert blocked.status_code in (403, 422)

    # Admin CAN reverse it
    allowed = client.post(
        f"{path}/changes/{ch_id}/reverse",
        headers=admin_headers,
        json={"version": issued["version"], "financials": None},
    )
    assert allowed.status_code == 200, allowed.json
