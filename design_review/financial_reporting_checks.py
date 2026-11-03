"""Reproduce the 2026-11-03 reporting review on disposable PostgreSQL.

Run with pytest -p tests.conftest design_review/financial_reporting_checks.py.
These are characterization checks, not approval of the discrepancies asserted
below. They deliberately exercise current HTTP responses without changing data
or calculation rules in the application.
"""

from datetime import date, datetime
from decimal import Decimal

import models
from tests.factories import make_account, make_policy, make_policy_event


def report(client, headers, path):
    response = client.get(f"/api/{path}", headers=headers)
    assert response.status_code == 200, response.get_json()
    return response.get_json()


def issued_term(db, account=None, **overrides):
    return make_policy(
        db, account=account,
        issued_at=datetime(2026, 1, 1),
        **overrides,
    )


def transaction(db, term, **overrides):
    values = {
        "transaction_date": date(2026, 1, 15),
        "statement_month": "2026-01",
        "premium": Decimal("1000"),
        "gross_commission": Decimal("100"),
        "actual_commission": Decimal("60"),
    }
    values.update(overrides)
    return make_policy_event(db, term, **values)


def test_signed_history_and_renewal_buckets_reconcile(client, db, auth_headers):
    old = issued_term(db, is_active=False)
    renewal = models.PolicyTerm(
        policy_id=old.policy_id, client_customer_code=old.client_customer_code,
        policy_number=old.policy_number, term_type="RWL", term_sequence=1,
        start_date=date(2026, 1, 1), expiry_date=date(2027, 1, 1),
        issued_at=datetime(2026, 1, 1), is_active=True,
    )
    db.session.add(renewal)
    db.session.flush()
    db.session.get(models.Policy, old.policy_id).current_term_id = renewal.id
    db.session.commit()
    rows = [
        transaction(db, old, commission_rate=Decimal("0.1")),
        transaction(db, old, transaction_type="PCH", premium=200, actual_commission=12),
        transaction(db, old, transaction_type="XLC", premium=-100, actual_commission=-6),
        transaction(db, old, transaction_type="REI", premium=50, actual_commission=3),
        transaction(db, renewal, transaction_type="RWL", premium=1500, actual_commission=90),
        transaction(db, renewal, transaction_type="PCH", premium=100, actual_commission=6),
    ]
    transaction(db, renewal, transaction_type="PCH", deleted_at=date(2026, 1, 16))
    for row in rows:
        db.session.add(models.CommissionAllocation(
            transaction_id=row.id, recipient_type="agent", percentage=60,
            amount=row.actual_commission,
        ))
    db.session.commit()
    account = report(client, auth_headers, f"accounts/{old.client_customer_code}/financials")["data"]
    dashboard = report(client, auth_headers, "dashboard/stats?month=2026-01")
    earnings = report(client, auth_headers, "analytics/earnings?fiscal_year=2026")
    detail = report(client, auth_headers, "analytics/earnings/month-details?month=2026-02")
    assert sum(a.amount for a in models.CommissionAllocation.query.all()) == Decimal("165")
    assert account["lifetime_commission"] == dashboard["totalcommission"] == 165
    assert earnings["summary"]["total"] == sum(t["commission"] for t in detail["transactions"]) == 165
    assert dashboard["newbusinesscommission"] == earnings["summary"]["new_business"] == 69
    assert dashboard["renewalcommission"] == earnings["summary"]["renewal"] == 96
    assert len(detail["transactions"]) == 6
    assert next(t for t in detail["transactions"] if t["id"] == rows[0].id)["commission_rate"] == 0.1
    assert account["lifetime_premium"] == 2750
    assert sum(t["premium"] for t in detail["transactions"]) == 2750
    assert dashboard["totalpremium"] == 2500  # Inception premiums, not net written premium.


def test_calendar_action_year_is_not_payment_year(client, db, auth_headers):
    term = issued_term(db)
    transaction(db, term, transaction_date=date(2025, 12, 31))
    account = report(client, auth_headers, f"accounts/{term.client_customer_code}/financials")["data"]
    earnings = report(client, auth_headers, "analytics/earnings?fiscal_year=2026")
    assert account["yearly_summary"][0]["year"] == 2025
    assert earnings["monthly"][0]["month"] == "2026-02"
    assert account["lifetime_commission"] == earnings["summary"]["total"] == 60


def test_manual_adjustment_reconciles_dashboard_and_drilldown(client, db, auth_headers):
    term = issued_term(db)
    transaction(db, term)
    db.session.add(models.EarningsAdjustment(payment_month="2026-02", amount=25))
    db.session.commit()
    earnings = report(client, auth_headers, "analytics/earnings?fiscal_year=2026")
    dashboard = report(client, auth_headers, "dashboard/stats?month=2026-01")
    detail = report(client, auth_headers, "analytics/earnings/month-details?month=2026-02")
    assert earnings["summary"]["total"] == earnings["monthly"][0]["total"] == 85
    assert earnings["monthly"][0]["adjustment"] == 25
    assert dashboard["totalcommission"] == sum(t["commission"] for t in detail["transactions"]) == 60
    assert dashboard["adjustment"] == detail["adjustment"] == 25
    assert detail["total_commission"] == dashboard["adjustedcommission"] == earnings["summary"]["total"]


def test_account_rejects_unknown_agent_share_instead_of_substituting_gross(client, db, auth_headers):
    term = issued_term(db)
    transaction(db, term, actual_commission=None)
    response = client.get(f"/api/accounts/{term.client_customer_code}/financials", headers=auth_headers)
    dashboard = report(client, auth_headers, "dashboard/stats?month=2026-01")
    assert response.status_code == 422
    assert response.get_json()["error"] == "Incomplete financial history"
    assert dashboard["totalcommission"] == 0


def test_account_excludes_unissued_pending_estimates(client, db, auth_headers):
    term = make_policy(db)
    transaction(db, term, status="pending", actual_commission=None)
    account = report(client, auth_headers, f"accounts/{term.client_customer_code}/financials")["data"]
    dashboard = report(client, auth_headers, "dashboard/stats?month=2026-01")
    assert account["lifetime_commission"] == account["lifetime_premium"] == 0
    assert account["transactions"] == []
    assert dashboard["totalcommission"] == dashboard["totalpremium"] == 0


def test_zero_agent_commission_removes_real_dashboard_premium(client, db, auth_headers):
    term = issued_term(db)
    transaction(db, term, actual_commission=0)
    dashboard = report(client, auth_headers, "dashboard/stats?month=2026-01")
    detail = report(client, auth_headers, "analytics/earnings/month-details?month=2026-02")
    earnings = report(client, auth_headers, "analytics/earnings?fiscal_year=2026")
    assert dashboard["totalpremium"] == 0
    assert detail["transactions"][0]["premium"] == 1000
    assert len(detail["transactions"]) == earnings["summary"]["policy_count"] == 1
    assert earnings["monthly"] == []


def test_statement_and_payment_december_boundary(client, db, auth_headers):
    term = issued_term(db)
    transaction(db, term, statement_month="2025-12")
    transaction(db, term, statement_month="2026-11", actual_commission=-10)
    transaction(db, term, statement_month="2026-12", actual_commission=20)
    earnings = report(client, auth_headers, "analytics/earnings?fiscal_year=2026")
    assert [(r["month"], r["total"]) for r in earnings["monthly"]] == [
        ("2026-01", 60), ("2026-12", -10),
    ]
    assert earnings["summary"]["total"] == 50
    next_year = report(client, auth_headers, "analytics/earnings?fiscal_year=2027")
    assert next_year["summary"]["total"] == 20


def test_policy_summary_request_is_capped_and_includes_quotes(client, db, auth_headers, monkeypatch):
    from app.utils.core import pagination

    monkeypatch.setattr(pagination, "_get_max_page_size", lambda: 2)
    account = make_account(db)
    for _ in range(3):
        make_policy(db, account=account, premium=1000)
    result = report(client, auth_headers, "policies?filter[is_active_eq]=true&per_page=500")
    assert result["pagination"]["total"] == 3
    assert result["pagination"]["pages"] == 2
    assert len(result["data"]) == 2
    assert all(p["issued_at"] is None for p in result["data"])


def test_independent_split_rounding_can_exceed_gross_by_one_cent(client, db, auth_headers, test_user):
    term = issued_term(db)
    row = transaction(db, term, premium=Decimal("0.50"), gross_commission=Decimal("0.05"),
                      actual_commission=Decimal("0.03"))
    from app.services.commissions.commission_calculator import _SyntheticStructure

    split = _SyntheticStructure(Decimal("10"), Decimal("30"), Decimal("60")).calculate_for_premium(
        Decimal("0.05"),
    )
    for recipient, percentage, amount in zip(
        ("brokerage", "branch", "agent"), (10, 30, 60), split.values(),
    ):
        db.session.add(models.CommissionAllocation(
            transaction_id=row.id, recipient_type=recipient, percentage=percentage,
            amount=amount, calculated_by=test_user.id,
        ))
    db.session.commit()
    assert sum(a.amount for a in models.CommissionAllocation.query.all()) == Decimal("0.06")
    assert db.session.get(models.PolicyTransaction, row.id).gross_commission == Decimal("0.05")
