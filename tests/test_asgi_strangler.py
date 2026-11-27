"""Integration tests for Phase 2 FastAPI + mounted Flask ASGI strangler."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

import models
from app.services.auth.auth_service import generate_access_token as generate_token
from tests.factories import make_account


def test_openapi_docs_require_admin_authentication(asgi_client, auth_headers, admin_headers):
    assert asgi_client.get("/openapi.json").status_code == 401
    assert asgi_client.get("/docs").status_code == 401
    assert asgi_client.get("/openapi.json", headers=auth_headers).status_code == 401
    assert asgi_client.get("/docs", headers=auth_headers).status_code == 401

    spec_resp = asgi_client.get("/openapi.json", headers=admin_headers)
    assert spec_resp.status_code == 200
    spec = spec_resp.json()
    assert "/api/policy-rewrite/analytics/earnings" in spec["paths"]
    assert "/api/policy-rewrite/analytics/earnings/transactions/{ledger}/{transaction_id}/reconcile" in spec["paths"]

    docs_resp = asgi_client.get("/docs", headers=admin_headers)
    assert docs_resp.status_code == 200
    assert "swagger" in docs_resp.text.lower()


def test_asgi_serves_both_fastapi_routes_and_flask_fallback(asgi_client, db, auth_headers, test_user):
    # Native FastAPI route
    fa_resp = asgi_client.get(
        "/api/policy-rewrite/analytics/dashboard/policy-counts",
        headers=auth_headers,
    )
    assert fa_resp.status_code == 200
    assert fa_resp.json() == {"success": True, "data": {"total": 0, "active": 0}}
    assert fa_resp.headers["x-content-type-options"] == "nosniff"
    assert fa_resp.headers["x-frame-options"] == "DENY"
    assert "no-store" in fa_resp.headers["cache-control"]

    # Mounted Flask fallback route through the exact same ASGI app
    flask_resp = asgi_client.get("/.well-known/security.txt")
    assert flask_resp.status_code == 200
    assert "Contact:" in flask_resp.text


def test_fastapi_cookie_auth_enforces_double_submit_csrf_and_audits_once(
    asgi_client, db, test_user,
):
    brokerage = db.session.get(models.Brokerage, test_user.brokerage_id)
    branch = db.session.get(models.Branch, test_user.branch_id)
    account = make_account(
        db,
        brokerage_id=brokerage.id,
        branch_id=branch.id,
        writing_user_id=test_user.id,
    )
    company = models.InsuranceCompany(name="ASGI Test Insurer")
    lob = models.LineOfBusiness(name="ASGI Test Auto", business_segment="personal", coverage_type="auto")
    db.session.add_all([company, lob])
    db.session.flush()
    agreements = [
        models.CommissionCompanyAgreement(
            insurance_company_id=company.id,
            line_of_business_id=lob.id,
            transaction_types="NBS",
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
    quote = models.PolicyRewriteQuote(
        client_customer_code=account.customer_code,
        status="issued",
        policy_number="ASGI-100",
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        commission_agreement_id=agreements[0].id,
        brokerage_branch_agreement_id=agreements[1].id,
        user_commission_agreement_id=agreements[2].id,
        brokerage_id=account.brokerage_id,
        branch_id=account.branch_id,
        writing_user_id=account.writing_user_id,
        start_date=date(2026, 1, 1),
        expiry_date=date(2027, 1, 1),
        premium=Decimal("1000.00"),
        named_insureds=[],
        contract_data={},
        policy_information={},
        commission_basis={"company": {"rate": "0.12"}},
        issued_at=datetime(2026, 1, 1),
    )
    db.session.add(quote)
    db.session.flush()
    tx = models.PolicyRewriteTransaction(
        quote_id=quote.id,
        transaction_type="NBS",
        effective_date=date(2026, 1, 1),
        premium=Decimal("1000.00"),
        statement_month="2026-01",
        status="confirmed",
        gross_commission=Decimal("120.00"),
        brokerage_amount=Decimal("12.00"),
        branch_amount=Decimal("36.00"),
        agent_amount=Decimal("72.00"),
        agreement_snapshot=quote.commission_basis,
    )
    db.session.add(tx)
    db.session.commit()

    token = generate_token(test_user)
    path = f"/api/policy-rewrite/analytics/earnings/transactions/policy/{tx.id}/reconcile"

    # Cookie auth without CSRF header must fail with 403
    asgi_client.cookies.set("access_token", token)
    asgi_client.cookies.set("csrf_token", "test-csrf-secret")
    blocked = asgi_client.patch(path, json={"reconciled": True})
    assert blocked.status_code == 403
    assert blocked.json() == {"error": "CSRF validation failed"}

    # Cookie auth with matching X-CSRF-Token succeeds and logs exactly one api_request audit row
    allowed = asgi_client.patch(
        path,
        json={"reconciled": True},
        headers={"X-CSRF-Token": "test-csrf-secret"},
    )
    assert allowed.status_code == 200, allowed.json()
    assert allowed.json()["data"]["reconciled"] is True

    api_audits = models.AuditLog.query.filter_by(
        entity_type="api_request",
        entity_id=path[:128],
    ).all()
    assert len(api_audits) == 1


def test_fastapi_validation_error_matches_marshmallow_dict_wire_contract(asgi_client, auth_headers):
    resp = asgi_client.get(
        "/api/policy-rewrite/analytics/earnings?fiscal_year=1999&extra_param=nope",
        headers=auth_headers,
    )
    assert resp.status_code == 422
    body = resp.json()
    assert body["success"] is False
    assert body["error"] == "Validation failed"
    assert isinstance(body["details"], dict)
    assert "fiscal_year" in body["details"]
    assert "extra_param" in body["details"]


def test_fastapi_cors_preflight_returns_200(asgi_client):
    resp = asgi_client.options(
        "/api/policy-rewrite/analytics/earnings",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )
    assert resp.status_code == 200
    assert resp.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert resp.headers["access-control-allow-credentials"] == "true"


def test_committed_openapi_spec_matches_live_fastapi_routers():
    from scripts.export_openapi import main as export_openapi_main

    assert export_openapi_main(["--check"]) == 0


def test_fastapi_unhandled_exception_includes_cors_and_security_headers(
    app, db, auth_headers, monkeypatch,
):
    from fastapi.testclient import TestClient

    import app.routers.iam as iam_router
    from app.asgi import create_asgi_app

    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    asgi_app = create_asgi_app(app)

    def _boom(*_args, **_kwargs):
        raise RuntimeError("simulated unhandled error")

    monkeypatch.setattr(iam_router, "get_user_detail", _boom)

    with TestClient(asgi_app, raise_server_exceptions=False) as client:
        resp = client.get(
            "/api/users/me",
            headers={**auth_headers, "Origin": "https://insure.kmartel.com"},
        )

    assert resp.status_code == 500
    assert resp.json()["success"] is False
    assert resp.json()["error"] == "Internal Server Error"
    assert resp.headers["access-control-allow-origin"] == "https://insure.kmartel.com"
    assert resp.headers["access-control-allow-credentials"] == "true"
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers.get("x-request-id")


def test_allowed_cors_origins_falls_back_when_env_is_blank(monkeypatch):
    from app.routers.base import allowed_cors_origins

    monkeypatch.setenv("CORS_ORIGINS", "   ")
    origins = allowed_cors_origins()
    assert "https://insure.kmartel.com" in origins
    assert "https://insurance.kmartel.com" in origins


def test_run_migrations_script_uses_flask_app_context(monkeypatch):
    import importlib

    import scripts.run_migrations as run_migrations_mod

    importlib.reload(run_migrations_mod)

    called = {"upgraded": False, "has_ctx": False}

    class _DummyCtx:
        def __enter__(self):
            called["has_ctx"] = True
            return self

        def __exit__(self, *_args):
            return False

    class _DummyFlaskApp:
        def app_context(self):
            return _DummyCtx()

    monkeypatch.setattr(run_migrations_mod, "create_app", lambda: _DummyFlaskApp())
    monkeypatch.setattr(run_migrations_mod, "upgrade", lambda: called.__setitem__("upgraded", True))

    assert run_migrations_mod.run_migrations() == 0
    assert called == {"upgraded": True, "has_ctx": True}
