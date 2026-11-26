"""Unit and integration tests for structured logging, redaction, and request correlation."""

from __future__ import annotations

import io
import json
import logging
from datetime import date, datetime
from decimal import Decimal

import structlog

import models
from app.observability import (
    REDACTED,
    bind_actor,
    bind_request_context,
    clear_request_context,
    configure_logging,
    get_actor_email,
    get_logger,
    get_request_id,
    redact_sensitive_data,
    sanitize_request_id,
)
from tests.factories import make_account


def test_sanitize_request_id_accepts_safe_ids_and_replaces_unsafe_ones():
    assert sanitize_request_id("req-abc_123.45") == "req-abc_123.45"
    for bad in ("", None, "bad\ninjection", "spaces not allowed", "x" * 80):
        generated = sanitize_request_id(bad)
        assert len(generated) == 16
        assert generated.isalnum()


def test_redact_sensitive_data_scrubs_keys_bearer_headers_and_jwts():
    fake_jwt = "eyJhbGciOiJIUzI1NiJ9.eyJ1c2VyX2lkIjoxfQ.signaturevalue123"
    original = {
        "email": "broker@example.com",
        "password": "SuperSecretPassword1!",
        "nested": {
            "bank_account_number": "123456789",
            "csrf_token": "abc",
            "safe_note": f"Header was Bearer {fake_jwt}",
        },
        "items": [{"api_key": "k-123", "raw_jwt": f"token={fake_jwt}", "ok": 42}],
    }
    scrubbed = redact_sensitive_data(original)

    # Never mutates original
    assert original["password"] == "SuperSecretPassword1!"
    assert scrubbed["email"] == "broker@example.com"
    assert scrubbed["password"] == REDACTED
    assert scrubbed["nested"]["bank_account_number"] == REDACTED
    assert scrubbed["nested"]["csrf_token"] == REDACTED
    assert fake_jwt not in scrubbed["nested"]["safe_note"]
    assert REDACTED in scrubbed["nested"]["safe_note"]
    assert scrubbed["items"][0]["api_key"] == REDACTED
    assert fake_jwt not in scrubbed["items"][0]["raw_jwt"]
    assert scrubbed["items"][0]["ok"] == 42


def test_json_logging_attaches_request_context_and_redacts_secrets():
    stream = io.StringIO()
    configure_logging(log_level="INFO", instance_path=None, json_logs=True)
    root = logging.getLogger()
    obs_handlers = [h for h in root.handlers if getattr(h, "_insure_observability_handler", False)]
    assert obs_handlers
    # Point the stream handler at an in-memory buffer for deterministic inspection
    stream_handler = obs_handlers[0]
    assert isinstance(stream_handler, logging.StreamHandler)
    stream_handler.stream = stream

    try:
        bind_request_context("req-test-42", method="POST", path="/api/test")
        bind_actor(7, "agent@example.com")
        log = get_logger("tests.observability")
        log.info("sample.event", password="secret-value", premium=1250.5)
    finally:
        clear_request_context()
        structlog.contextvars.clear_contextvars()

    line = stream.getvalue().strip().splitlines()[-1]
    assert line.startswith('{"timestamp":'), f"Expected timestamp first in JSON log line, got: {line}"
    record = json.loads(line)
    assert list(record.keys())[:4] == ["timestamp", "level", "logger", "request_id"]
    assert record["event"] == "sample.event"
    assert record["request_id"] == "req-test-42"
    assert record["user_id"] == 7
    assert record["method"] == "POST"
    assert record["path"] == "/api/test"
    assert record["password"] == REDACTED
    assert record["premium"] == 1250.5
    assert "timestamp" in record
    assert record["level"] == "info"
    assert get_request_id() is None
    assert get_actor_email() is None


def test_asgi_echoes_request_id_and_records_verified_audit_operator(
    asgi_client, db, auth_headers, test_user,
):
    # Inbound valid X-Request-ID is echoed on both FastAPI and Flask fallback routes
    fa_resp = asgi_client.get(
        "/api/policy-rewrite/analytics/dashboard/policy-counts",
        headers={**auth_headers, "X-Request-ID": "trace-fastapi-001"},
    )
    assert fa_resp.status_code == 200
    assert fa_resp.headers["x-request-id"] == "trace-fastapi-001"

    flask_resp = asgi_client.get(
        "/api/policy-rewrite/work-queue",
        headers={**auth_headers, "X-Request-ID": "trace-flask-002"},
    )
    assert flask_resp.status_code == 200
    assert flask_resp.headers["x-request-id"] == "trace-flask-002"

    # Malformed inbound X-Request-ID is replaced with a clean generated ID
    bad_id_resp = asgi_client.get(
        "/api/policy-rewrite/analytics/dashboard/policy-counts",
        headers={**auth_headers, "X-Request-ID": "bad id\r\nheader"},
    )
    assert bad_id_resp.status_code == 200
    assert bad_id_resp.headers["x-request-id"] != "bad id\r\nheader"
    assert len(bad_id_resp.headers["x-request-id"]) == 16

    # Regression guard: FastAPI mutations must record the verified user's email
    # in AuditLog.operator (never 'anonymous').
    brokerage = db.session.get(models.Brokerage, test_user.brokerage_id)
    branch = db.session.get(models.Branch, test_user.branch_id)
    account = make_account(
        db,
        brokerage_id=brokerage.id,
        branch_id=branch.id,
        writing_user_id=test_user.id,
    )
    company = models.InsuranceCompany(name="Obs Insurer")
    lob = models.LineOfBusiness(name="Obs Auto", business_segment="personal", coverage_type="auto")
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
        policy_number="OBS-100",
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
        premium=Decimal("500.00"),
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
        premium=Decimal("500.00"),
        statement_month="2026-01",
        status="confirmed",
        gross_commission=Decimal("60.00"),
        brokerage_amount=Decimal("6.00"),
        branch_amount=Decimal("18.00"),
        agent_amount=Decimal("36.00"),
        agreement_snapshot=quote.commission_basis,
    )
    db.session.add(tx)
    db.session.commit()

    path = f"/api/policy-rewrite/analytics/earnings/transactions/policy/{tx.id}/reconcile"
    patch_resp = asgi_client.patch(path, json={"reconciled": True}, headers=auth_headers)
    assert patch_resp.status_code == 200

    domain_audit = models.AuditLog.query.filter_by(
        entity_type="policy_rewrite_policy_transaction",
        entity_id=str(tx.id),
    ).one()
    api_audit = models.AuditLog.query.filter_by(
        entity_type="api_request",
        entity_id=path[:128],
    ).one()
    assert domain_audit.operator == test_user.email
    assert api_audit.operator == test_user.email


def test_wsgi_compat_wrapper_routes_auth_through_fastapi(app, db):
    """Verify legacy WSGI entrypoints (`gunicorn ... run:app`) still reach FastAPI routes."""
    from a2wsgi import ASGIMiddleware
    from werkzeug.test import Client

    from app.asgi import create_asgi_app

    wsgi_app = ASGIMiddleware(create_asgi_app(app))
    wsgi_client = Client(wsgi_app)

    providers = wsgi_client.get("/api/auth/providers")
    assert providers.status_code == 200
    assert "providers" in json.loads(providers.get_data(as_text=True))

    verify = wsgi_client.get("/api/auth/verify")
    assert verify.status_code == 401
