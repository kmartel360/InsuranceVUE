"""Financial report aggregates and adjustment bridges on disposable PostgreSQL."""

from datetime import date, datetime
from decimal import Decimal

import pytest

import models
from tests.factories import make_policy, make_policy_event


def get(client, headers, path):
    response = client.get(f"/api/{path}", headers=headers)
    assert response.status_code == 200, response.get_json()
    return response.get_json()


@pytest.fixture
def report_term(db, test_user):
    return make_policy(
        db, writing_user_id=test_user.id,
        issued_at=datetime(2026, 1, 1),
        start_date=date(2026, 1, 1), expiry_date=date(2027, 1, 1),
        premium=1000, latest_premium=1200,
    )


@pytest.mark.parametrize("adjustments", [[Decimal("25.10"), Decimal("-5.03")], [Decimal("0")], []])
def test_adjustment_bridge_matches_overview_detail_dashboard(client, db, auth_headers, report_term, adjustments):
    make_policy_event(
        db, report_term, actual_commission=Decimal("60.25"), statement_month="2026-03",
    )
    make_policy_event(
        db, report_term, transaction_type="XLC", actual_commission=Decimal("-10.10"),
        statement_month="2026-03", premium=-100,
    )
    for amount in adjustments:
        db.session.add(models.EarningsAdjustment(
            payment_month="2026-04", amount=amount, description="Synthetic adjustment",
        ))
    db.session.add(models.EarningsAdjustment(payment_month="2026-03", amount=999))
    db.session.commit()
    overview = get(client, auth_headers, "analytics/earnings?fiscal_year=2026")
    month = next(m for m in overview["monthly"] if m["month"] == "2026-04")
    detail = get(client, auth_headers, "analytics/earnings/month-details?month=2026-04")
    dashboard = get(client, auth_headers, "dashboard/stats?month=2026-03")
    adjustment = float(sum(adjustments))
    total = float(Decimal("50.15") + sum(adjustments))
    assert detail["transaction_commission"] == dashboard["totalcommission"] == 50.15
    assert sum(t["commission"] for t in detail["transactions"]) == pytest.approx(50.15)
    assert month["adjustment"] == dashboard["adjustment"] == detail["adjustment"] == adjustment
    assert month["total"] == detail["total_commission"] == dashboard["adjustedcommission"] == total
    assert len(detail["adjustments"]) == len(adjustments)
    assert overview["summary"]["adjustment"] == float(sum(adjustments) + 999)
    assert overview["summary"]["transaction_commission"] == 50.15
    assert models.EarningsAdjustment.query.count() == len(adjustments) + 1


def test_adjustment_only_month_and_december_payment_mapping(client, db, auth_headers):
    db.session.add_all([
        models.EarningsAdjustment(payment_month="2026-01", amount=Decimal("-248.01")),
        models.EarningsAdjustment(payment_month="2027-01", amount=Decimal("-1626.02")),
    ])
    db.session.commit()
    detail = get(client, auth_headers, "analytics/earnings/month-details?month=2026-01")
    assert detail["transactions"] == []
    assert detail["transaction_commission"] == 0
    assert detail["total_commission"] == detail["adjustment"] == -248.01
    overview = get(client, auth_headers, "analytics/earnings?fiscal_year=2026")
    assert overview["summary"]["total"] == overview["monthly"][0]["total"] == -248.01
    batch = get(client, auth_headers, "dashboard/stats?months=2025-12,2026-12")
    assert batch["2025-12"]["adjustedcommission"] == -248.01
    assert batch["2026-12"]["adjustedcommission"] == -1626.02
    year = get(client, auth_headers, "dashboard/stats?year=2026")
    assert year["adjustment"] == year["adjustedcommission"] == -1626.02


def test_dashboard_adjustment_read_failure_is_not_success_shaped(client, auth_headers, monkeypatch):
    from app.api import dashboard

    def failed(_months):
        raise RuntimeError("Synthetic adjustment read failure")

    monkeypatch.setattr(dashboard, "adjustment_totals", failed)
    for period in ("month=2026-01", "months=2026-01,2026-02"):
        response = client.get(f"/api/dashboard/stats?{period}", headers=auth_headers)
        assert response.status_code == 500
        assert response.get_json()["error"] == "An unexpected error occurred"


def test_book_is_complete_scoped_and_excludes_nonfinancial_allocations(
    client, db, auth_headers, test_user, make_user, monkeypatch,
):
    from app.api import analytics
    from app.utils.core import pagination

    class Today(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 11, 3)

    monkeypatch.setattr(analytics, "datetime", Today)
    monkeypatch.setattr(pagination, "_get_max_page_size", lambda: 2)
    lob = models.LineOfBusiness(name="Synthetic LOB", business_segment="personal")
    db.session.add(lob)
    db.session.commit()
    terms = [
        make_policy(
            db, writing_user_id=test_user.id, issued_at=datetime(2026, 1, 1),
            premium=1000, latest_premium=1200, line_of_business_id=lob.id,
        )
        for _ in range(5)
    ]
    other = make_user(email="other-writer@example.test")
    excluded = [
        {"issued_at": None},
        {"expiry_date": date(2026, 2, 1)},
        {"start_date": date(2026, 12, 1)},
        {"is_active": False},
        {"writing_user_id": other.id},
    ]
    for overrides in excluded:
        make_policy(db, **{
            "writing_user_id": test_user.id, "issued_at": datetime(2026, 1, 1),
            "premium": 9999, **overrides,
        })
    for kind, amount, fields, recipient in [
        ("NBS", 60, {}, test_user.id),
        ("XLC", -10, {}, test_user.id),
        ("PCH", 999, {"deleted_at": date(2026, 2, 1)}, test_user.id),
        ("PCH", 999, {"status": "pending"}, test_user.id),
        ("NRW", 999, {}, test_user.id),
        ("PCH", 999, {}, other.id),
    ]:
        tx = make_policy_event(db, terms[0], transaction_type=kind, **fields)
        db.session.add(models.CommissionAllocation(
            transaction_id=tx.id, recipient_type="agent", recipient_id=recipient,
            percentage=60, amount=amount,
        ))
    db.session.commit()
    book = get(client, auth_headers, "analytics/book-of-business")
    assert book["summary"]["total_policies"] == 5
    assert book["summary"]["total_premium"] == 6000
    assert book["summary"]["total_commission"] == 50
    assert book["companies"][0]["lines_of_business"][0]["policy_count"] == 5
    assert book["agent"]["id"] == test_user.id
    assert "pagination" not in book


def test_account_financials_uses_recorded_agent_history_only(asgi_client, db, auth_headers, report_term):
    report_term.is_active = False
    report_term.policy_status = "renewed"
    report_term.term_type = "RWL"
    db.session.commit()
    rows = [
        make_policy_event(db, report_term, transaction_type="RWL",
                          actual_commission=Decimal("60.25"), gross_commission=100),
        make_policy_event(db, report_term, transaction_type="PCH", premium=200,
                          actual_commission=0, gross_commission=20),
        make_policy_event(db, report_term, transaction_type="XLC", premium=-100,
                          actual_commission=Decimal("-6.03"), gross_commission=-10, status="paid"),
    ]
    row_ids = {row.id for row in rows}
    row_1_id = rows[1].id
    for fields in (
        {"status": "pending", "actual_commission": None},
        {"transaction_type": "NRW"},
        {"transaction_type": "LAP"},
        {"deleted_at": date(2026, 2, 1)},
    ):
        make_policy_event(db, report_term, gross_commission=999, **fields)
    quote = make_policy(db, account=db.session.get(models.Account, report_term.client_customer_code))
    make_policy_event(db, quote, actual_commission=999, gross_commission=999)
    response = asgi_client.get(
        f"/api/accounts/{report_term.client_customer_code}/financials",
        headers=auth_headers,
    )
    assert response.status_code == 200, response.json()
    result = response.json()["data"]
    assert {row["id"] for row in result["transactions"]} == row_ids
    assert result["lifetime_commission"] == 54.22
    assert result["lifetime_premium"] == 1100
    assert result["yearly_summary"][0]["total_commission"] == 54.22
    assert result["yearly_summary"][0]["renewal_commission"] == 54.22
    assert result["policy_summary"][0]["total_commission"] == 54.22
    assert next(row for row in result["transactions"] if row["id"] == row_1_id)["commission"] == 0


@pytest.mark.parametrize("missing", ["actual_commission", "premium"])
def test_account_financials_rejects_incomplete_history_without_gross_or_zero_fallback(
    asgi_client, db, auth_headers, report_term, missing, caplog,
):
    tx = make_policy_event(db, report_term, gross_commission=999, **{missing: None})
    response = asgi_client.get(f"/api/accounts/{report_term.client_customer_code}/financials", headers=auth_headers)
    assert response.status_code == 422
    payload = response.json()
    assert payload["success"] is False
    assert payload["error"] == "Incomplete financial history"
    assert str(tx.id) in payload["message"]
    assert "data" not in payload
    assert "Incomplete financial history" in caplog.text
    db.session.expire_all()
    assert getattr(db.session.get(models.PolicyTransaction, tx.id), missing) is None
