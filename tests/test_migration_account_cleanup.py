"""Rehearse the one-off cleanup SQL with synthetic records, never production."""

from datetime import date
from pathlib import Path

import pytest
import sqlalchemy as sa

import models


SQL = Path(__file__).resolve().parents[1] / "docs/archive/design_review/delete_migration_error_accounts.sql"
SCOPE = [
    ("188015", 2, 235), ("261689", 1, 5), ("425641", 1, 1),
    ("467391", 2, 11), ("509969", 2, 314), ("688675", 2, 6),
    ("842254", 2, 14), ("868903", 6, 289), ("888887", 3, 275),
]


@pytest.fixture
def cleanup_copy(db, make_user):
    user = make_user()
    user_id = user.id
    with db.engine.begin() as connection:
        for code, version, link_id in SCOPE:
            connection.execute(sa.insert(models.Account.__table__).values(
                customer_code=code, name="Synthetic migration error", _version=version,
            ))
            member_id = 295 if code == "868903" else link_id + 1000
            connection.execute(sa.insert(models.AccountMember.__table__).values(id=member_id))
            connection.execute(sa.insert(models.AccountMemberLink.__table__).values(
                id=link_id, customer_code=code, member_id=member_id,
                member_type="insured", is_primary=False,
            ))
        connection.execute(sa.insert(models.Policy.__table__).values(
            id=358, client_customer_code="868903",
        ))
        connection.execute(sa.insert(models.AutoPolicy.__table__).values(
            id=64, policy_number="SYNTHETIC", insured_name="Synthetic",
            start_date=date(2026, 1, 1), client_customer_code="868903",
        ))
        connection.execute(sa.insert(models.PolicyTerm.__table__).values(
            id=643, policy_id=358, client_customer_code="868903",
            policy_number="SYNTHETIC", start_date=date(2026, 1, 1),
            policy_status="pending", auto_policy_id=64,
        ))
        connection.execute(sa.update(models.Policy.__table__).where(
            models.Policy.id == 358,
        ).values(current_term_id=643))
        connection.execute(sa.update(models.AutoPolicy.__table__).where(
            models.AutoPolicy.id == 64,
        ).values(linked_policy_id=643))
        connection.execute(sa.insert(models.PolicyInsured.__table__).values(
            policy_id=643, member_id=295,
        ))
        connection.execute(sa.insert(models.DocumentCategory.__table__).values(id=1, name="Test"))
        for record_id in (37, 38, 39):
            connection.execute(sa.insert(models.Document.__table__).values(
                id=record_id, client_customer_code="842254", document_category_id=1,
                document_type="test", filename="synthetic.txt", stored_filename="synthetic.txt",
                file_path="/synthetic/not-a-real-file",
            ))
        for record_id in (20, 21, 22, 541):
            connection.execute(sa.insert(models.ClientActivity.__table__).values(
                id=record_id, client_customer_code="868903" if record_id == 541 else "842254",
                activity_type="manual", title="Synthetic activity",
            ))
        connection.execute(sa.insert(models.GoogleContact.__table__).values(
            id=403, user_id=user_id, google_resource_name="people/synthetic",
            matched_client_id="467391", matched_member_id=1011, match_status="approved",
        ))
        # A surviving Account sharing the Member from the deleted Account.
        connection.execute(sa.insert(models.Account.__table__).values(
            customer_code="999999", name="Keep this Account",
        ))
        connection.execute(sa.insert(models.AccountMemberLink.__table__).values(
            id=9999, customer_code="999999", member_id=1314, member_type="insured", is_primary=False,
        ))
        schema = connection.execute(sa.text("SELECT current_schema()")).scalar_one()
    return schema


def run_cleanup(db, schema, commit=False):
    sql = SQL.read_text().replace("public.", f'"{schema}".')
    if commit:
        assert sql.endswith("ROLLBACK;\n")
        sql = sql[:-len("ROLLBACK;\n")] + "COMMIT;\n"
    with db.engine.connect() as connection:
        connection.exec_driver_sql(sql)


def test_default_cleanup_is_rollback_only(db, cleanup_copy):
    run_cleanup(db, cleanup_copy)
    assert db.session.query(models.Account).count() == 10
    assert db.session.query(models.Document).count() == 3
    assert db.session.query(models.AuditLog).count() == 0


def test_cleanup_preserves_members_google_and_unrelated_account(db, cleanup_copy):
    run_cleanup(db, cleanup_copy, commit=True)
    assert db.session.query(models.Account).count() == 1
    assert db.session.query(models.Account).one().customer_code == "999999"
    assert db.session.query(models.AccountMember).count() == 9
    assert db.session.query(models.AccountMemberLink).count() == 1
    assert db.session.query(models.Document).count() == 0
    assert db.session.query(models.ClientActivity).count() == 0
    assert db.session.query(models.PolicyTerm).count() == 0
    assert db.session.query(models.AutoPolicy).count() == 0
    google = db.session.get(models.GoogleContact, 403)
    assert google.matched_client_id is None
    assert google.matched_member_id == 1011
    assert google.match_status == "approved"
    assert db.session.query(models.AuditLog).count() == 30


def test_changed_scope_aborts_cleanup(db, cleanup_copy):
    with db.engine.begin() as connection:
        connection.execute(sa.text("UPDATE account SET _version = _version + 1 WHERE customer_code = '188015'"))
    with pytest.raises(sa.exc.DBAPIError, match="version changed"):
        run_cleanup(db, cleanup_copy, commit=True)
    assert db.session.query(models.Account).count() == 10
    assert db.session.query(models.Document).count() == 3
    assert db.session.query(models.AuditLog).count() == 0


@pytest.mark.parametrize("dependency", ["financial", "external_document", "extra_link"])
def test_unexpected_dependencies_abort_cleanup(db, cleanup_copy, dependency):
    with db.engine.begin() as connection:
        if dependency == "financial":
            connection.execute(sa.insert(models.BillingLedger.__table__).values(
                policy_id=643, entry_type="COMMISSION_RECEIVED",
                amount=1, entry_date=date(2026, 1, 1),
            ))
        elif dependency == "external_document":
            connection.execute(sa.insert(models.ClientActivity.__table__).values(
                id=600, client_customer_code="999999", related_document_id=37,
                activity_type="manual", title="Must preserve",
            ))
        else:
            connection.execute(sa.insert(models.AccountMemberLink.__table__).values(
                id=9998, customer_code="188015", member_id=1314,
                member_type="contact", is_primary=False,
            ))
    with pytest.raises(sa.exc.DBAPIError):
        run_cleanup(db, cleanup_copy, commit=True)
    assert db.session.query(models.Account).count() == 10
    assert db.session.query(models.Document).count() == 3
    assert db.session.query(models.AuditLog).count() == 0
