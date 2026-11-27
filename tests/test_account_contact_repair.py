"""Rehearse legacy JSON-null repair only in the run-owned PostgreSQL schema."""

from copy import deepcopy
import json
import stat

from app.validation import DomainValidationError as ValidationError
import pytest
import sqlalchemy as sa

import models
from scripts.repair_account_contacts import apply, main, preview, RepairConflict
from tests.factories import make_account
from scripts import repair_account_contacts as command


@pytest.fixture
def legacy_contacts(db):
    # The current ORM schema disallows the legacy states this command repairs.
    db.session.execute(sa.text("ALTER TABLE account DROP CONSTRAINT ck_account_phones_array"))
    db.session.execute(sa.text("ALTER TABLE account DROP CONSTRAINT ck_account_emails_array"))
    db.session.commit()
    accounts = [make_account(db, notes="Preserve me") for _ in range(3)]
    with db.engine.begin() as connection:
        connection.execute(sa.text(
            "UPDATE account SET phones = 'null'::json, emails = 'null'::json "
            "WHERE customer_code = :code"
        ), {"code": accounts[0].customer_code})
        connection.execute(sa.text(
            "UPDATE account SET phones = 'null'::json, "
            "emails = '[{\"type\":\"work\",\"email\":\"keep@example.com\"}]'::json "
            "WHERE customer_code = :code"
        ), {"code": accounts[1].customer_code})
        connection.execute(sa.text(
            "UPDATE account SET phones = NULL, emails = '[]'::json WHERE customer_code = :code"
        ), {"code": accounts[2].customer_code})
    try:
        yield accounts
    finally:
        db.session.rollback()
        # Clear synthetic legacy rows before restoring fixture schema constraints.
        with db.engine.begin() as connection:
            for name in ("phones", "emails"):
                connection.execute(sa.text(
                    f"UPDATE account SET {name} = '[]'::json WHERE json_typeof({name}) = 'null'"
                ))
                connection.execute(sa.text(
                    f"ALTER TABLE account ADD CONSTRAINT ck_account_{name}_array "
                    f"CHECK ({name} IS NULL OR json_typeof({name}) = 'array')"
                ))


def build_preview(db):
    with db.engine.connect() as connection:
        return preview(connection)


def test_preview_is_read_only_and_distinguishes_storage(db, legacy_contacts):
    with db.engine.begin() as connection:
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        document = preview(connection)
    assert [row["fields"] for row in document["rows"]] == [["phones", "emails"], ["phones"]]
    assert [row["version"] for row in document["rows"]] == [1, 1]
    assert "keep@example.com" not in json.dumps(document)
    assert db.session.query(models.AuditLog).count() == 0


def test_apply_preserves_valid_and_sql_null_contacts_audits_and_reruns(db, legacy_contacts):
    document = build_preview(db)
    with db.engine.begin() as connection:
        result = apply(connection, document, "repair-operator")
    assert result == {"status": "applied", "accounts": 2, "fields": 3}
    db.session.expire_all()
    first, second, untouched = legacy_contacts
    assert first.phones == first.emails == second.phones == []
    assert second.emails == [{"type": "work", "email": "keep@example.com"}]
    assert [row.version for row in legacy_contacts] == [2, 2, 1]
    assert all(row.notes == "Preserve me" for row in legacy_contacts)
    with db.engine.connect() as connection:
        assert connection.execute(sa.text(
            "SELECT phones IS NULL FROM account WHERE customer_code = :code"
        ), {"code": untouched.customer_code}).scalar_one()
    audits = db.session.query(models.AuditLog).all()
    assert len(audits) == 2
    assert all(row.operator == "repair-operator" for row in audits)
    assert json.loads(audits[0].changes)["fields"]["phones"]["old"] == {"storage": "json_null"}
    with db.engine.begin() as connection:
        assert apply(connection, document, "repair-operator")["status"] == "already_applied"
    assert db.session.query(models.AuditLog).count() == 2
    assert build_preview(db)["rows"] == []


@pytest.mark.parametrize("change", ["version", "before_state", "missing"])
def test_late_conflict_rolls_back_earlier_account_and_audit(db, legacy_contacts, change):
    document = build_preview(db)
    code = document["rows"][-1]["customer_code"]
    with db.engine.begin() as connection:
        if change == "missing":
            connection.execute(sa.text("DELETE FROM account WHERE customer_code = :code"), {"code": code})
        elif change == "version":
            connection.execute(sa.text("UPDATE account SET _version = _version + 1 WHERE customer_code = :code"), {"code": code})
        else:
            connection.execute(sa.text("UPDATE account SET phones = '[]'::json WHERE customer_code = :code"), {"code": code})
    with pytest.raises(RepairConflict), db.engine.begin() as connection:
        apply(connection, document, "repair-operator")
    with db.engine.connect() as connection:
        assert connection.execute(sa.text(
            "SELECT json_typeof(phones) FROM account WHERE customer_code = :code"
        ), {"code": document["rows"][0]["customer_code"]}).scalar_one() == "null"
    assert db.session.query(models.AuditLog).count() == 0


def test_wrong_target_and_invalid_manifest_rejected(db, legacy_contacts):
    document = build_preview(db)
    wrong = deepcopy(document)
    wrong["target"]["schema"] = "wrong_schema"
    with pytest.raises(RepairConflict), db.engine.begin() as connection:
        apply(connection, wrong, "repair-operator")
    for bad in (
        {**document, "unexpected": True},
        {**document, "rows": [document["rows"][0], document["rows"][0]]},
        {**document, "rows": [{**document["rows"][0], "fields": ["name"]}]},
    ):
        with pytest.raises(ValidationError), db.engine.begin() as connection:
            apply(connection, bad, "repair-operator")
    with pytest.raises(ValidationError), db.engine.begin() as connection:
        apply(connection, document, " ")


def test_cli_requires_explicit_target(monkeypatch, tmp_path):
    monkeypatch.delenv("REPAIR_DATABASE_URL", raising=False)
    with pytest.raises(SystemExit) as error:
        main(["preview", "--out", str(tmp_path / "preview.json")])
    assert error.value.code == 2


def test_cli_private_preview_approval_and_apply(db, legacy_contacts, monkeypatch, tmp_path):
    monkeypatch.setenv("REPAIR_DATABASE_URL", "postgresql+psycopg://explicit-test-target")
    engine = db.engine
    monkeypatch.setattr(command.sa, "create_engine", lambda *args, **kwargs: engine)
    path = tmp_path / "contacts.json"
    assert main(["preview", "--out", str(path)]) == 0
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    document = json.loads(path.read_text())
    with pytest.raises(FileExistsError):
        main(["preview", "--out", str(path)])
    with pytest.raises(SystemExit):
        main(["apply", "--preview", str(path), "--operator", "test", "--approve-operation", "wrong"])
    assert db.session.query(models.AuditLog).count() == 0
    assert main([
        "apply", "--preview", str(path), "--operator", "test",
        "--approve-operation", document["operation_id"],
    ]) == 0
    assert build_preview(db)["rows"] == []


def test_audit_failure_rolls_back_contact_changes(db, legacy_contacts):
    document = build_preview(db)

    def reject_audit(connection, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO audit_logs"):
            raise RuntimeError("Simulated audit failure")

    sa.event.listen(db.engine, "before_cursor_execute", reject_audit)
    try:
        with pytest.raises(RuntimeError, match="audit failure"), db.engine.begin() as connection:
            apply(connection, document, "repair-operator")
    finally:
        sa.event.remove(db.engine, "before_cursor_execute", reject_audit)
    assert len(build_preview(db)["rows"]) == 2
    assert db.session.query(models.AuditLog).count() == 0
