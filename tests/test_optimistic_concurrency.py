"""Database-level version predicates, independent of optional HTTP checks."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
import sqlalchemy as sa
from flask import Flask
from flask_migrate import downgrade, upgrade
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

import models
from app.extensions import db as application_db, migrate
from app.api.schemas import AccountMemberSchema
from app.utils.core.optimistic_locking import check_version, increment_version
from tests.factories import make_account, make_auto_policy, make_home_policy, make_member, make_policy
from tests.db_support import temporary_database
from tests.schema_baseline import restore_baseline
from tests.test_financial_history import commissioned


@pytest.fixture(params=["account", "member", "term", "auto", "home", "commercial"])
def versioned_row(request, db):
    if request.param == "account":
        row = make_account(db)
        field = "notes"
    elif request.param == "member":
        row = make_member(db, make_account(db))
        field = "notes"
    elif request.param == "term":
        row = make_policy(db)
        field = "policy_number"
    elif request.param == "auto":
        row = make_auto_policy(db)
        field = "policy_number"
    elif request.param == "home":
        row = make_home_policy(db)
        field = "policy_number"
    else:
        row = models.CommercialPolicyCoverage()
        db.session.add(row)
        db.session.commit()
        field = "description_of_operations"
    return type(row), sa.inspect(row).identity[0], field


@pytest.mark.parametrize("manual_increment", [False, True])
def test_stale_update_is_rejected_by_database(db, versioned_row, manual_increment):
    model, identity, field = versioned_row
    with Session(db.engine) as first, Session(db.engine) as second:
        left, right = first.get(model, identity), second.get(model, identity)
        version = left.version
        check_version(left, version)
        check_version(right, version)
        setattr(left, field, "first")
        if manual_increment:
            increment_version(left)
        first.commit()
        assert left.version > version
        setattr(right, field, "second")
        if manual_increment:
            increment_version(right)
        with pytest.raises(StaleDataError):
            second.commit()
        second.rollback()
    db.session.expire_all()
    assert getattr(db.session.get(model, identity), field) == "first"


def test_stale_delete_rolls_back_entire_transaction(db, versioned_row):
    model, identity, field = versioned_row
    unrelated = make_account(db, notes="unchanged")
    with Session(db.engine) as first, Session(db.engine) as second:
        left, right = first.get(model, identity), second.get(model, identity)
        setattr(left, field, "retained")
        first.commit()
        second.get(models.Account, unrelated.customer_code).notes = "must roll back"
        second.delete(right)
        with pytest.raises(StaleDataError):
            second.commit()
        second.rollback()
    db.session.expire_all()
    assert getattr(db.session.get(model, identity), field) == "retained"
    assert unrelated.notes == "unchanged"


def test_simultaneous_same_version_writes_have_one_winner(db, versioned_row):
    model, identity, field = versioned_row
    engine, barrier = db.engine, Barrier(2)

    def write(value):
        with Session(engine) as session:
            row = session.get(model, identity)
            expected = row.version
            check_version(row, expected)
            setattr(row, field, value)
            barrier.wait(timeout=10)
            try:
                session.commit()
            except StaleDataError:
                session.rollback()
                return "conflict"
            return value

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(write, value) for value in ("first", "second")]
        outcomes = [future.result(timeout=15) for future in futures]
    assert outcomes.count("conflict") == 1
    winner = next(outcome for outcome in outcomes if outcome != "conflict")
    db.session.expire_all()
    assert getattr(db.session.get(model, identity), field) == winner


def test_member_schema_exposes_opaque_read_only_version(db):
    member = make_member(db, make_account(db))
    schema = AccountMemberSchema()
    assert schema.dump(member)["version"] == member.version
    assert schema.fields["version"].dump_only


def test_prospect_conversion_returns_updated_account_version(asgi_client, auth_headers, db, test_user):
    account = make_account(
        db,
        is_prospect=True,
        branch_id=test_user.branch_id,
        brokerage_id=test_user.brokerage_id,
    )
    expected_version = account.version

    response = asgi_client.post(
        f"/api/prospects/{account.customer_code}/convert",
        headers=auth_headers,
        json={"version": expected_version},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    db.session.refresh(account)
    assert body["version"] == account.version
    assert body["version"] > expected_version


def test_noop_flush_does_not_increment_version(db, versioned_row):
    model, identity, field = versioned_row
    row = db.session.get(model, identity)
    version = row.version
    setattr(row, field, getattr(row, field))
    db.session.commit()
    assert row.version == version


@pytest.mark.parametrize("operation", ["account", "member", "policy", "issue", "revert", "action", "insureds", "google"])
def test_http_mapper_conflicts_return_409_and_roll_back(client, asgi_client, db, commissioned, monkeypatch, operation):
    term, _, operator, headers = commissioned
    account = db.session.get(models.Account, term.client_customer_code)
    member = make_member(db, account)
    before = (account.notes, member.notes, term.policy_number, account.version, member.version, term.version)

    def conflict(*args, **kwargs):
        account.notes = member.notes = "must roll back"
        term.policy_number = "must-roll-back"
        raise StaleDataError("Injected failed version predicate")

    method, payload = "post", {}
    use_asgi = False
    if operation == "account":
        monkeypatch.setattr("app.routers.accounts.update_account", conflict)
        path, method, payload = f"/api/accounts/{account.customer_code}", "put", {
            "notes": "editing", "version": account.version,
        }
        use_asgi = True
    elif operation in {"member", "google"}:
        monkeypatch.setattr("app.services.member_service.update_profile", conflict)
        path, method, payload = f"/api/members/{member.id}", "put", {
            "notes": "editing", "version": member.version,
        }
        if operation == "member":
            use_asgi = True
        if operation == "google":
            contact = models.GoogleContact(
                user_id=operator.id, google_resource_name="people/version",
                match_status="approved", matched_client_id=account.customer_code, matched_member_id=member.id,
            )
            db.session.add(contact)
            db.session.commit()
            path, payload = f"/api/google-contacts/{contact.id}/sync-update", {
                "app": {"notes": "editing", "member_version": member.version},
            }
    elif operation == "policy":
        monkeypatch.setattr("app.services.policy.policy_edit_service.update_policy", conflict)
        path, method, payload = f"/api/policies/{term.id}", "put", {
            "policy_number": "editing", "version": term.version,
        }
    elif operation == "insureds":
        monkeypatch.setattr("app.services.policy.policy_insured_service.replace_policy_insureds", conflict)
        path, method, payload = f"/api/policies/{term.id}/insureds", "put", {
            "member_ids": [member.id], "version": term.version,
        }
    else:
        action = {"issue": "issue", "revert": "revert_to_quote", "action": "perform_action"}[operation]
        monkeypatch.setattr(f"app.services.policy.policy_lifecycle_service.PolicyLifecycleService.{action}", conflict)
        suffix = {"issue": "issue", "revert": "revert-to-quote", "action": "actions"}[operation]
        path = f"/api/policies/{term.id}/{suffix}"
        payload = {"version": term.version}
        if operation == "action":
            payload.update({"action": "policy_change", "start_date": "2026-02-01", "premium": 100})
    if use_asgi:
        response = getattr(asgi_client, method)(path, headers=headers, json=payload)
        body = response.json()
    else:
        response = getattr(client, method)(path, headers=headers, json=payload)
        body = response.get_json()
    assert response.status_code == 409, body
    assert body["error"] == "Version conflict"
    assert body["success"] is False
    db.session.expire_all()
    account = db.session.get(models.Account, account.customer_code)
    member = db.session.get(models.AccountMember, member.id)
    term = db.session.get(models.PolicyTerm, term.id)
    assert (account.notes, member.notes, term.policy_number, account.version, member.version, term.version) == before


def test_member_version_migration_preserves_profiles_and_references():
    migrations = str(Path(__file__).resolve().parents[1] / "migrations")
    with temporary_database() as url:
        app = Flask(__name__)
        app.config["SQLALCHEMY_DATABASE_URI"] = url
        application_db.init_app(app)
        migrate.init_app(app, application_db, directory=migrations)
        with app.app_context():
            try:
                restore_baseline(application_db.engine)
                upgrade(directory=migrations, revision="drop_marketing_module_001")
                with application_db.engine.begin() as connection:
                    connection.execute(sa.text(
                        "INSERT INTO account (customer_code, name, _version) "
                        "VALUES ('445566', 'Migration profile', 1)"
                    ))
                    member_id = connection.execute(sa.text(
                        "INSERT INTO account_members (first_name, notes, addresses, is_primary, created_at, updated_at) "
                        "VALUES ('Keep', 'Original notes', '[]', false, now(), now()) RETURNING id"
                    )).scalar_one()
                    connection.execute(sa.text(
                        "INSERT INTO account_member_links (customer_code, member_id, member_type, is_primary, created_at, updated_at) "
                        "VALUES ('445566', :member_id, 'insured', false, now(), now())"
                    ), {"member_id": member_id})
                references = sa.inspect(application_db.engine).get_foreign_keys("account_member_links")
                upgrade(directory=migrations, revision="member_version_001")
                columns = {column["name"]: column for column in sa.inspect(application_db.engine).get_columns("account_members")}
                assert columns["_version"]["nullable"] is False
                assert columns["_version"]["default"] is None
                assert sa.inspect(application_db.engine).get_foreign_keys("account_member_links") == references
                with Session(application_db.engine) as first, Session(application_db.engine) as second:
                    left = first.get(models.AccountMember, member_id)
                    right = second.get(models.AccountMember, member_id)
                    assert left.version == right.version == 1
                    assert left.first_name == "Keep" and left.notes == "Original notes" and left.addresses == []
                    left.notes = "Retained update"
                    first.commit()
                    right.notes = "Stale overwrite"
                    with pytest.raises(StaleDataError):
                        second.commit()
                    second.rollback()
                downgrade(directory=migrations, revision="drop_marketing_module_001")
                assert "_version" not in {
                    column["name"] for column in sa.inspect(application_db.engine).get_columns("account_members")
                }
                with application_db.engine.connect() as connection:
                    assert connection.execute(sa.text(
                        "SELECT notes FROM account_members WHERE id = :member_id"
                    ), {"member_id": member_id}).scalar_one() == "Retained update"
                    assert connection.execute(sa.text(
                        "SELECT member_id FROM account_member_links"
                    )).scalar_one() == member_id
                upgrade(directory=migrations, revision="member_version_001")
                with Session(application_db.engine) as session:
                    assert session.get(models.AccountMember, member_id).version == 1
            finally:
                application_db.session.remove()
                application_db.engine.dispose()
