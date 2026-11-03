"""Verify metadata invariants and the data-preserving baseline-to-head upgrade."""

from datetime import date
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from flask import Flask
from flask_migrate import check, downgrade, upgrade

import models
from app.extensions import db, include_migration_object, migrate
from tests.db_support import temporary_database
from tests.schema_baseline import baseline_snapshot, fingerprint, restore_baseline


MIGRATIONS = str(Path(__file__).resolve().parents[1] / "migrations")
HEAD = "schema_index_names_001"
TRANSACTION_REFERENCES = (
    (models.AutoChangeLog, "linked_policy_event_id"),
    (models.BillingLedger, "policy_event_id"),
    (models.CommercialCoverageChangeLog, "linked_policy_event_id"),
    (models.HomePolicyChangeLog, "linked_policy_event_id"),
    (models.StatementItem, "policy_event_id"),
)


@pytest.fixture(scope="module", params=["orm", "migrated"])
def reconciled_engine(request):
    with temporary_database() as url:
        application = Flask(__name__)
        application.config["SQLALCHEMY_DATABASE_URI"] = url
        db.init_app(application)
        migrate.init_app(application, db, directory=MIGRATIONS)
        with application.app_context():
            try:
                if request.param == "orm":
                    db.create_all()
                else:
                    restore_baseline(db.engine)
                    upgrade(directory=MIGRATIONS)
                yield db.engine
            finally:
                db.session.remove()
                db.engine.dispose()


@pytest.fixture
def connection(reconciled_engine):
    with reconciled_engine.connect() as connection:
        transaction = connection.begin()
        try:
            yield connection
        finally:
            transaction.rollback()


def insert_id(connection, model, **values):
    return connection.execute(
        model.__table__.insert().values(**values).returning(model.id),
    ).scalar_one()


@pytest.fixture
def policy_context(connection):
    connection.execute(models.Account.__table__.insert().values(
        customer_code="112233", name="Synthetic reconciliation account",
    ))
    identity = insert_id(connection, models.Policy, client_customer_code="112233")
    return identity


def insert_term(connection, identity, number, active=True):
    return insert_id(
        connection, models.PolicyTerm, client_customer_code="112233",
        policy_id=identity, policy_number=number, start_date=date(2026, 1, 1),
        is_active=active,
    )


def test_one_active_term_per_identity_allows_inactive_history(connection, policy_context):
    insert_term(connection, policy_context, "FIRST")
    with pytest.raises(sa.exc.IntegrityError) as error:
        with connection.begin_nested():
            insert_term(connection, policy_context, "DIFFERENT")
    assert error.value.orig.diag.constraint_name == "ix_policy_unique_active_identity"
    insert_term(connection, policy_context, "FIRST", active=False)
    insert_term(connection, policy_context, "FIRST", active=False)


def test_active_policy_number_uniqueness_spans_identities(connection, policy_context):
    insert_term(connection, policy_context, "SHARED")
    other_identity = insert_id(connection, models.Policy, client_customer_code="112233")
    with pytest.raises(sa.exc.IntegrityError) as error:
        with connection.begin_nested():
            insert_term(connection, other_identity, "SHARED")
    assert error.value.orig.diag.constraint_name == "ix_policy_unique_active_policy_number"
    insert_term(connection, other_identity, "SHARED", active=False)


def test_coverage_uniqueness_allows_unlinked_drafts(connection, policy_context):
    term = insert_term(connection, policy_context, "COVERAGE")
    insert_id(connection, models.CommercialPolicyCoverage, policy_id=term)
    with pytest.raises(sa.exc.IntegrityError) as error:
        with connection.begin_nested():
            insert_id(connection, models.CommercialPolicyCoverage, policy_id=term)
    assert error.value.orig.diag.constraint_name == "commercial_policy_coverage_policy_id_key"
    insert_id(connection, models.CommercialPolicyCoverage)
    insert_id(connection, models.CommercialPolicyCoverage)


@pytest.mark.parametrize("model,column", TRANSACTION_REFERENCES)
def test_transaction_deletion_requires_explicit_reference_cleanup(
    connection, policy_context, model, column,
):
    term = insert_term(connection, policy_context, "REFERENCED")
    event = insert_id(
        connection, models.PolicyTransaction, policy_id=term, transaction_type="PCH",
    )
    values = {column: event}
    if model is models.BillingLedger:
        values.update(
            policy_id=term, entry_type="COMMISSION_EARNED",
            amount=125, entry_date=date(2026, 1, 1),
        )
    elif model is models.StatementItem:
        insurer = insert_id(connection, models.InsuranceCompany, name="Synthetic insurer")
        statement = insert_id(
            connection, models.InsurerStatement,
            insurance_company_id=insurer, statement_month="2026-01",
        )
        values.update(statement_id=statement, raw_policy_number="REFERENCED", raw_commission=125)
    elif model is models.CommercialCoverageChangeLog:
        coverage = insert_id(connection, models.CommercialPolicyCoverage, policy_id=term)
        values.update(coverage_id=coverage, effective_date=date(2026, 1, 1))
    else:
        shell_model = models.AutoPolicy if model is models.AutoChangeLog else models.HomePolicy
        shell = insert_id(
            connection, shell_model, policy_number="REFERENCED",
            insured_name="Synthetic insured", start_date=date(2026, 1, 1),
        )
        shell_column = "auto_policy_id" if model is models.AutoChangeLog else "home_policy_id"
        values.update({shell_column: shell, "effective_date": date(2026, 1, 1)})
    reference = insert_id(connection, model, **values)
    with pytest.raises(sa.exc.IntegrityError) as error:
        with connection.begin_nested():
            connection.execute(models.PolicyTransaction.__table__.delete().where(
                models.PolicyTransaction.id == event,
            ))
    assert error.value.orig.diag.constraint_name == f"{model.__tablename__}_{column}_fkey"
    table = model.__table__
    assert connection.execute(sa.select(table.c[column]).where(table.c.id == reference)).scalar_one() == event
    connection.execute(table.update().where(table.c.id == reference).values({column: None}))
    connection.execute(models.PolicyTransaction.__table__.delete().where(
        models.PolicyTransaction.id == event,
    ))
    assert connection.execute(sa.select(table.c.id).where(table.c.id == reference)).scalar_one() == reference


def test_comparison_does_not_hide_unexpected_application_tables(connection):
    connection.execute(sa.text("CREATE TABLE unexpected_app_table (id integer PRIMARY KEY)"))
    context = MigrationContext.configure(connection, opts={
        "compare_type": True, "include_object": include_migration_object,
    })
    diffs = compare_metadata(context, db.metadata)
    assert len(diffs) == 1
    assert diffs[0][0] == "remove_table"
    assert diffs[0][1].name == "unexpected_app_table"


def test_session_exclusion_is_scoped_to_reflected_extension_table():
    application = Flask(__name__)
    application.config["SESSION_SQLALCHEMY_TABLE"] = "custom_sessions"
    with application.app_context():
        assert not include_migration_object(None, "custom_sessions", "table", True, None)
        assert include_migration_object(None, "sessions", "table", True, None)
        assert include_migration_object(None, "custom_sessions", "column", True, None)
        assert include_migration_object(None, "custom_sessions", "table", False, None)
        assert include_migration_object(None, "custom_sessions", "table", True, object())


def index_catalog(connection):
    return connection.execute(sa.text("""
        SELECT c.oid, c.relname, i.indrelid, i.indisunique, i.indisvalid,
               i.indkey::text, pg_get_expr(i.indpred, i.indrelid)
        FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' ORDER BY c.oid
    """)).all()


def test_upgrade_downgrade_preserves_indexes_catalog_and_rows():
    with temporary_database() as url:
        application = Flask(__name__)
        application.config["SQLALCHEMY_DATABASE_URI"] = url
        db.init_app(application)
        migrate.init_app(application, db, directory=MIGRATIONS)
        with application.app_context():
            try:
                restore_baseline(db.engine)
                with db.engine.begin() as connection:
                    connection.execute(sa.text(
                        "INSERT INTO account (customer_code, name, notes, _version) "
                        "VALUES ('445566', 'Synthetic round-trip', 'Keep these notes', 1)"
                    ))
                    connection.execute(sa.text(
                        "INSERT INTO sessions (session_id, data) VALUES ('synthetic', :data)"
                    ), {"data": b"synthetic-session-only"})
                    original = index_catalog(connection)
                    source_fingerprint = fingerprint(connection)
                upgrade(directory=MIGRATIONS, revision=HEAD)
                with db.engine.connect() as connection:
                    upgraded = index_catalog(connection)
                    assert len(upgraded) == len(original)
                    # Every physical index and definition survives; only names differ.
                    assert [tuple(r[:1]) + tuple(r[2:]) for r in upgraded] == [
                        tuple(r[:1]) + tuple(r[2:]) for r in original
                    ]
                    assert sum(before[1] != after[1] for before, after in zip(original, upgraded)) == 18
                    assert connection.execute(sa.text(
                        "SELECT version_num FROM alembic_version"
                    )).scalar_one() == HEAD
                downgrade(directory=MIGRATIONS, revision=baseline_snapshot()[0]["revision"])
                with db.engine.connect() as connection:
                    assert index_catalog(connection) == original
                    assert fingerprint(connection) == source_fingerprint
                    assert connection.execute(sa.text(
                        "SELECT notes FROM account WHERE customer_code = '445566'"
                    )).scalar_one() == "Keep these notes"
                    assert connection.execute(sa.text(
                        "SELECT data FROM sessions WHERE session_id = 'synthetic'"
                    )).scalar_one() == b"synthetic-session-only"
                upgrade(directory=MIGRATIONS, revision=HEAD)
                with db.engine.connect() as connection:
                    assert index_catalog(connection) == upgraded
                # Later migrations may intentionally remove retired tables.
                # Verify current metadata separately from rename-only OID safety.
                upgrade(directory=MIGRATIONS)
                check(directory=MIGRATIONS)
            finally:
                db.session.remove()
                db.engine.dispose()
