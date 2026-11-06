"""Prospect-backed Accounts must use the normal Account ownership contract."""

import json
from datetime import date
from pathlib import Path

import pytest
from marshmallow import ValidationError

import models
from app.api.schemas import ProspectAutoQuoteIntakeSchema
from tests.auth_support import established_session_headers as headers_for
from tests.factories import make_account, make_branch


@pytest.fixture(autouse=True)
def isolate_prospect_document_storage(monkeypatch, tmp_path):
    from app.utils.documents.file_storage import FileStorageService

    monkeypatch.setattr(FileStorageService, "_get_upload_dir", classmethod(lambda cls: tmp_path))


def test_prospect_creation_defaults_to_creator_ownership_and_audits(client, db, make_user):
    branch = make_branch(db)
    agent = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id, user_level="agent")
    response = client.post("/api/prospects", headers=headers_for(agent), json={"name": "New prospect"})
    assert response.status_code == 201, response.get_json()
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
def test_prospect_creation_rejects_invalid_ownership_without_rows(client, db, make_user, case):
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
    response = client.post("/api/prospects", headers=headers_for(agent), json={
        "name": "Must not save", **payload,
    })
    assert response.status_code == 422, response.get_json()
    assert db.session.query(models.Account).count() == 0
    assert db.session.query(models.AuditLog).filter_by(entity_type="account", operation="create").count() == 0


def test_prospect_creation_preserves_assigned_user_alias(client, db, make_user):
    branch = make_branch(db)
    admin = make_user(is_admin=True, branch_id=branch.id, brokerage_id=branch.brokerage_id)
    writer = make_user(email="writer@example.com", branch_id=branch.id, brokerage_id=branch.brokerage_id)
    response = client.post("/api/prospects", headers=headers_for(admin), json={
        "name": "Assigned prospect", "branch_id": branch.id, "assigned_user_id": writer.id,
    })
    assert response.status_code == 201, response.get_json()
    assert db.session.query(models.Account).one().writing_user_id == writer.id


@pytest.mark.parametrize(("route", "field"), [
    ("accounts", "branch_id"), ("accounts", "brokerage_id"), ("accounts", "writing_user_id"),
    ("prospects", "branch_id"), ("prospects", "brokerage_id"), ("prospects", "writing_user_id"),
    ("prospects", "assigned_user_id"),
])
def test_edits_cannot_clear_ownership(client, db, make_user, route, field):
    branch = make_branch(db)
    agent = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id, user_level="agent")
    account = make_account(
        db, is_prospect=True, branch_id=branch.id, brokerage_id=branch.brokerage_id,
        writing_user_id=agent.id, notes="Original",
    )
    expected_version = account.version
    response = client.put(
        f"/api/{route}/{account.customer_code}", headers=headers_for(agent),
        json={field: None, "notes": "Must roll back", "version": expected_version},
    )
    assert response.status_code == 422, response.get_json()
    db.session.expire_all()
    assert (account.branch_id, account.brokerage_id, account.writing_user_id, account.notes, account.version) == (
        branch.id, branch.brokerage_id, agent.id, "Original", expected_version,
    )


@pytest.mark.parametrize("route", ["accounts", "prospects"])
def test_valid_writer_reassignment_is_audited(client, db, make_user, route):
    branch = make_branch(db)
    agent = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id, user_level="agent")
    writer = make_user(email="writer@example.com", branch_id=branch.id, brokerage_id=branch.brokerage_id)
    account = make_account(
        db, is_prospect=True, branch_id=branch.id, brokerage_id=branch.brokerage_id,
        writing_user_id=agent.id,
    )
    response = client.put(
        f"/api/{route}/{account.customer_code}", headers=headers_for(agent),
        json={"writing_user_id": writer.id, "version": account.version},
    )
    assert response.status_code == 200, response.get_json()
    db.session.expire_all()
    assert account.writing_user_id == writer.id
    audit = db.session.query(models.AuditLog).filter_by(
        entity_type="account", entity_id=account.customer_code, operation="update",
    ).one()
    assert json.loads(audit.changes)["writing_user_id"] == {"old": agent.id, "new": writer.id}


@pytest.mark.parametrize("route", ["accounts", "prospects"])
def test_unrelated_edit_does_not_assign_legacy_owner(client, db, make_user, route):
    admin = make_user(is_admin=True)
    account = make_account(db, is_prospect=True)
    response = client.put(
        f"/api/{route}/{account.customer_code}", headers=headers_for(admin),
        json={"notes": "Keep unowned", "version": account.version, "writing_user_id": None},
    )
    assert response.status_code == 200, response.get_json()
    db.session.expire_all()
    assert (account.branch_id, account.brokerage_id, account.writing_user_id) == (None, None, None)


@pytest.mark.parametrize("route", ["accounts", "prospects"])
@pytest.mark.parametrize("case", ["foreign_branch", "wrong_brokerage", "foreign_writer", "missing_writer"])
def test_edits_reject_invalid_ownership_without_partial_save(client, db, make_user, route, case):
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
    response = client.put(
        f"/api/{route}/{account.customer_code}", headers=headers_for(agent),
        json={**fields, "notes": "Must roll back", "version": account.version},
    )
    assert response.status_code == 422, response.get_json()
    db.session.expire_all()
    assert (account.branch_id, account.brokerage_id, account.writing_user_id, account.notes) == (
        branch.id, branch.brokerage_id, agent.id, "Original",
    )
    assert db.session.query(models.AuditLog).filter_by(entity_type="account", operation="update").count() == 0


def test_prospect_rejects_conflicting_writer_aliases(client, db, make_user):
    branch = make_branch(db)
    agent = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id)
    writer = make_user(email="writer@example.com", branch_id=branch.id, brokerage_id=branch.brokerage_id)
    response = client.post("/api/prospects", headers=headers_for(agent), json={
        "name": "Ambiguous", "writing_user_id": agent.id, "assigned_user_id": writer.id,
    })
    assert response.status_code == 422, response.get_json()
    assert db.session.query(models.Account).count() == 0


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
        ProspectAutoQuoteIntakeSchema().load(
            _auto_quote_intake_payload(driver_member_keys=[]),
        )


@pytest.mark.parametrize("carrier,company_name", [
    ("CAA Insurance Company", "CAA"),
    ("JEVCO", "Jevco Insurance Company"),
    ("  caa insurance company  ", "CAA Insurance Company"),
    ("Unica Insurance Inc.", "Unica"),
])
def test_quote_carrier_resolves_unique_company_name(db, carrier, company_name):
    from app.api.policy import _resolve_quote_insurance_company

    company = models.InsuranceCompany(name=company_name)
    db.session.add(company)
    db.session.commit()
    assert _resolve_quote_insurance_company(carrier).id == company.id


@pytest.mark.parametrize("carrier,names", [
    ("CAA", ["CAA Insurance Company", "CAA Insurance Inc."]),
    ("CAA Insurance Company", ["CAA Insurance Company", "caa insurance company"]),
    ("Northbridge Insurance", ["Northbridge General Insurance", "Northbridge Personal Insurance"]),
    ("CAA", ["CAAish Insurance"]),
    ("CAA%", ["CAA Insurance"]),
    ("Insurance Company", ["Insurance Inc."]),
])
def test_quote_carrier_does_not_guess_ambiguous_or_partial_names(db, carrier, names):
    from app.api.policy import _resolve_quote_insurance_company

    db.session.add_all(models.InsuranceCompany(name=name) for name in names)
    db.session.commit()
    assert _resolve_quote_insurance_company(carrier) is None


@pytest.mark.parametrize("carrier,company_name", [
    ("CAA Insurance Company", "CAA"),
    ("JEVCO", "Jevco Insurance Company"),
])
def test_auto_quote_intake_links_parsed_carrier_to_company(
    client, db, test_user, carrier, company_name,
):
    company = models.InsuranceCompany(name=company_name)
    db.session.add(company)
    db.session.commit()
    payload = _auto_quote_intake_payload()
    payload["extracted"]["carrier"] = carrier
    response = client.post(
        "/api/prospects/import-auto-quote", headers=headers_for(test_user), json=payload,
    )
    assert response.status_code == 201, response.get_json()
    assert models.PolicyTerm.query.one().insurance_company_id == company.id
    assert models.AutoPolicy.query.one().insurance_company_id == company.id


def test_auto_quote_intake_accepts_unknown_parser_fields():
    payload = _auto_quote_intake_payload()
    payload["extracted"].update({
        "expiry_date": None, "carrier": None, "premium": None,
        "catalogue_version": None,
    })
    loaded = ProspectAutoQuoteIntakeSchema().load(payload)
    assert loaded["extracted"]["expiry_date"] is None
    assert loaded["extracted"]["premium"] is None


def test_auto_quote_intake_creates_one_member_for_named_insured_and_driver(
    client, db, test_user,
):
    payload = _auto_quote_intake_payload(
        members=[{
            "key": "named", "first_name": "Jordan", "last_name": "Lee",
            "dob": "1990-04-03", "relationship": "Self",
        }],
        driver_member_keys=["named"],
    )
    payload["extracted"].update({
        "expiry_date": None, "carrier": None, "premium": None,
        "drivers": [{
            "first_name": "Jordan", "last_name": "Lee",
            "date_of_birth": "1990-04-03", "relationship": "Self",
        }],
    })
    response = client.post(
        "/api/prospects/import-auto-quote", headers=headers_for(test_user), json=payload,
    )
    assert response.status_code == 201, response.get_json()
    member = models.AccountMember.query.one()
    assert models.PolicyInsured.query.one().member_id == member.id
    assert models.AutoDriver.query.one().member_id == member.id
    assert models.AccountMemberLink.query.one().member_id == member.id
    assert models.PolicyTerm.query.one().premium is None


def test_local_echelon_pdf_creates_prospect_member_and_six_month_quote(
    client, db, test_user,
):
    from app.services.auto_policy.quote_preview import parse_auto_quote_preview

    path = Path(__file__).resolve().parents[1] / "Arianna.pdf"
    if not path.exists():
        pytest.skip("Optional user-provided local PDF is not distributed with the tests.")
    quote = parse_auto_quote_preview(str(path))
    assert len(quote["drivers"]) == 1
    driver = quote["drivers"][0]
    assert quote["insured_name"].casefold() == (
        f'{driver["first_name"]} {driver["last_name"]}'.casefold()
    )
    insurer = models.InsuranceCompany(name="Echelon")
    db.session.add(insurer)
    db.session.commit()
    payload = _auto_quote_intake_payload(
        account_name=quote["insured_name"],
        members=[{
            "key": "named", "first_name": driver["first_name"],
            "last_name": driver["last_name"], "dob": driver["date_of_birth"],
            "relationship": driver["relationship"],
        }],
        driver_member_keys=["named"], extracted=quote,
        start_date=quote["effective_date"], expiry_date=quote["expiry_date"],
        premium=quote["premium"], insurer_name=quote["carrier"],
    )
    response = client.post(
        "/api/prospects/import-auto-quote", headers=headers_for(test_user), json=payload,
    )
    assert response.status_code == 201, response.get_json()
    assert models.Account.query.one().is_prospect is True
    member = models.AccountMember.query.one()
    assert models.PolicyInsured.query.one().member_id == member.id
    assert models.AutoDriver.query.one().member_id == member.id
    policy = models.PolicyTerm.query.one()
    assert policy.insurance_company_id == insurer.id
    assert policy.premium == 6611
    assert policy.start_date == date(2026, 7, 13)
    assert policy.expiry_date == date(2027, 1, 13)
    assert policy.issued_at is None
    assert models.AutoVehicle.query.one().quoted_premium == 6611


def test_auto_quote_intake_creates_prospect_members_quote_and_driver_links(
    client, db, test_user,
):
    response = client.post(
        "/api/prospects/import-auto-quote",
        headers=headers_for(test_user),
        json=_auto_quote_intake_payload(),
    )

    assert response.status_code == 201, response.get_json()
    result = response.get_json()["data"]
    account = db.session.get(models.Account, result["customer_code"])
    policy = db.session.get(models.PolicyTerm, result["policy"]["id"])
    members = models.AccountMember.query.order_by(models.AccountMember.id).all()
    driver = models.AutoDriver.query.one()

    assert account.is_prospect is True
    assert account.name == "Jordan Lee"
    assert policy.expiry_date == date(2025, 2, 28)
    assert policy.issued_at is None
    assert policy.auto_policy_id == result["auto_policy_id"]
    assert models.PolicyInsured.query.one().member_id == members[0].id
    assert driver.member_id == members[1].id
    assert {link.member_id for link in models.AccountMemberLink.query.all()} == {
        member.id for member in members
    }


def test_auto_quote_intake_rolls_back_when_insurer_is_invalid(client, db, test_user):
    response = client.post(
        "/api/prospects/import-auto-quote",
        headers=headers_for(test_user),
        json=_auto_quote_intake_payload(insurance_company_id=999999),
    )

    assert response.status_code == 422, response.get_json()
    assert db.session.query(models.Account).count() == 0
    assert db.session.query(models.AccountMember).count() == 0
    assert db.session.query(models.PolicyTerm).count() == 0
    assert db.session.query(models.AutoPolicy).count() == 0


def test_auto_quote_intake_rejects_account_that_is_no_longer_available(
    client, db, test_user,
):
    response = client.post(
        "/api/prospects/import-auto-quote",
        headers=headers_for(test_user),
        json=_auto_quote_intake_payload(
            existing_customer_code="999999",
            account_name=None,
        ),
    )

    assert response.status_code == 404, response.get_json()
    assert db.session.query(models.Account).count() == 0
    assert db.session.query(models.AccountMember).count() == 0
    assert db.session.query(models.PolicyTerm).count() == 0
