from datetime import date, datetime, timezone
from decimal import Decimal

import models
from sqlalchemy import null
from app.services.policy import rewrite_analytics
from tests.factories import make_account


def _report_quote(db, account, company, lob, agreements, *, number, start, expiry, premium, renewal_of=None):
    quote = models.PolicyRewriteQuote(
        client_customer_code=account.customer_code,
        status="issued",
        renewal_of_id=renewal_of.id if renewal_of else None,
        insurer_issued_at=datetime(2026, 11, 1, tzinfo=timezone.utc) if renewal_of else None,
        renewal_source_snapshot={} if renewal_of else null(),
        policy_number=number,
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        commission_agreement_id=agreements[0].id,
        brokerage_branch_agreement_id=agreements[1].id,
        user_commission_agreement_id=agreements[2].id,
        brokerage_id=account.brokerage_id,
        branch_id=account.branch_id,
        writing_user_id=account.writing_user_id,
        start_date=start,
        expiry_date=expiry,
        premium=Decimal(premium),
        named_insureds=[],
        contract_data={},
        policy_information={},
        commission_basis={
            "company": {"rate": "0.12"},
            "brokerage": {"percentage": "10"},
            "branch": {"percentage": "30"},
            "agent": {"percentage": "60"},
        },
        issued_at=datetime(2026, 11, 1),
    )
    db.session.add(quote)
    db.session.flush()
    return quote


def _confirmed_transaction(db, quote, *, kind, statement_month, premium, commission):
    db.session.add(models.PolicyRewriteTransaction(
        quote_id=quote.id,
        transaction_type=kind,
        effective_date=quote.start_date,
        premium=Decimal(premium),
        statement_month=statement_month,
        status="confirmed",
        gross_commission=Decimal(commission),
        brokerage_amount=Decimal("10"),
        branch_amount=Decimal("20"),
        agent_amount=Decimal(commission),
        agreement_snapshot=quote.commission_basis,
    ))


def _report_fixture(db, test_user):
    brokerage = db.session.get(models.Brokerage, test_user.brokerage_id)
    branch = db.session.get(models.Branch, test_user.branch_id)
    account = make_account(
        db,
        brokerage_id=brokerage.id,
        branch_id=branch.id,
        writing_user_id=test_user.id,
    )
    company = models.InsuranceCompany(name="Rewrite reporting insurer")
    lob = models.LineOfBusiness(
        name="Rewrite reporting auto",
        business_segment="personal",
        coverage_type="auto",
    )
    db.session.add_all([company, lob])
    db.session.flush()
    agreements = [
        models.CommissionCompanyAgreement(
            insurance_company_id=company.id,
            line_of_business_id=lob.id,
            transaction_types="NBS,RWL",
            commission_rate=Decimal("0.12"),
            effective_date=date(2020, 1, 1),
        ),
        models.BrokerageBranchAgreement(
            brokerage_id=brokerage.id,
            branch_id=branch.id,
            transaction_type="NBS",
            brokerage_percentage=Decimal("10"),
        ),
        models.UserCommissionAgreement(
            branch_id=branch.id,
            user_id=test_user.id,
            transaction_type="NBS",
            user_percentage=Decimal("60"),
        ),
    ]
    db.session.add_all(agreements)
    db.session.flush()
    previous = _report_quote(
        db, account, company, lob, agreements,
        number="RW-100", start=date(2025, 12, 1), expiry=date(2026, 12, 1),
        premium="1000.00",
    )
    renewal = _report_quote(
        db, account, company, lob, agreements,
        number="RW-101", start=date(2026, 12, 1), expiry=date(2027, 12, 1),
        premium="1200.00", renewal_of=previous,
    )
    _confirmed_transaction(
        db, previous, kind="NBS", statement_month="2025-12",
        premium="1000.00", commission="60.00",
    )
    _confirmed_transaction(
        db, renewal, kind="RWL", statement_month="2026-01",
        premium="1200.00", commission="72.00",
    )
    db.session.commit()
    return account, previous, renewal, company, lob


def test_rewrite_earnings_and_month_detail_use_confirmed_rewrite_ledgers(
    asgi_client, db, auth_headers, test_user,
):
    _, _, renewal, _, _ = _report_fixture(db, test_user)
    cancellation = models.PolicyRewriteCancellation(
        quote_id=renewal.id,
        effective_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
        cancellation_type="ordinary",
        bound_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
        contract_snapshot={"commission_basis": renewal.commission_basis},
        affected_change_ids=[],
        invalidated_draft_ids=[],
    )
    db.session.add(cancellation)
    db.session.flush()
    db.session.add(models.PolicyRewriteLifecycleTransaction(
        quote_id=renewal.id,
        cancellation_id=cancellation.id,
        transaction_type="XLC",
        effective_date=date(2026, 2, 1),
        premium=Decimal("-100.00"),
        status="confirmed",
        statement_month="2026-02",
        gross_commission=Decimal("-12.00"),
        brokerage_amount=Decimal("-1.20"),
        branch_amount=Decimal("-3.60"),
        agent_amount=Decimal("-7.20"),
        agreement_snapshot=renewal.commission_basis,
    ))
    db.session.commit()

    response = asgi_client.get(
        "/api/policy-rewrite/analytics/earnings?fiscal_year=2026",
        headers=auth_headers,
    )
    assert response.status_code == 200, response.json()
    result = response.json()["data"]
    assert result["summary"]["new_business"] == 60
    assert result["summary"]["renewal"] == 64.8
    assert result["summary"]["total"] == 124.8
    assert next(row for row in result["monthly"] if row["month"] == "2026-01")["new_business"] == 60
    assert next(row for row in result["monthly"] if row["month"] == "2026-02")["renewal"] == 72
    assert next(row for row in result["monthly"] if row["month"] == "2026-03")["renewal"] == -7.2
    assert result["by_line_of_business"][0]["count"] == 3
    assert result["by_company"][0]["total"] == 124.8

    detail = asgi_client.get(
        "/api/policy-rewrite/analytics/earnings/month-details?month=2026-02",
        headers=auth_headers,
    )
    assert detail.status_code == 200
    detail_data = detail.json()["data"]
    assert detail_data["statement_month"] == "2026-01"
    assert detail_data["transaction_commission"] == 72
    assert [(row["transaction_type"], row["policy_number"]) for row in detail_data["transactions"]] == [
        ("RWL", "RW-101"),
    ]


def test_rewrite_book_is_writer_scoped_and_uses_current_issued_term(
    asgi_client, db, auth_headers, test_user, monkeypatch,
):
    _, previous, renewal, _, _ = _report_fixture(db, test_user)

    class Today(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 15)

    monkeypatch.setattr(rewrite_analytics, "date", Today)
    response = asgi_client.get(
        "/api/policy-rewrite/analytics/book-of-business?active_only=true",
        headers=auth_headers,
    )
    assert response.status_code == 200, response.json()
    result = response.json()["data"]
    assert result["summary"]["total_policies"] == 1
    assert result["summary"]["total_premium"] == 1200
    assert result["summary"]["total_commission"] == 72
    assert result["companies"][0]["lines_of_business"][0]["policy_count"] == 1
    assert previous.id != renewal.id


def test_rewrite_analytics_rejects_invalid_query_and_requires_auth(asgi_client, db, auth_headers):
    invalid = asgi_client.get(
        "/api/policy-rewrite/analytics/earnings/month-details?month=2026-13",
        headers=auth_headers,
    )
    assert invalid.status_code == 422
    assert invalid.json()["error"] == "Validation failed"

    unauthenticated = asgi_client.get("/api/policy-rewrite/analytics/book-of-business")
    assert unauthenticated.status_code == 401


def test_rewrite_earnings_merge_payment_month_adjustments(asgi_client, db, auth_headers, test_user):
    _report_fixture(db, test_user)
    db.session.add_all([
        models.EarningsAdjustment(payment_month="2026-02", amount=Decimal("5.50"), description="Bonus"),
        models.EarningsAdjustment(payment_month="2026-05", amount=Decimal("-2.00"), description="Fee"),
        models.EarningsAdjustment(payment_month="2027-01", amount=Decimal("99.00")),
    ])
    db.session.commit()

    result = asgi_client.get(
        "/api/policy-rewrite/analytics/earnings?fiscal_year=2026", headers=auth_headers,
    ).json()["data"]
    assert result["summary"]["adjustment"] == 3.5
    assert result["summary"]["transaction_commission"] == 132
    assert result["summary"]["total"] == 135.5
    months = {row["month"]: row for row in result["monthly"]}
    assert months["2026-01"]["adjustment"] == 0
    assert (months["2026-02"]["adjustment"], months["2026-02"]["total"]) == (5.5, 77.5)
    assert months["2026-05"] == {
        "month": "2026-05", "new_business": 0, "renewal": 0,
        "total": -2, "policy_count": 0, "adjustment": -2,
    }

    detail = asgi_client.get(
        "/api/policy-rewrite/analytics/earnings/month-details?month=2026-02",
        headers=auth_headers,
    ).json()["data"]
    assert detail["adjustments"][0]["description"] == "Bonus"
    assert (detail["transaction_commission"], detail["adjustment"], detail["total_commission"]) == (
        72, 5.5, 77.5,
    )


def test_rewrite_reconcile_toggles_both_ledgers_for_the_writer_only(
    asgi_client, db, auth_headers, test_user, make_user,
):
    _, previous, renewal, _, _ = _report_fixture(db, test_user)
    cancellation = models.PolicyRewriteCancellation(
        quote_id=renewal.id,
        effective_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
        cancellation_type="ordinary",
        bound_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
        contract_snapshot={"commission_basis": renewal.commission_basis},
        affected_change_ids=[],
        invalidated_draft_ids=[],
    )
    db.session.add(cancellation)
    db.session.flush()
    lifecycle = models.PolicyRewriteLifecycleTransaction(
        quote_id=renewal.id, cancellation_id=cancellation.id, transaction_type="XLC",
        effective_date=date(2026, 2, 1), premium=Decimal("-100.00"), status="confirmed",
        statement_month="2026-01", gross_commission=Decimal("-12.00"),
        brokerage_amount=Decimal("-1.20"), branch_amount=Decimal("-3.60"),
        agent_amount=Decimal("-7.20"), agreement_snapshot=renewal.commission_basis,
    )
    db.session.add(lifecycle)
    db.session.commit()
    policy_row = models.PolicyRewriteTransaction.query.filter_by(quote_id=renewal.id).one()

    base = "/api/policy-rewrite/analytics/earnings/transactions"
    for ledger, row_id in (("policy", policy_row.id), ("lifecycle", lifecycle.id)):
        response = asgi_client.patch(
            f"{base}/{ledger}/{row_id}/reconcile", json={"reconciled": True}, headers=auth_headers,
        )
        assert response.status_code == 200, response.json()
        assert response.json()["data"]["reconciled"] is True
        assert response.json()["data"]["reconciled_by"] == test_user.email

    detail = asgi_client.get(
        "/api/policy-rewrite/analytics/earnings/month-details?month=2026-02", headers=auth_headers,
    ).json()["data"]
    assert {(row["ledger"], row["reconciled"]) for row in detail["transactions"]} == {
        ("policy", True), ("lifecycle", True),
    }
    audit = models.AuditLog.query.filter_by(
        entity_type="policy_rewrite_lifecycle_transaction", entity_id=str(lifecycle.id),
    ).one()
    assert '"reconcile"' in audit.changes

    cleared = asgi_client.patch(
        f"{base}/policy/{policy_row.id}/reconcile", json={"reconciled": False}, headers=auth_headers,
    ).json()["data"]
    assert (cleared["reconciled"], cleared["reconciled_at"], cleared["reconciled_by"]) == (
        False, None, None,
    )

    previous.writing_user_id = make_user(email="other-writer@example.com").id
    db.session.commit()
    other = models.PolicyRewriteTransaction.query.filter_by(quote_id=previous.id).one()
    assert asgi_client.patch(
        f"{base}/policy/{other.id}/reconcile", json={"reconciled": True}, headers=auth_headers,
    ).status_code == 404
    assert asgi_client.patch(
        f"{base}/bogus/{other.id}/reconcile", json={"reconciled": True}, headers=auth_headers,
    ).status_code == 404
    assert asgi_client.patch(
        f"{base}/policy/{policy_row.id}/reconcile", json={}, headers=auth_headers,
    ).status_code == 422


def test_rewrite_dashboard_stats_trend_and_policy_counts(
    asgi_client, db, auth_headers, test_user, monkeypatch,
):
    _report_fixture(db, test_user)
    db.session.add(models.EarningsAdjustment(payment_month="2026-01", amount=Decimal("4.00")))
    db.session.commit()

    stats = asgi_client.get(
        "/api/policy-rewrite/analytics/dashboard/stats?months=2025-12,2026-01,2026-03",
        headers=auth_headers,
    ).json()["data"]
    assert stats["2025-12"]["newbusinesspremium"] == 1000
    assert stats["2025-12"]["newbusinesscommission"] == 60
    assert (stats["2025-12"]["adjustment"], stats["2025-12"]["adjustedcommission"]) == (4, 64)
    assert stats["2026-01"]["renewalpremium"] == 1200
    assert stats["2026-01"]["renewalcommission"] == 72
    assert stats["2026-03"]["totalcommission"] == 0
    assert asgi_client.get(
        "/api/policy-rewrite/analytics/dashboard/stats?months=2026-13", headers=auth_headers,
    ).status_code == 422

    class Today(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 15)

    monkeypatch.setattr(rewrite_analytics, "date", Today)
    assert rewrite_analytics.commission_trend(test_user.id, 2, today=date(2026, 1, 20)) == [
        {"month": "2025-12", "label": "Dec", "commission": 60.0},
        {"month": "2026-01", "label": "Jan", "commission": 72.0},
    ]
    counts = asgi_client.get(
        "/api/policy-rewrite/analytics/dashboard/policy-counts", headers=auth_headers,
    ).json()["data"]
    assert counts == {"total": 2, "active": 1}
