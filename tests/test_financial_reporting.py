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
