"""Prospect-backed Accounts must use the normal Account ownership contract."""

import json
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from app.validation import DomainValidationError as ValidationError

import models
from app.schemas.crm_internal import validate_prospect_auto_quote_intake
from tests.auth_support import established_session_headers as headers_for
from tests.factories import make_account, make_branch
from tests.factories import make_member
from tests.factories import make_policy


@pytest.fixture(autouse=True)
def isolate_prospect_document_storage(monkeypatch, tmp_path):
    from app.utils.documents.file_storage import FileStorageService

    monkeypatch.setattr(FileStorageService, "_get_upload_dir", classmethod(lambda cls: tmp_path))


def test_prospect_creation_defaults_to_creator_ownership_and_audits(asgi_client, db, make_user):
    branch = make_branch(db)
    agent = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id, user_level="agent")
    response = asgi_client.post("/api/prospects", headers=headers_for(agent), json={"name": "New prospect"})
    assert response.status_code == 201, response.text
    account = db.session.query(models.Account).one()
    assert (account.brokerage_id, account.branch_id, account.writing_user_id) == (
        branch.brokerage_id, branch.id, agent.id,
    )
    audit = db.session.query(models.AuditLog).filter_by(
        entity_type="account", entity_id=account.customer_code, operation="create",
    ).one()
    assert audit.operator == agent.email
    assert json.loads(audit.changes)["ownership"]["writing_user_id"] == agent.id


@pytest.mark.parametrize("case", [
    "no_branch", "inactive_branch", "foreign_branch", "wrong_brokerage",
    "foreign_writer", "inactive_writer", "missing_writer", "zero_writer", "string_branch",
])
def test_prospect_creation_rejects_invalid_ownership_without_rows(asgi_client, db, make_user, case):
    branch, other = make_branch(db), make_branch(db)
    agent = make_user(
        branch_id=None if case == "no_branch" else branch.id,
        brokerage_id=branch.brokerage_id, user_level="agent",
    )
    writer = make_user(email="other@example.com", branch_id=other.id, brokerage_id=other.brokerage_id)
    if case == "inactive_branch":
        branch.is_active = False
        db.session.commit()
    if case == "inactive_writer":
        writer.branch_id, writer.brokerage_id, writer.active = branch.id, branch.brokerage_id, False
        db.session.commit()
    payload = {
        "foreign_branch": {"branch_id": other.id},
        "wrong_brokerage": {"brokerage_id": other.brokerage_id},
        "foreign_writer": {"assigned_user_id": writer.id},
        "inactive_writer": {"writing_user_id": writer.id},
        "missing_writer": {"writing_user_id": 999999},
        "zero_writer": {"assigned_user_id": 0},
        "string_branch": {"branch_id": str(branch.id)},
    }.get(case, {})
    response = asgi_client.post("/api/prospects", headers=headers_for(agent), json={
        "name": "Must not save", **payload,
    })
    assert response.status_code == 422, response.text
    assert db.session.query(models.Account).count() == 0
    assert db.session.query(models.AuditLog).filter_by(entity_type="account", operation="create").count() == 0


def test_prospect_creation_preserves_assigned_user_alias(asgi_client, db, make_user):
    branch = make_branch(db)
    admin = make_user(is_admin=True, branch_id=branch.id, brokerage_id=branch.brokerage_id)
    writer = make_user(email="writer@example.com", branch_id=branch.id, brokerage_id=branch.brokerage_id)
    response = asgi_client.post("/api/prospects", headers=headers_for(admin), json={
        "name": "Assigned prospect", "branch_id": branch.id, "assigned_user_id": writer.id,
    })
    assert response.status_code == 201, response.text
    assert db.session.query(models.Account).one().writing_user_id == writer.id


@pytest.mark.parametrize(("route", "field"), [
    ("accounts", "branch_id"), ("accounts", "brokerage_id"), ("accounts", "writing_user_id"),
    ("prospects", "branch_id"), ("prospects", "brokerage_id"), ("prospects", "writing_user_id"),
    ("prospects", "assigned_user_id"),
])
def test_edits_cannot_clear_ownership(asgi_client, db, make_user, route, field):
    branch = make_branch(db)
    agent = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id, user_level="agent")
    account = make_account(
        db, is_prospect=True, branch_id=branch.id, brokerage_id=branch.brokerage_id,
        writing_user_id=agent.id, notes="Original",
    )
    expected_version = account.version
    response = asgi_client.put(
        f"/api/{route}/{account.customer_code}", headers=headers_for(agent),
        json={field: None, "notes": "Must roll back", "version": expected_version},
    )
    assert response.status_code == 422, response.text
    db.session.expire_all()
    assert (account.branch_id, account.brokerage_id, account.writing_user_id, account.notes, account.version) == (
        branch.id, branch.brokerage_id, agent.id, "Original", expected_version,
    )


@pytest.mark.parametrize("route", ["accounts", "prospects"])
def test_valid_writer_reassignment_is_audited(asgi_client, db, make_user, route):
    branch = make_branch(db)
    agent = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id, user_level="agent")
    writer = make_user(email="writer@example.com", branch_id=branch.id, brokerage_id=branch.brokerage_id)
    account = make_account(
        db, is_prospect=True, branch_id=branch.id, brokerage_id=branch.brokerage_id,
        writing_user_id=agent.id,
    )
    response = asgi_client.put(
        f"/api/{route}/{account.customer_code}", headers=headers_for(agent),
        json={"writing_user_id": writer.id, "version": account.version},
    )
    assert response.status_code == 200, response.text
    db.session.expire_all()
    assert account.writing_user_id == writer.id
    audit = db.session.query(models.AuditLog).filter_by(
        entity_type="account", entity_id=account.customer_code, operation="update",
    ).one()
    assert json.loads(audit.changes)["writing_user_id"] == {"old": agent.id, "new": writer.id}


@pytest.mark.parametrize("route", ["accounts", "prospects"])
def test_unrelated_edit_does_not_assign_legacy_owner(asgi_client, db, make_user, route):
    admin = make_user(is_admin=True)
    account = make_account(db, is_prospect=True)
    response = asgi_client.put(
        f"/api/{route}/{account.customer_code}", headers=headers_for(admin),
        json={"notes": "Keep unowned", "version": account.version, "writing_user_id": None},
    )
    assert response.status_code == 200, response.text
    db.session.expire_all()
    assert (account.branch_id, account.brokerage_id, account.writing_user_id) == (None, None, None)


@pytest.mark.parametrize("route", ["accounts", "prospects"])
@pytest.mark.parametrize("case", ["foreign_branch", "wrong_brokerage", "foreign_writer", "missing_writer"])
def test_edits_reject_invalid_ownership_without_partial_save(asgi_client, db, make_user, route, case):
    branch, other = make_branch(db), make_branch(db)
    agent = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id, user_level="agent")
    foreign = make_user(email="foreign@example.com", branch_id=other.id, brokerage_id=other.brokerage_id)
    account = make_account(
        db, is_prospect=True, branch_id=branch.id, brokerage_id=branch.brokerage_id,
        writing_user_id=agent.id, notes="Original",
    )
    fields = {
        "foreign_branch": {"branch_id": other.id, "brokerage_id": other.brokerage_id, "writing_user_id": foreign.id},
        "wrong_brokerage": {"brokerage_id": other.brokerage_id},
        "foreign_writer": {"writing_user_id": foreign.id},
        "missing_writer": {"writing_user_id": 999999},
    }[case]
    response = asgi_client.put(
        f"/api/{route}/{account.customer_code}", headers=headers_for(agent),
        json={**fields, "notes": "Must roll back", "version": account.version},
    )
    assert response.status_code == 422, response.text
    db.session.expire_all()
    assert (account.branch_id, account.brokerage_id, account.writing_user_id, account.notes) == (
        branch.id, branch.brokerage_id, agent.id, "Original",
    )
    assert db.session.query(models.AuditLog).filter_by(entity_type="account", operation="update").count() == 0


def test_prospect_rejects_conflicting_writer_aliases(asgi_client, db, make_user):
    branch = make_branch(db)
    agent = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id)
    writer = make_user(email="writer@example.com", branch_id=branch.id, brokerage_id=branch.brokerage_id)
    response = asgi_client.post("/api/prospects", headers=headers_for(agent), json={
        "name": "Ambiguous", "writing_user_id": agent.id, "assigned_user_id": writer.id,
    })
    assert response.status_code == 422, response.text
    assert db.session.query(models.Account).count() == 0


@pytest.fixture
def rewrite_prospect(app, asgi_client, db, make_user, admin_headers):
    from tests.test_policy_rewrite_auto_quotes import _financial_policy
    from app.services.policy.rewrite_lines import add_months

    _flask_client, path, payload, account, _ = _financial_policy(
        app, db, make_user, admin_headers, issue=False,
    )
    quote = db.session.get(models.PolicyRewriteQuote, payload["id"])
    account.is_prospect, account.lifecycle_status = True, "quoted"
    account.notes = "Existing notes"
    quote.start_date = date.today() + timedelta(days=30)
    quote.expiry_date = add_months(quote.start_date, 12)
    db.session.commit()
    return SimpleNamespace(client=asgi_client, path=path, quote=quote, account=account)


def _copy_prospect_quote(db, quote, **overrides):
    values = {key: deepcopy(getattr(quote, key)) for key in (
        "client_customer_code", "insurance_company_id", "line_of_business_id",
        "commission_agreement_id", "brokerage_id", "branch_id", "writing_user_id",
        "start_date", "expiry_date", "premium", "named_insureds", "contract_data", "commission_basis",
    )}
    values.update(overrides)
    copied = models.PolicyRewriteQuote(**values)
    db.session.add(copied)
    db.session.commit()
    return copied


def test_prospect_list_and_detail_use_only_open_rewrite_quotes(rewrite_prospect, db, admin_headers):
    ctx = rewrite_prospect
    legacy = make_policy(
        db, ctx.account, id=ctx.quote.id, issued_at=None, policy_status="quote", policy_number="LEGACY-ONLY",
    )
    _copy_prospect_quote(db, ctx.quote, status="withdrawn")
    _copy_prospect_quote(db, ctx.quote, status="issued")
    listing = ctx.client.get("/api/prospects", headers=admin_headers, params={"page": 1})
    assert listing.status_code == 200, listing.text
    detail = ctx.client.get(f"/api/prospects/{ctx.account.customer_code}", headers=admin_headers)
    assert detail.status_code == 200, detail.text
    for data in (listing.json()["data"][0], detail.json()["data"]):
        assert data["version"] == ctx.account.version
        assert [quote["id"] for quote in data["quotes"]] == [ctx.quote.id]
        summary = data["quotes"][0]
        assert summary["contract_type"] == "auto"
        assert summary["line_of_business_name"] == ctx.quote.commission_basis["line_of_business"]["name"]
        assert summary["policy_number"] != legacy.policy_number
        assert data["lines_of_business_interest"] == [summary["line_of_business_name"]]
        assert "contract_data" not in summary


def test_rewrite_x_dates_apply_visibility_window_and_prospect_filters(rewrite_prospect, db, make_user):
    ctx = rewrite_prospect
    agent = db.session.get(models.User, ctx.account.writing_user_id)
    headers = headers_for(agent)
    overdue = _copy_prospect_quote(db, ctx.quote, start_date=date.today() - timedelta(days=1))
    _copy_prospect_quote(db, ctx.quote, status="withdrawn")
    _copy_prospect_quote(db, ctx.quote, status="issued")
    _copy_prospect_quote(db, ctx.quote, start_date=date.today() - timedelta(days=15))
    _copy_prospect_quote(
        db, ctx.quote, start_date=date.today() + timedelta(days=91),
        expiry_date=date.today() + timedelta(days=456),
    )
    foreign_branch = make_branch(db)
    foreign_account = make_account(
        db, is_prospect=True, lifecycle_status="quoted", branch_id=foreign_branch.id,
        brokerage_id=foreign_branch.brokerage_id,
    )
    _copy_prospect_quote(db, ctx.quote, client_customer_code=foreign_account.customer_code)
    make_policy(
        db, ctx.account, issued_at=None, policy_status="quote",
        start_date=date.today() + timedelta(days=2),
    )
    response = ctx.client.get("/api/prospects/x-dates?days=90", headers=headers)
    assert response.status_code == 200, response.text
    assert [row["id"] for row in response.json()["data"]] == [overdue.id, ctx.quote.id]
    assert response.json()["data"][0]["overdue"] is True
    assert response.json()["data"][1]["prospect"]["version"] == ctx.account.version
    assert ctx.client.get("/api/prospects/x-dates?lob=NoSuchLine", headers=headers).json()["data"] == []
    ctx.account.lifecycle_status = "lost"
    db.session.commit()
    assert ctx.client.get("/api/prospects/x-dates", headers=headers).json()["data"] == []
    assert len(ctx.client.get("/api/prospects/x-dates?status=lost", headers=headers).json()["data"]) == 2
    assert ctx.client.get("/api/prospects/x-dates?days=-1", headers=headers).status_code == 422


@pytest.mark.parametrize("schedule", [True, False])
def test_prospect_email_schedules_follow_up_without_changing_reviewed_quotes(
    rewrite_prospect, db, admin_headers, schedule,
):
    from app.services.policy.rewrite_auto_quote_service import contract_snapshot
    from app.services.policy.rewrite_lines import add_months

    ctx = rewrite_prospect
    revision = models.PolicyRewriteRevision(
        quote_id=ctx.quote.id, quote_version=ctx.quote.version, revision_type="review",
        contract_snapshot=deepcopy(contract_snapshot(ctx.quote)),
    )
    db.session.add(revision)
    ctx.account.follow_up_date = date.today()
    db.session.commit()
    snapshot = deepcopy(revision.contract_snapshot)
    before = (ctx.quote.start_date, ctx.quote.expiry_date, ctx.quote.version, deepcopy(ctx.quote.commission_basis))
    legacy = make_policy(db, ctx.account, issued_at=None, policy_status="quote")
    legacy_dates = (legacy.start_date, legacy.expiry_date)
    response = ctx.client.post(
        f"/api/prospects/{ctx.account.customer_code}/log-email", headers=admin_headers, json={
            "version": ctx.account.version, "quote_id": ctx.quote.id, "quote_version": ctx.quote.version,
            "subject": "Renewal follow-up", "schedule_follow_up": schedule,
        },
    )
    assert response.status_code == 200, response.text
    db.session.expire_all()
    assert ctx.account.follow_up_date == (add_months(before[0], 12) if schedule else date.today())
    assert (ctx.quote.start_date, ctx.quote.expiry_date, ctx.quote.version, ctx.quote.commission_basis) == before
    assert revision.contract_snapshot == snapshot
    assert (legacy.start_date, legacy.expiry_date) == legacy_dates
    assert "Existing notes\n" in ctx.account.notes
    assert "Mail app opened: Renewal follow-up" in ctx.account.notes
    assert "Email sent" not in ctx.account.notes
    audit = models.AuditLog.query.filter_by(entity_type="account", entity_id=ctx.account.customer_code).all()
    assert any(json.loads(row.changes or "{}").get("action") == "prospect_email_follow_up" for row in audit)


@pytest.mark.parametrize(("case", "status"), [
    ("stale_account", 409), ("stale_quote", 409), ("withdrawn", 409),
    ("wrong_account", 404), ("legacy_payload", 422),
])
def test_prospect_email_rejects_stale_or_legacy_commands_atomically(
    rewrite_prospect, db, admin_headers, case, status,
):
    ctx = rewrite_prospect
    payload = {
        "version": ctx.account.version, "quote_id": ctx.quote.id, "quote_version": ctx.quote.version,
        "subject": "Must not save", "schedule_follow_up": True,
    }
    if case == "stale_account":
        payload["version"] += 1
    elif case == "stale_quote":
        payload["quote_version"] += 1
    elif case == "withdrawn":
        ctx.quote.status = "withdrawn"
        db.session.commit()
        payload["quote_version"] = ctx.quote.version
    elif case == "wrong_account":
        other = make_account(db)
        payload["quote_id"] = _copy_prospect_quote(db, ctx.quote, client_customer_code=other.customer_code).id
    else:
        payload = {"policy_id": ctx.quote.id, "advance_x_date": True}
    response = ctx.client.post(
        f"/api/prospects/{ctx.account.customer_code}/log-email", headers=admin_headers, json=payload,
    )
    assert response.status_code == status, response.text
    db.session.expire_all()
    assert ctx.account.notes == "Existing notes"
    assert ctx.account.follow_up_date is None


def test_prospect_email_audit_failure_rolls_back_follow_up(rewrite_prospect, db, admin_headers, monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError
    from app.services.policy import rewrite_prospect_service

    ctx = rewrite_prospect

    def fail_audit(*args, **kwargs):
        raise SQLAlchemyError("Audit unavailable")

    monkeypatch.setattr(rewrite_prospect_service, "create_audit_log", fail_audit)
    response = ctx.client.post(
        f"/api/prospects/{ctx.account.customer_code}/log-email", headers=admin_headers, json={
            "version": ctx.account.version, "quote_id": ctx.quote.id, "quote_version": ctx.quote.version,
            "schedule_follow_up": True,
        },
    )
    assert response.status_code == 500, response.text
    db.session.expire_all()
    assert ctx.account.notes == "Existing notes"
    assert ctx.account.follow_up_date is None


def test_prospect_rewrite_history_is_preserved_on_delete_and_conversion(rewrite_prospect, db, admin_headers):
    ctx = rewrite_prospect
    base = f"/api/prospects/{ctx.account.customer_code}"
    assert ctx.client.delete(base, headers=admin_headers).status_code == 409
    response = ctx.client.post(
        base + "/convert", headers=admin_headers, json={"version": ctx.account.version},
    )
    assert response.status_code == 201, response.text
    db.session.expire_all()
    assert ctx.account.is_prospect is False
    assert ctx.quote.client_customer_code == ctx.account.customer_code
    assert ctx.quote.status == "quote"


def _auto_quote_intake_payload(**overrides):
    payload = {
        "account_name": "Jordan Lee",
        "members": [
            {"key": "named", "first_name": "Jordan", "last_name": "Lee"},
            {
                "key": "driver",
                "first_name": "Alex",
                "last_name": "Lee",
                "dob": "1990-04-03",
                "relationship": "spouse",
            },
        ],
        "named_insured_key": "named",
        "driver_member_keys": ["driver"],
        "extracted": {
            "insured_name": "Jordan Lee",
            "effective_date": "2024-02-29",
            "carrier": "Intake Test Carrier",
            "vehicles": [],
            "drivers": [{
                "first_name": "Alex",
                "last_name": "Lee",
                "date_of_birth": "1990-04-03",
                "relationship": "spouse",
            }],
            "premium": 1200,
        },
    }
    payload.update(overrides)
    return payload


def test_auto_quote_intake_schema_rejects_unresolved_driver():
    with pytest.raises(ValidationError, match="Remove people"):
        validate_prospect_auto_quote_intake(
            _auto_quote_intake_payload(driver_member_keys=[]),
        )

