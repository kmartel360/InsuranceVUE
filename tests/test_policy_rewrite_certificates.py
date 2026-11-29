"""End-to-end tests for per-policy COI tracking, renewal batch reissue, email delivery, and cancellation alerts."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

import sqlalchemy as sa

import models
from tests.auth_support import established_session_headers
from tests.factories import make_account, make_branch, make_rewrite_quote


def _seed_commercial_policy_with_holder(db, make_user):
    branch = make_branch(db, name="COI Test Branch")
    writer = make_user(
        email="coi-writer@example.test",
        branch_id=branch.id,
        brokerage_id=branch.brokerage_id,
        is_admin=True,
    )
    account = make_account(
        db,
        branch_id=branch.id,
        brokerage_id=branch.brokerage_id,
        writing_user_id=writer.id,
        name="Apex Electrical Contracting Inc.",
        customer_type="commercial",
        city="Milton",
        province="ON",
    )

    category = models.DocumentCategory(
        name="CERTIFICATE",
        description="Certificates of Insurance",
        category_type="client_document",
        is_active=True,
        sort_order=10,
    )
    db.session.add(category)

    lob = models.LineOfBusiness(
        name="Commercial General Liability",
        business_segment="commercial",
        coverage_type="commercial",
        is_active=True,
    )
    company = models.InsuranceCompany(name="Aviva Insurance Company of Canada")
    holder_a = models.AdditionalInterest(
        name="Town of Milton",
        address1="150 Mary Street",
        city="Milton",
        province="ON",
        postal_code="L9T 6Z5",
    )
    holder_b = models.AdditionalInterest(
        name="Maple Leaf General Contractors Ltd.",
        address1="200 Main Street",
        city="Oakville",
        province="ON",
        postal_code="L6J 1H4",
    )
    db.session.add_all([lob, company, holder_a, holder_b])
    db.session.flush()

    commercial_contract = {
        "commercial_schema_version": 1,
        "locations": [],
        "liability": {
            "description_of_operations": "Commercial electrical contracting",
            "options": {"occurrence": True},
            "coverages": {
                "each_occurrence": {"included": True, "limit": 2000000, "deductible": 1000},
                "general_aggregate": {"included": True, "limit": 5000000},
            },
        },
    }

    quote = make_rewrite_quote(
        db,
        account,
        writer,
        status="issued",
        policy_number="CGL-2026-001",
        line_of_business_id=lob.id,
        insurance_company_id=company.id,
        start_date=date(2026, 1, 1),
        expiry_date=date(2027, 1, 1),
        premium=Decimal("3200.00"),
        contract_data=commercial_contract,
        commission_basis={
            "company": {"name": company.name, "rate": "0.15"},
            "line_of_business": {"name": lob.name},
            "brokerage": {"percentage": "10"},
            "branch": {"percentage": "30"},
            "agent": {"percentage": "60"},
        },
        issued_at=datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc).replace(tzinfo=None),
    )

    # Issued revision snapshot + opening NBS transaction so COI generation & cancellation work.
    issue_snapshot = {
        "policy_number": quote.policy_number,
        "start_date": quote.start_date.isoformat(),
        "expiry_date": quote.expiry_date.isoformat(),
        "premium": str(quote.premium),
        "named_insureds": [
            {
                "company_name": account.name,
                "address1": "100 Industrial Way",
                "city": "Milton",
                "province": "ON",
                "postal_code": "L9T 1A1",
            }
        ],
        "contract_data": commercial_contract,
        "policy_information": {},
        "commission_basis": quote.commission_basis,
    }
    db.session.add(
        models.PolicyRewriteRevision(
            quote_id=quote.id,
            quote_version=quote.version,
            revision_type="issue",
            contract_snapshot=issue_snapshot,
            created_by_user_id=writer.id,
        )
    )
    db.session.add(
        models.PolicyRewriteTransaction(
            quote_id=quote.id,
            transaction_type="NBS",
            effective_date=date(2026, 1, 1),
            premium=Decimal("3200.00"),
            status="pending",
            agreement_snapshot=quote.commission_basis,
        )
    )
    db.session.commit()

    headers = established_session_headers(writer)
    return account, quote, writer, holder_a, holder_b, headers


def test_coi_tracking_reissue_renewal_carryover_and_delivery(
    compat_asgi_client, db, make_user
):
    account, quote, writer, holder_a, holder_b, headers = _seed_commercial_policy_with_holder(
        db, make_user
    )
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes/{quote.id}"

    # 1. Generate two Commercial Liability COIs -> automatically tracked.
    resp_a = compat_asgi_client.post(
        f"{base}/commercial-liability-certificate",
        headers=headers,
        json={
            "certificate_holder_id": holder_a.id,
            "additional_insured_same_as_holder": True,
            "description_line1": "Municipal Streetlight Upgrade Contract #44",
            "cancellation_notice_days": "30",
            "delivery_email": "risk@milton.ca",
            "saved_quote": True,
            "version": quote.version,
        },
    )
    assert resp_a.status_code == 201, resp_a.get_json()
    cert_a = resp_a.get_json()["data"]["certificate"]
    assert cert_a["status"] == "active"
    assert cert_a["certificate_holder"]["name"] == "Town of Milton"
    assert cert_a["additional_insured_same_as_holder"] is True
    assert cert_a["cancellation_notice_days"] == "30"
    assert cert_a["delivery_email"] == "risk@milton.ca"
    assert cert_a["document_id"] is not None

    resp_b = compat_asgi_client.post(
        f"{base}/commercial-liability-certificate",
        headers=headers,
        json={
            "certificate_holder_id": holder_b.id,
            "description_line1": "Oakville Plaza Fit-Out",
            "cancellation_notice_days": "15",
            "delivery_email": "coi@mapleleafgc.ca",
            "saved_quote": True,
            "version": quote.version,
        },
    )
    assert resp_b.status_code == 201
    cert_b = resp_b.get_json()["data"]["certificate"]

    # 2. List quote COIs + single-account COIs.
    list_resp = compat_asgi_client.get(f"{base}/certificates", headers=headers)
    assert list_resp.status_code == 200
    listed = list_resp.get_json()["data"]["certificates"]
    assert len(listed) == 2

    acct_list = compat_asgi_client.get(
        f"/api/accounts/{account.customer_code}/policy-rewrite/certificates",
        headers=headers,
    )
    assert acct_list.status_code == 200
    assert len(acct_list.get_json()["data"]) == 2

    # 3. Mark cert_b inactive (job complete) so it won't carry over on renewal.
    patch_resp = compat_asgi_client.patch(
        f"{base}/certificates/{cert_b['id']}",
        headers=headers,
        json={"status": "inactive", "notes": "Project completed"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.get_json()["data"]["status"] == "inactive"

    # 4. Deliver cert_a via Outlook .eml draft -> returns .eml attachment & logs sent_at + activity.
    eml_resp = compat_asgi_client.post(
        f"{base}/certificates/{cert_a['id']}/deliver",
        headers=headers,
        json={
            "method": "outlook_eml",
            "to_email": "risk@milton.ca",
            "subject": "COI — Town of Milton",
            "body": "Attached is your updated COI.",
        },
    )
    assert eml_resp.status_code == 200
    assert "message/rfc822" in eml_resp.headers.get("content-type", "")
    assert b"X-Unsent: 1" in eml_resp.data

    refreshed_a = db.session.get(models.PolicyRewriteCertificate, cert_a["id"])
    assert refreshed_a is not None
    assert refreshed_a.sent_at is not None
    assert refreshed_a.delivery_method == "outlook_eml"
    email_logs = db.session.execute(
        sa.select(models.EmailLog).where(
            models.EmailLog.customer_code == account.customer_code
        )
    ).scalars().all()
    assert len(email_logs) == 1

    # 5. Create a renewal term (renewal_of_id = quote.id) and verify carryover checklist & batch reissue.
    renewal = make_rewrite_quote(
        db,
        account,
        writer,
        status="issued",
        renewal_of_id=quote.id,
        renewal_source_snapshot={"policy_number": quote.policy_number},
        policy_number="CGL-2027-001",
        line_of_business_id=quote.line_of_business_id,
        insurance_company_id=quote.insurance_company_id,
        start_date=date(2027, 1, 1),
        expiry_date=date(2028, 1, 1),
        premium=Decimal("3350.00"),
        contract_data=quote.contract_data,
        commission_basis=quote.commission_basis,
        issued_at=datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc).replace(tzinfo=None),
    )
    db.session.add(
        models.PolicyRewriteRevision(
            quote_id=renewal.id,
            quote_version=renewal.version,
            revision_type="issue",
            contract_snapshot={
                "policy_number": renewal.policy_number,
                "start_date": renewal.start_date.isoformat(),
                "expiry_date": renewal.expiry_date.isoformat(),
                "premium": str(renewal.premium),
                "named_insureds": [
                    {
                        "company_name": account.name,
                        "address1": "100 Industrial Way",
                        "city": "Milton",
                        "province": "ON",
                        "postal_code": "L9T 1A1",
                    }
                ],
                "contract_data": renewal.contract_data,
                "policy_information": {},
                "commission_basis": renewal.commission_basis,
            },
            created_by_user_id=writer.id,
        )
    )
    db.session.commit()
    renewal_base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes/{renewal.id}"

    # Only active prior COI (cert_a) appears in prior_term_certificates; inactive cert_b is excluded!
    renewal_list = compat_asgi_client.get(f"{renewal_base}/certificates", headers=headers)
    assert renewal_list.status_code == 200
    prior = renewal_list.get_json()["data"]["prior_term_certificates"]
    assert len(prior) == 1
    assert prior[0]["id"] == cert_a["id"]

    # Batch reissue cert_a onto the renewal term -> creates new active COI and supersedes cert_a!
    batch_resp = compat_asgi_client.post(
        f"{renewal_base}/certificates/batch-reissue",
        headers=headers,
        json={
            "saved_quote": True,
            "version": renewal.version,
            "items": [
                {
                    "source_certificate_id": cert_a["id"],
                    "description_line1": "2027 Municipal Streetlight Maintenance",
                    "delivery_email": "risk@milton.ca",
                    "supersede_previous": True,
                }
            ],
        },
    )
    assert batch_resp.status_code == 201, batch_resp.get_json()
    batch_data = batch_resp.get_json()["data"]
    assert batch_data["count"] == 1
    reissued = batch_data["created"][0]["certificate"]
    assert reissued["quote_id"] == renewal.id
    assert reissued["reissued_from_id"] == cert_a["id"]
    assert reissued["status"] == "active"
    assert reissued["description_line1"] == "2027 Municipal Streetlight Maintenance"

    old_a = db.session.get(models.PolicyRewriteCertificate, cert_a["id"])
    assert old_a is not None
    assert old_a.status == "superseded"
    assert old_a.superseded_by_id == reissued["id"]

    # Superseded certificate cannot be manually reactivated (409).
    reactivate_superseded = compat_asgi_client.patch(
        f"{base}/certificates/{cert_a['id']}",
        headers=headers,
        json={"status": "active"},
    )
    assert reactivate_superseded.status_code == 409


def test_cancellation_preview_lists_active_cois_and_cancel_syncs_status(
    compat_asgi_client, db, make_user
):
    account, quote, _writer, holder_a, _holder_b, headers = _seed_commercial_policy_with_holder(
        db, make_user
    )
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes/{quote.id}"

    gen_resp = compat_asgi_client.post(
        f"{base}/commercial-liability-certificate",
        headers=headers,
        json={
            "certificate_holder_id": holder_a.id,
            "cancellation_notice_days": "30",
            "delivery_email": "risk@milton.ca",
            "saved_quote": True,
            "version": quote.version,
        },
    )
    assert gen_resp.status_code == 201
    cert_id = gen_resp.get_json()["data"]["certificate"]["id"]

    # Cancellation preview exposes active COIs with notice days for E&O warning.
    preview_resp = compat_asgi_client.post(
        f"{base}/cancellations/preview",
        headers=headers,
        json={"version": quote.version, "effective_at": "2026-06-01T00:01"},
    )
    assert preview_resp.status_code == 200, preview_resp.get_json()
    active_cois = preview_resp.get_json()["data"]["active_certificates"]
    assert len(active_cois) == 1
    assert active_cois[0]["holder_name"] == "Town of Milton"
    assert active_cois[0]["cancellation_notice_days"] == "30"

    # Executing cancellation marks active COI as cancelled.
    cancel_resp = compat_asgi_client.post(
        f"{base}/cancellations",
        headers=headers,
        json={
            "version": quote.version,
            "effective_at": "2026-06-01T00:01",
            "premium": None,
            "affected_change_ids": [],
            "financials": None,
            "reason": "Client closed business",
        },
    )
    assert cancel_resp.status_code == 201, cancel_resp.get_json()
    cert_after_cancel = db.session.get(models.PolicyRewriteCertificate, cert_id)
    assert cert_after_cancel is not None
    assert cert_after_cancel.status == "cancelled"
