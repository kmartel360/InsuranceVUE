from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import models
from sqlalchemy import null
from tests.factories import make_account


def _pipeline_fixture(db, test_user, *, expiry=None):
    brokerage = db.session.get(models.Brokerage, test_user.brokerage_id)
    branch = db.session.get(models.Branch, test_user.branch_id)
    account = make_account(
        db,
        brokerage_id=brokerage.id,
        branch_id=branch.id,
        writing_user_id=test_user.id,
    )
    company = models.InsuranceCompany(name="Rewrite renewal pipeline insurer")
    lob = models.LineOfBusiness(
        name="Rewrite renewal pipeline auto",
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

    def create_quote(*, number, quote_expiry, renewal_of=None, renewal_status="pending", writer_id=None, acct=None):
        target_account = acct or account
        quote = models.PolicyRewriteQuote(
            client_customer_code=target_account.customer_code,
            status="issued",
            renewal_status=renewal_status,
            renewal_of_id=renewal_of.id if renewal_of else None,
            insurer_issued_at=datetime.now(timezone.utc) if renewal_of else None,
            renewal_source_snapshot={} if renewal_of else null(),
            policy_number=number,
            insurance_company_id=company.id,
            line_of_business_id=lob.id,
            commission_agreement_id=agreements[0].id,
            brokerage_branch_agreement_id=agreements[1].id,
            user_commission_agreement_id=agreements[2].id,
            brokerage_id=brokerage.id,
            branch_id=branch.id,
            writing_user_id=writer_id or test_user.id,
            start_date=date.today() - timedelta(days=355),
            expiry_date=quote_expiry,
            premium=Decimal("1000.00"),
            named_insureds=[],
            contract_data={},
            policy_information={},
            commission_basis=basis,
            issued_at=datetime.now(timezone.utc),
        )
        db.session.add(quote)
        db.session.flush()
        return quote

    expiring = create_quote(
        number="RW-PIPE-100",
        quote_expiry=expiry or date.today() + timedelta(days=10),
    )
    db.session.commit()
    return account, expiring, create_quote


def test_rewrite_renewal_pipeline_is_writer_scoped_and_uses_saved_commission_basis(
    compat_asgi_client, db, auth_headers, test_user, make_user,
):
    account, expiring, create_quote = _pipeline_fixture(db, test_user)
    other_user = make_user(
        email="other-rewrite-agent@example.com",
        branch_id=test_user.branch_id,
        brokerage_id=test_user.brokerage_id,
    )
    other_account = make_account(
        db,
        brokerage_id=test_user.brokerage_id,
        branch_id=test_user.branch_id,
        writing_user_id=other_user.id,
        name="Other Agent Account",
    )
    create_quote(
        number="RW-PIPE-OTHER",
        quote_expiry=date.today() + timedelta(days=11),
        writer_id=other_user.id,
        acct=other_account,
    )
    renewed = create_quote(
        number="RW-PIPE-RENEWED",
        quote_expiry=date.today() + timedelta(days=12),
    )
    successor = create_quote(
        number="RW-PIPE-RENEWED-R",
        quote_expiry=date.today() + timedelta(days=40),
        renewal_of=renewed,
    )
    successor.renewal_source_snapshot = {"source": "issued"}
    db.session.commit()

    response = compat_asgi_client.get("/api/policy-rewrite/renewals?window=30", headers=auth_headers)

    assert response.status_code == 200, response.json
    terms = response.json["data"]["terms"]
    assert [row["id"] for row in terms] == [expiring.id]
    assert terms[0]["customer_code"] == account.customer_code
    assert terms[0]["premium"] == 1000
    assert terms[0]["at_risk_commission"] == 72


def test_rewrite_renewal_pipeline_excludes_active_cancellations(
    compat_asgi_client, db, auth_headers, test_user,
):
    _, expiring, _ = _pipeline_fixture(db, test_user)
    db.session.add(models.PolicyRewriteCancellation(
        quote_id=expiring.id,
        effective_at=datetime.now(timezone.utc),
        cancellation_type="ordinary",
        bound_at=datetime.now(timezone.utc),
        contract_snapshot={},
        affected_change_ids=[],
        invalidated_draft_ids=[],
    ))
    db.session.commit()

    response = compat_asgi_client.get("/api/policy-rewrite/renewals?window=30", headers=auth_headers)

    assert response.status_code == 200, response.json
    assert response.json["data"]["terms"] == []


def test_rewrite_renewal_pipeline_status_is_versioned_and_does_not_change_coverage(
    compat_asgi_client, db, auth_headers, test_user,
):
    _, quote, _ = _pipeline_fixture(db, test_user)
    initial_version = quote.version

    response = compat_asgi_client.patch(
        f"/api/policy-rewrite/renewals/{quote.id}/status",
        json={"version": initial_version, "renewal_status": "non_renewed"},
        headers=auth_headers,
    )

    assert response.status_code == 200, response.json
    assert response.json["data"]["renewal_status"] == "non_renewed"
    assert response.json["data"]["version"] == initial_version + 1
    db.session.refresh(quote)
    assert quote.status == "issued"
    assert quote.renewal_status == "non_renewed"
    assert models.PolicyRewriteLifecycleTransaction.query.filter_by(quote_id=quote.id).count() == 0

    stale = compat_asgi_client.patch(
        f"/api/policy-rewrite/renewals/{quote.id}/status",
        json={"version": initial_version, "renewal_status": "contacted"},
        headers=auth_headers,
    )
    assert stale.status_code == 409
    assert stale.json["error"] == "Version conflict"


def test_rewrite_renewal_pipeline_validates_filters_and_requires_auth(compat_asgi_client, db, auth_headers):
    invalid = compat_asgi_client.get(
        "/api/policy-rewrite/renewals?month=2026-13",
        headers=auth_headers,
    )
    assert invalid.status_code == 422

    unauthenticated = compat_asgi_client.get("/api/policy-rewrite/renewals?window=30")
    assert unauthenticated.status_code == 401
