"""Regression tests for Track 2 observability, redaction, and audit-log hardening."""

from __future__ import annotations

import io
import json
import logging
from logging.handlers import RotatingFileHandler

import structlog

import models
from app.observability import (
    REDACTED,
    bind_actor,
    bind_request_context,
    clear_request_context,
    configure_logging,
    error_location,
    get_logger,
    redact_sensitive_data,
)
from app.observability.context import branch_id_var, brokerage_id_var
from app.observability.logging import _should_log_to_file
from app.services.auth import generate_access_token
from app.services.google.logging_setup import get_google_auth_logger


def test_bind_actor_attaches_brokerage_and_branch_ids_to_json_logs():
    stream = io.StringIO()
    configure_logging(log_level="INFO", instance_path=None, json_logs=True)
    root = logging.getLogger()
    obs_handlers = [h for h in root.handlers if getattr(h, "_insure_observability_handler", False)]
    assert obs_handlers
    stream_handler = obs_handlers[0]
    assert isinstance(stream_handler, logging.StreamHandler)
    stream_handler.stream = stream

    try:
        bind_request_context("req-tenant-1", method="GET", path="/api/clients")
        bind_actor(12, "broker@example.com", brokerage_id=3, branch_id=9)
        log = get_logger("tests.observability.tenant")
        log.info("tenant.scoped.event", ok=True)
    finally:
        clear_request_context()
        structlog.contextvars.clear_contextvars()

    line = stream.getvalue().strip().splitlines()[-1]
    record = json.loads(line)
    assert list(record.keys())[:4] == ["timestamp", "level", "logger", "request_id"]
    assert record["request_id"] == "req-tenant-1"
    assert record["user_id"] == 12
    assert record["brokerage_id"] == 3
    assert record["branch_id"] == 9
    assert record["event"] == "tenant.scoped.event"
    assert brokerage_id_var.get() is None
    assert branch_id_var.get() is None


def test_redact_sensitive_data_scrubs_inline_sin_pan_and_api_keys():
    google_key = "AIzaSyD" + "A" * 32
    gh_token = "gho_" + "a1B2c3D4e5F6g7H8i9J0k1L2"
    payload = {
        "email": "agent@brokerage.ca",
        "policy_number": "POL-123456",
        "notes": (
            f"key={google_key} token={gh_token} "
            "sin=123-456-789 card=4111-2222-3333-4444 alt=4111 2222 3333 4444"
        ),
    }

    scrubbed = redact_sensitive_data(payload)

    assert scrubbed["email"] == "agent@brokerage.ca"
    assert scrubbed["policy_number"] == "POL-123456"
    for leaked in (google_key, gh_token, "123-456-789", "4111-2222-3333-4444", "4111 2222 3333 4444"):
        assert leaked not in scrubbed["notes"]
    assert scrubbed["notes"].count(REDACTED) == 5


def test_error_location_returns_pii_free_code_site():
    assert error_location(ValueError("no traceback attached")) is None

    def _raise_with_pii() -> None:
        raise ValueError("Client Jane Doe SIN 123-456-789 failed validation")

    try:
        _raise_with_pii()
    except ValueError as exc:
        site = error_location(exc)

    assert site is not None
    assert site.startswith("test_observability_hardening.py:")
    assert site.endswith(":_raise_with_pii")
    assert "Jane Doe" not in site
    assert "123-456-789" not in site


def test_should_log_to_file_disables_rotating_file_in_production_and_gunicorn(tmp_path, monkeypatch):
    monkeypatch.delenv("LOG_TO_FILE", raising=False)
    monkeypatch.delenv("SERVER_SOFTWARE", raising=False)

    assert _should_log_to_file(None) is False

    monkeypatch.setenv("APP_ENV", "production")
    assert _should_log_to_file(tmp_path) is False

    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("SERVER_SOFTWARE", "gunicorn/23.0.0")
    assert _should_log_to_file(tmp_path) is False

    monkeypatch.setenv("LOG_TO_FILE", "true")
    assert _should_log_to_file(tmp_path) is True

    monkeypatch.setenv("LOG_TO_FILE", "false")
    monkeypatch.delenv("SERVER_SOFTWARE", raising=False)
    assert _should_log_to_file(tmp_path) is False


def test_google_auth_logger_uses_unified_redacted_pipeline(monkeypatch):
    monkeypatch.delenv("GOOGLE_AUTH_DEBUG", raising=False)
    google_logger = get_google_auth_logger()

    assert google_logger.name == "google_auth"
    assert google_logger.propagate is True
    assert google_logger.level == logging.INFO
    assert not any(isinstance(h, RotatingFileHandler) for h in google_logger.handlers)
    assert google_logger.handlers == []


def test_413_payload_too_large_includes_request_id(asgi_client):
    resp = asgi_client.post(
        "/api/auth/login",
        headers={
            "Content-Length": str(50 * 1024 * 1024),
            "X-Request-ID": "req-oversize-413",
            "Content-Type": "application/json",
        },
        content=b"{}",
    )
    assert resp.status_code == 413
    assert resp.headers["x-request-id"] == "req-oversize-413"
    assert resp.json()["error"] == "Payload Too Large"


def test_login_and_password_reset_write_domain_audit_logs_with_verified_operator(
    asgi_client, db, test_user,
):
    login_resp = asgi_client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "TestPass123!"},
    )
    assert login_resp.status_code == 200

    login_audit = (
        models.AuditLog.query.filter_by(
            operation="login",
            entity_type="auth_session",
            entity_id=str(test_user.id),
        )
        .order_by(models.AuditLog.id.desc())
        .first()
    )
    assert login_audit is not None
    assert login_audit.operator == test_user.email

    reset_token = generate_access_token(test_user, expiration_hours=1, token_type="password_reset")
    reset_resp = asgi_client.post(
        "/api/auth/reset-password",
        json={"reset_token": reset_token, "new_password": "UpdatedStrongPassword123!"},
    )
    assert reset_resp.status_code == 200

    reset_audit = (
        models.AuditLog.query.filter_by(
            operation="password_reset",
            entity_type="User",
            entity_id=str(test_user.id),
        )
        .order_by(models.AuditLog.id.desc())
        .first()
    )
    assert reset_audit is not None
    assert reset_audit.operator == test_user.email


def test_audit_log_model_defines_query_indexes():
    index_names = {idx.name for idx in models.AuditLog.__table__.indexes}
    assert {
        "ix_audit_logs_timestamp",
        "ix_audit_logs_entity_type_entity_id",
        "ix_audit_logs_operator",
    }.issubset(index_names)
