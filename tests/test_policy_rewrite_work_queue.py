from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import models
from sqlalchemy import null
from tests.factories import make_account


def _work_queue_fixture(db, test_user):
    brokerage = db.session.get(models.Brokerage, test_user.brokerage_id)
    branch = db.session.get(models.Branch, test_user.branch_id)
    account = make_account(
        db,
        brokerage_id=brokerage.id,
        branch_id=branch.id,
        writing_user_id=test_user.id,
    )
    prospect = make_account(
        db,
        brokerage_id=brokerage.id,
        branch_id=branch.id,
        writing_user_id=test_user.id,
        is_prospect=True,
        lifecycle_status="prospect",
    )
    company = models.InsuranceCompany(name="Work Queue Test Insurer")
    lob = models.LineOfBusiness(
        name="Work Queue Personal Auto",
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
    basis = {
        "company": {"id": company.id, "name": company.name, "rate": "0.12", "label": None},
        "line_of_business": {"id": lob.id, "name": lob.name},
        "brokerage": {"agreement_id": agreements[1].id, "id": brokerage.id, "percentage": "10"},
        "branch": {"id": branch.id, "percentage": "30"},
        "agent": {
            "agreement_id": agreements[2].id,
            "id": test_user.id,
            "percentage": "60",
            "allow_chargeback": False,
        },
        "transaction_type": "NBS",
        "effective_date": date.today().isoformat(),
    }

    def make_quote(
        *,
        acct=account,
        status="issued",
        number=None,
        start=None,
        expiry=None,
        renewal_status="pending",
        renewal_of=None,
        writer_id=None,
        import_source=None,
        opening_premium_unrecorded=False,
        is_historical_stub=False,
    ):
        start_d = start or (date.today() - timedelta(days=345))
        expiry_d = expiry or (start_d + timedelta(days=365))
        quote = models.PolicyRewriteQuote(
            client_customer_code=acct.customer_code,
            status=status,
            renewal_status=renewal_status,
            renewal_of_id=renewal_of.id if renewal_of else None,
            insurer_issued_at=datetime.now(timezone.utc) if renewal_of else None,
            renewal_source_snapshot={"source": "issued"} if renewal_of else null(),
            import_source=import_source,
            opening_premium_unrecorded=opening_premium_unrecorded,
            is_historical_stub=is_historical_stub,
            policy_number=number,
            insurance_company_id=company.id,
            line_of_business_id=lob.id,
            commission_agreement_id=agreements[0].id,
            brokerage_branch_agreement_id=agreements[1].id,
            user_commission_agreement_id=agreements[2].id,
            brokerage_id=brokerage.id,
            branch_id=branch.id,
            writing_user_id=writer_id or test_user.id,
            start_date=start_d,
            expiry_date=expiry_d,
            premium=Decimal("1200.00"),
            named_insureds=[],
            contract_data={},
            policy_information={},
            commission_basis=basis,
            issued_at=datetime.now(timezone.utc) if status == "issued" else None,
        )
        db.session.add(quote)
        db.session.flush()
        return quote

    return {
        "brokerage": brokerage,
        "branch": branch,
        "account": account,
        "prospect": prospect,
        "basis": basis,
        "make_quote": make_quote,
    }


def test_work_queue_requires_auth_and_validates_query(asgi_client, db, auth_headers):
    unauth = asgi_client.get("/api/policy-rewrite/work-queue")
    assert unauth.status_code == 401

    bad_kind = asgi_client.get("/api/policy-rewrite/work-queue?kind=bogus", headers=auth_headers)
    assert bad_kind.status_code == 422

    bad_limit = asgi_client.get("/api/policy-rewrite/work-queue?limit=0", headers=auth_headers)
    assert bad_limit.status_code == 422


def test_work_queue_pending_financials_30_day_threshold_and_both_ledgers(
    asgi_client, db, auth_headers, test_user,
):
    fx = _work_queue_fixture(db, test_user)
    today = date.today()
    q_old = fx["make_quote"](number="WQ-FIN-OLD", expiry=today + timedelta(days=120))
    q_recent = fx["make_quote"](number="WQ-FIN-NEW", expiry=today + timedelta(days=120))
    q_confirmed = fx["make_quote"](number="WQ-FIN-DONE", expiry=today + timedelta(days=120))

    # Pending opening tx 30 days old -> overdue
    tx_old = models.PolicyRewriteTransaction(
        quote_id=q_old.id,
        transaction_type="NBS",
        effective_date=today - timedelta(days=30),
        premium=Decimal("1200.00"),
        status="pending",
        agreement_snapshot=fx["basis"],
    )
    # Pending change tx 29 days old -> due_soon
    change = models.PolicyRewriteChange(
        quote_id=q_recent.id,
        status="issued",
        effective_at=datetime.now(timezone.utc) - timedelta(days=29),
        premium=None,
        contract_snapshot={},
        created_by_user_id=test_user.id,
        issued_at=datetime.now(timezone.utc),
    )
    db.session.add(change)
    db.session.flush()
    tx_recent = models.PolicyRewriteTransaction(
        quote_id=q_recent.id,
        change_id=change.id,
        transaction_type="PCH",
        effective_date=today - timedelta(days=29),
        premium=None,
        status="pending",
        agreement_snapshot=fx["basis"],
    )
    # Pending lifecycle XLC tx 35 days old -> overdue
    cancel = models.PolicyRewriteCancellation(
        quote_id=q_old.id,
        effective_at=datetime.now(timezone.utc) - timedelta(days=35),
        cancellation_type="ordinary",
        bound_at=datetime.now(timezone.utc),
        contract_snapshot={},
        affected_change_ids=[],
        invalidated_draft_ids=[],
    )
    db.session.add(cancel)
    db.session.flush()
    tx_xlc = models.PolicyRewriteLifecycleTransaction(
        quote_id=q_old.id,
        cancellation_id=cancel.id,
        transaction_type="XLC",
        effective_date=today - timedelta(days=35),
        premium=None,
        status="pending",
        agreement_snapshot=fx["basis"],
    )
    # Confirmed transaction -> excluded
    tx_done = models.PolicyRewriteTransaction(
        quote_id=q_confirmed.id,
        transaction_type="NBS",
        effective_date=today - timedelta(days=40),
        premium=Decimal("1200.00"),
        statement_month="2026-10",
        status="confirmed",
        gross_commission=Decimal("144.00"),
        brokerage_amount=Decimal("14.40"),
        branch_amount=Decimal("43.20"),
        agent_amount=Decimal("86.40"),
        agreement_snapshot=fx["basis"],
    )
    db.session.add_all([tx_old, tx_recent, tx_xlc, tx_done])
    db.session.commit()

    tx_old_id, tx_recent_id, tx_xlc_id, tx_done_id, change_id = (
        tx_old.id, tx_recent.id, tx_xlc.id, tx_done.id, change.id,
    )
    resp = asgi_client.get("/api/policy-rewrite/work-queue?kind=pending_financial", headers=auth_headers)
    assert resp.status_code == 200, resp.json()
    data = resp.json()["data"]
    assert data["counts"]["by_kind"]["pending_financial"] == 3
    by_id = {row["id"]: row for row in data["items"]}
    assert by_id[f"pending_financial:primary:{tx_old_id}"]["urgency"] == "overdue"
    assert by_id[f"pending_financial:primary:{tx_recent_id}"]["urgency"] == "due_soon"
    assert by_id[f"pending_financial:primary:{tx_recent_id}"]["meta"]["change_id"] == change_id
    assert by_id[f"pending_financial:lifecycle:{tx_xlc_id}"]["urgency"] == "overdue"
    assert f"pending_financial:primary:{tx_done_id}" not in by_id


def test_work_queue_renewals_20_day_window_and_exclusions(asgi_client, db, auth_headers, test_user):
    fx = _work_queue_fixture(db, test_user)
    today = date.today()
    q_urgent = fx["make_quote"](number="WQ-REN-5", expiry=today + timedelta(days=5), renewal_status="pending")
    q_contacted = fx["make_quote"](number="WQ-REN-6", expiry=today + timedelta(days=6), renewal_status="contacted")
    q_edge = fx["make_quote"](number="WQ-REN-20", expiry=today + timedelta(days=20), renewal_status="pending")
    fx["make_quote"](number="WQ-REN-21", expiry=today + timedelta(days=21), renewal_status="pending")
    fx["make_quote"](number="WQ-REN-LOST", expiry=today + timedelta(days=10), renewal_status="lost")
    fx["make_quote"](number="WQ-REN-NRW", expiry=today + timedelta(days=10), renewal_status="non_renewed")
    q_renewed_parent = fx["make_quote"](number="WQ-REN-DONE", expiry=today + timedelta(days=10), renewal_status="pending")
    fx["make_quote"](
        number="WQ-REN-DONE-R",
        start=today + timedelta(days=10),
        expiry=today + timedelta(days=375),
        renewal_of=q_renewed_parent,
    )
    db.session.commit()

    q_urgent_id, q_contacted_id, q_edge_id = q_urgent.id, q_contacted.id, q_edge.id
    resp = asgi_client.get("/api/policy-rewrite/work-queue?kind=renewal", headers=auth_headers)
    assert resp.status_code == 200, resp.json()
    items = resp.json()["data"]["items"]
    ids = {row["quote_id"] for row in items}
    assert ids == {q_urgent_id, q_contacted_id, q_edge_id}
    by_quote = {row["quote_id"]: row for row in items}
    assert by_quote[q_urgent_id]["urgency"] == "overdue"
    assert by_quote[q_contacted_id]["urgency"] == "due_soon"
    assert by_quote[q_edge_id]["urgency"] == "due_soon"


def test_work_queue_scoping_xdates_activities_and_limit_preserves_counts(
    asgi_client, db, auth_headers, test_user, make_user,
):
    fx = _work_queue_fixture(db, test_user)
    today = date.today()
    other_user = make_user(
        email="other-wq-user@example.com",
        branch_id=test_user.branch_id,
        brokerage_id=test_user.brokerage_id,
    )

    other_account = make_account(
        db,
        brokerage_id=fx["brokerage"].id,
        branch_id=fx["branch"].id,
        writing_user_id=other_user.id,
        name="Other WQ Account",
    )
    other_prospect = make_account(
        db,
        brokerage_id=fx["brokerage"].id,
        branch_id=fx["branch"].id,
        writing_user_id=other_user.id,
        is_prospect=True,
        lifecycle_status="new",
        name="Other WQ Prospect",
    )

    # Own renewal (10d) + other user's renewal (10d)
    own_ren = fx["make_quote"](number="WQ-OWN-REN", expiry=today + timedelta(days=10))
    fx["make_quote"](
        acct=other_account,
        number="WQ-OTHER-REN",
        expiry=today + timedelta(days=10),
        writer_id=other_user.id,
    )

    # Own X-Date (overdue 2d) + other user's X-Date + won prospect X-Date
    own_xdate = fx["make_quote"](
        acct=fx["prospect"],
        status="quote",
        start=today - timedelta(days=2),
        expiry=today + timedelta(days=363),
    )
    fx["make_quote"](
        acct=other_prospect,
        status="quote",
        start=today + timedelta(days=5),
        expiry=today + timedelta(days=370),
        writer_id=other_user.id,
    )
    won_prospect = make_account(
        db,
        brokerage_id=fx["brokerage"].id,
        branch_id=fx["branch"].id,
        writing_user_id=test_user.id,
        is_prospect=True,
        lifecycle_status="won",
    )
    fx["make_quote"](
        acct=won_prospect,
        status="quote",
        start=today + timedelta(days=5),
        expiry=today + timedelta(days=370),
    )

    # Own open activities (overdue + unscheduled) + closed + other user's
    act_overdue = models.ClientActivity(
        client_customer_code=fx["account"].customer_code,
        activity_type="manual",
        title="Call client back",
        status="open",
        priority="high",
        follow_up_date=today - timedelta(days=1),
        created_by_user_id=test_user.id,
    )
    act_unscheduled = models.ClientActivity(
        client_customer_code=fx["account"].customer_code,
        activity_type="manual",
        title="Review endorsements",
        status="open",
        priority="low",
        follow_up_date=None,
        created_by_user_id=test_user.id,
    )
    act_closed = models.ClientActivity(
        client_customer_code=fx["account"].customer_code,
        activity_type="manual",
        title="Already finished",
        status="closed",
        priority="medium",
        follow_up_date=today - timedelta(days=3),
        created_by_user_id=test_user.id,
    )
    act_other = models.ClientActivity(
        client_customer_code=fx["account"].customer_code,
        activity_type="manual",
        title="Someone else's task",
        status="open",
        priority="medium",
        follow_up_date=today - timedelta(days=1),
        created_by_user_id=other_user.id,
    )
    db.session.add_all([act_overdue, act_unscheduled, act_closed, act_other])
    db.session.commit()

    own_xdate_id, act_overdue_id, own_ren_id, act_unscheduled_id = (
        own_xdate.id, act_overdue.id, own_ren.id, act_unscheduled.id,
    )
    resp = asgi_client.get("/api/policy-rewrite/work-queue?limit=2", headers=auth_headers)
    assert resp.status_code == 200, resp.json()
    data = resp.json()["data"]
    assert data["counts"]["total"] == 4
    assert data["counts"]["by_kind"] == {
        "pending_financial": 0,
        "activity": 2,
        "renewal": 1,
        "x_date": 1,
    }
    assert data["counts"]["overdue"] == 2
    assert len(data["items"]) == 2
    # Overdue items sort first (x_date at -2d before activity at -1d)
    assert [row["id"] for row in data["items"]] == [
        f"x_date:{own_xdate_id}",
        f"activity:{act_overdue_id}",
    ]

    # Full list contains own renewal and unscheduled activity last
    full = asgi_client.get("/api/policy-rewrite/work-queue", headers=auth_headers).json()["data"]
    assert [row["id"] for row in full["items"]] == [
        f"x_date:{own_xdate_id}",
        f"activity:{act_overdue_id}",
        f"renewal:{own_ren_id}",
        f"activity:{act_unscheduled_id}",
    ]


def test_work_queue_excludes_legacy_migration_unrecorded_openings_and_stubs(
    asgi_client, db, auth_headers, test_user,
):
    fx = _work_queue_fixture(db, test_user)
    today = date.today()

    # Historical stub with unrecorded RWL opening -> excluded
    q_stub = fx["make_quote"](
        number="WQ-MIG-STUB",
        start=today - timedelta(days=700),
        expiry=today - timedelta(days=335),
        import_source="legacy_import",
        opening_premium_unrecorded=True,
        is_historical_stub=True,
    )
    tx_stub_rwl = models.PolicyRewriteTransaction(
        quote_id=q_stub.id,
        transaction_type="RWL",
        effective_date=today - timedelta(days=700),
        premium=Decimal("0.00"),
        status="pending",
        agreement_snapshot=fx["basis"],
    )

    # Non-stub legacy import with unrecorded opening RWL -> opening excluded,
    # but a real pending PCH on that same policy is still surfaced.
    q_imported = fx["make_quote"](
        number="WQ-MIG-OPEN",
        start=today - timedelta(days=200),
        expiry=today + timedelta(days=165),
        import_source="legacy_import",
        opening_premium_unrecorded=True,
        is_historical_stub=False,
    )
    tx_imported_rwl = models.PolicyRewriteTransaction(
        quote_id=q_imported.id,
        transaction_type="RWL",
        effective_date=today - timedelta(days=200),
        premium=Decimal("0.00"),
        status="pending",
        agreement_snapshot=fx["basis"],
    )
    change = models.PolicyRewriteChange(
        quote_id=q_imported.id,
        status="issued",
        effective_at=datetime.now(timezone.utc) - timedelta(days=10),
        premium=None,
        contract_snapshot={},
        created_by_user_id=test_user.id,
        issued_at=datetime.now(timezone.utc),
    )
    db.session.add(change)
    db.session.flush()
    tx_real_pch = models.PolicyRewriteTransaction(
        quote_id=q_imported.id,
        change_id=change.id,
        transaction_type="PCH",
        effective_date=today - timedelta(days=10),
        premium=None,
        status="pending",
        agreement_snapshot=fx["basis"],
    )
    db.session.add_all([tx_stub_rwl, tx_imported_rwl, tx_real_pch])
    db.session.commit()

    tx_real_pch_id = tx_real_pch.id
    resp = asgi_client.get("/api/policy-rewrite/work-queue?kind=pending_financial", headers=auth_headers)
    assert resp.status_code == 200, resp.json()
    data = resp.json()["data"]
    assert data["counts"]["by_kind"]["pending_financial"] == 1
    assert [row["id"] for row in data["items"]] == [f"pending_financial:primary:{tx_real_pch_id}"]


def test_x_date_next_year_defers_follow_up_keeps_quote_and_clears_queues(
    asgi_client, db, auth_headers, test_user,
):
    fx = _work_queue_fixture(db, test_user)
    today = date.today()
    original_start = today + timedelta(days=5)
    quote = fx["make_quote"](
        acct=fx["prospect"],
        status="quote",
        start=original_start,
        expiry=original_start + timedelta(days=365),
    )
    db.session.commit()

    # Present before action
    before_wq = asgi_client.get(
        "/api/policy-rewrite/work-queue?kind=x_date", headers=auth_headers
    ).json()["data"]
    assert [row["quote_id"] for row in before_wq["items"]] == [quote.id]
    before_xd = asgi_client.get("/api/prospects/x-dates?days=45", headers=auth_headers).json()["data"]
    assert [row["id"] for row in before_xd] == [quote.id]

    # Defer +1 year
    initial_version = quote.version
    action_resp = asgi_client.post(
        f"/api/prospects/x-dates/{quote.id}/action",
        json={"action": "next_year", "version": initial_version},
        headers=auth_headers,
    )
    assert action_resp.status_code == 200, action_resp.text
    body = action_resp.json()["data"]
    assert body["action"] == "next_year"
    assert body["version"] > initial_version

    db.session.expire_all()
    reloaded = db.session.get(models.PolicyRewriteQuote, quote.id)
    reloaded_prospect = db.session.get(models.Account, fx["prospect"].customer_code)
    assert reloaded.status == "quote"
    assert reloaded.start_date == original_start
    assert reloaded.x_date_follow_up_date is not None
    assert reloaded.x_date_follow_up_date.year == original_start.year + 1
    assert reloaded_prospect.follow_up_date == reloaded.x_date_follow_up_date

    # Cleared from this year's queues
    after_wq = asgi_client.get(
        "/api/policy-rewrite/work-queue?kind=x_date", headers=auth_headers
    ).json()["data"]
    assert after_wq["items"] == []
    after_xd = asgi_client.get("/api/prospects/x-dates?days=45", headers=auth_headers).json()["data"]
    assert after_xd == []

    # Stale version returns 409
    stale = asgi_client.post(
        f"/api/prospects/x-dates/{quote.id}/action",
        json={"action": "ignore", "version": 1},
        headers=auth_headers,
    )
    assert stale.status_code == 409


def test_x_date_ignore_dismisses_reminder_while_retaining_quote(
    asgi_client, db, auth_headers, test_user,
):
    fx = _work_queue_fixture(db, test_user)
    today = date.today()
    original_start = today + timedelta(days=3)
    quote = fx["make_quote"](
        acct=fx["prospect"],
        status="quote",
        start=original_start,
        expiry=original_start + timedelta(days=365),
    )
    db.session.commit()

    resp = asgi_client.post(
        f"/api/prospects/x-dates/{quote.id}/action",
        json={"action": "ignore", "version": quote.version},
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["x_date_dismissed_at"] is not None

    db.session.expire_all()
    reloaded = db.session.get(models.PolicyRewriteQuote, quote.id)
    assert reloaded.status == "quote"
    assert reloaded.start_date == original_start
    assert reloaded.x_date_dismissed_at is not None

    # Excluded from both X-dates and Work Queue
    assert (
        asgi_client.get("/api/policy-rewrite/work-queue?kind=x_date", headers=auth_headers).json()[
            "data"
        ]["items"]
        == []
    )
    assert asgi_client.get("/api/prospects/x-dates?days=45", headers=auth_headers).json()["data"] == []


def test_x_date_action_rejects_issued_or_invalid_action(
    asgi_client, db, auth_headers, test_user,
):
    fx = _work_queue_fixture(db, test_user)
    today = date.today()
    issued = fx["make_quote"](
        acct=fx["prospect"],
        status="issued",
        number="WQ-ISSUED-XD",
        start=today + timedelta(days=5),
        expiry=today + timedelta(days=370),
    )
    db.session.commit()

    bad_action = asgi_client.post(
        f"/api/prospects/x-dates/{issued.id}/action",
        json={"action": "snooze", "version": issued.version},
        headers=auth_headers,
    )
    assert bad_action.status_code == 422

    not_draft = asgi_client.post(
        f"/api/prospects/x-dates/{issued.id}/action",
        json={"action": "ignore", "version": issued.version},
        headers=auth_headers,
    )
    assert not_draft.status_code == 409


def test_dashboard_summary_endpoint_consolidates_user_scoped_rewrite_data(
    asgi_client, db, auth_headers, test_user, make_user,
):
    unauth = asgi_client.get("/api/policy-rewrite/analytics/dashboard/summary")
    assert unauth.status_code == 401

    fx = _work_queue_fixture(db, test_user)
    today = date.today()
    other_user = make_user(
        email="other-desk@example.com",
        branch_id=test_user.branch_id,
        brokerage_id=test_user.brokerage_id,
    )

    # Own active policy expiring in 10 days + confirmed opening tx this month
    q_own = fx["make_quote"](number="DESK-OWN-1", expiry=today + timedelta(days=10))
    tx_own = models.PolicyRewriteTransaction(
        quote_id=q_own.id,
        transaction_type="NBS",
        effective_date=today,
        premium=Decimal("1200.00"),
        statement_month=f"{today.year}-{today.month:02d}",
        status="confirmed",
        gross_commission=Decimal("144.00"),
        brokerage_amount=Decimal("14.40"),
        branch_amount=Decimal("43.20"),
        agent_amount=Decimal("86.40"),
        agreement_snapshot=fx["basis"],
    )
    # Prior statement month unreconciled confirmed tx -> appears in Commission Watch
    prev_month_date = today.replace(day=1) - timedelta(days=1)
    prev_stmt = f"{prev_month_date.year}-{prev_month_date.month:02d}"
    q_prior = fx["make_quote"](number="DESK-PRIOR-1", start=prev_month_date, expiry=today + timedelta(days=300))
    tx_unreconciled = models.PolicyRewriteTransaction(
        quote_id=q_prior.id,
        transaction_type="NBS",
        effective_date=prev_month_date,
        premium=Decimal("1000.00"),
        statement_month=prev_stmt,
        status="confirmed",
        reconciled=False,
        gross_commission=Decimal("120.00"),
        brokerage_amount=Decimal("12.00"),
        branch_amount=Decimal("36.00"),
        agent_amount=Decimal("72.00"),
        agreement_snapshot=fx["basis"],
    )
    # Open draft quote + draft policy change -> appears in Work in Progress
    q_draft = fx["make_quote"](
        acct=fx["prospect"],
        status="quote",
        start=today + timedelta(days=20),
        expiry=today + timedelta(days=385),
    )
    draft_change = models.PolicyRewriteChange(
        quote_id=q_own.id,
        status="draft",
        effective_at=datetime.now(timezone.utc),
        premium=None,
        contract_snapshot={},
        created_by_user_id=test_user.id,
    )
    # Other user's policy should not leak into counts or breakdown
    other_desk_account = make_account(
        db,
        brokerage_id=fx["brokerage"].id,
        branch_id=fx["branch"].id,
        writing_user_id=other_user.id,
        name="Other Desk Account",
    )
    fx["make_quote"](
        acct=other_desk_account,
        number="DESK-OTHER-1",
        expiry=today + timedelta(days=10),
        writer_id=other_user.id,
    )
    # Standalone task due today
    task = models.ClientActivity(
        client_customer_code=None,
        activity_type="manual",
        title="Morning desk review",
        status="open",
        priority="medium",
        follow_up_date=today,
        created_by_user_id=test_user.id,
    )
    db.session.add_all([tx_own, tx_unreconciled, draft_change, task])
    db.session.commit()

    resp = asgi_client.get("/api/policy-rewrite/analytics/dashboard/summary", headers=auth_headers)
    assert resp.status_code == 200, resp.json()
    data = resp.json()["data"]

    assert data["kpis"]["active_policies"] == 2
    assert data["kpis"]["renewals_20d"] == 1
    assert data["kpis"]["open_activities"] == 1
    assert data["earnings"]["current_month"]["new_business_commission"] == 86.4
    assert len(data["earnings"]["trend"]) == 6
    assert data["renewal_pulse"]["next_month"]["month"]
    assert "retention_90d" in data["renewal_pulse"]
    assert data["work_in_progress"]["total_quotes"] == 1
    assert data["work_in_progress"]["quotes"][0]["id"] == q_draft.id
    assert data["work_in_progress"]["total_draft_changes"] == 1
    assert data["work_in_progress"]["draft_changes"][0]["id"] == draft_change.id
    assert data["commission_watch"]["latest_unreconciled_count"] == 1
    assert data["commission_watch"]["latest_unreconciled_commission"] == 72.0
    assert any(row["quote_id"] == q_own.id for row in data["recent_activity"])
    assert data["cross_sell"]["total_count"] == 1
    assert data["cross_sell"]["items"][0]["missing_line"] == "Home"
    assert any(item["meta"].get("activity_id") == task.id for item in data["work_queue"]["items"])

    # Verify the 7 shortlisted dashboard card payloads
    assert data["book_snapshot"]["active_policies"] == 2
    assert data["book_snapshot"]["active_clients"] >= 1
    assert len(data["top_accounts"]["all"]) == 1
    assert data["bundling_health"]["total_personal_clients"] == 1
    assert data["bundling_health"]["auto_only_count"] == 1
    assert len(data["renewal_wave"]["months"]) == 4
    assert data["renewal_wave"]["total_count"] >= 1
    assert data["book_growth"]["d30"]["nbs_count"] >= 1
    assert data["prospect_pipeline"]["total_active"] >= 1
    assert data["book_hygiene"]["unreconciled_prior_count"] == 1


def test_cross_sell_opportunities_exclude_commercial_accounts_and_commercial_lines(
    asgi_client, db, auth_headers, test_user,
):
    fx = _work_queue_fixture(db, test_user)
    today = date.today()
    brokerage = db.session.get(models.Brokerage, test_user.brokerage_id)
    branch = db.session.get(models.Branch, test_user.branch_id)

    # 1. Personal client with Personal Auto -> included (Pitch Home)
    fx["make_quote"](number="PERS-AUTO-1", expiry=today + timedelta(days=30))

    # 2. Commercial account with an auto policy -> excluded
    commercial_acct = make_account(
        db,
        brokerage_id=brokerage.id,
        branch_id=branch.id,
        writing_user_id=test_user.id,
        customer_type="commercial",
        name="Acme Contracting Ltd.",
    )
    fx["make_quote"](
        acct=commercial_acct,
        number="COMM-ACCT-AUTO-1",
        expiry=today + timedelta(days=15),
    )

    # 3. Personal account holding a Commercial Auto LOB -> excluded
    comm_auto_lob = models.LineOfBusiness(
        name="Commercial Auto",
        business_segment="commercial",
        coverage_type="auto",
    )
    personal_comm_lob_acct = make_account(
        db,
        brokerage_id=brokerage.id,
        branch_id=branch.id,
        writing_user_id=test_user.id,
        customer_type="personal",
        name="Personal With Comm Auto",
    )
    db.session.add(comm_auto_lob)
    db.session.flush()
    comm_quote = fx["make_quote"](
        acct=personal_comm_lob_acct,
        number="COMM-LOB-AUTO-1",
        expiry=today + timedelta(days=12),
    )
    comm_quote.line_of_business_id = comm_auto_lob.id
    db.session.commit()

    resp = asgi_client.get("/api/policy-rewrite/analytics/dashboard/summary", headers=auth_headers)
    assert resp.status_code == 200, resp.json()
    cross_sell = resp.json()["data"]["cross_sell"]
    codes = [item["customer_code"] for item in cross_sell["items"]]
    assert cross_sell["total_count"] == 1
    assert codes == [fx["account"].customer_code]
    assert commercial_acct.customer_code not in codes
    assert personal_comm_lob_acct.customer_code not in codes




