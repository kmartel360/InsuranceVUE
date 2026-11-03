"""Verify the captured schema, not ORM-created substitutes for its constraints."""

import hashlib
import json

import pytest
import sqlalchemy as sa

from tests import schema_baseline
from tests.db_support import temporary_database


def test_snapshot_contains_no_business_data():
    manifest, sql = schema_baseline.baseline_snapshot()
    assert manifest["data_included"] is False
    assert manifest["revision"] == "drop_client_quotes_001"
    assert "\nCOPY " not in sql
    assert "\nINSERT INTO " not in sql
    assert "SELECT pg_catalog.setval(" not in sql
    assert sql.count("\nCREATE TABLE ") == manifest["table_count_including_alembic"]


def test_snapshot_rejects_modified_sql(tmp_path, monkeypatch):
    original = json.loads(schema_baseline.MANIFEST.read_text())
    path = tmp_path / original["schema_file"]
    path.write_text("-- modified\n")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(original))
    monkeypatch.setattr(schema_baseline, "MANIFEST", manifest)
    with pytest.raises(ValueError, match="checksum mismatch"):
        schema_baseline.baseline_snapshot()


def test_snapshot_rejects_unexpected_psql_commands(tmp_path, monkeypatch):
    sql = "\\include unexpected.sql\n"
    manifest = json.loads(schema_baseline.MANIFEST.read_text())
    manifest["sha256"] = hashlib.sha256(sql.encode()).hexdigest()
    (tmp_path / manifest["schema_file"]).write_text(sql)
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest))
    monkeypatch.setattr(schema_baseline, "MANIFEST", path)
    with pytest.raises(ValueError, match="Unexpected psql command"):
        schema_baseline.baseline_snapshot()


def test_restore_rejects_other_servers_before_connecting(monkeypatch):
    root = sa.URL.create(
        "postgresql+psycopg", username="insurance_test", password="synthetic-only",
        host="127.0.0.1", port=6432, database="insurance_test",
    )
    monkeypatch.setenv("TEST_DATABASE_URL", root.render_as_string(hide_password=False))
    engine = sa.create_engine(root.set(host="192.0.2.1", database="pytest_" + "a" * 32))
    try:
        with pytest.raises(ValueError, match="guarded disposable server"):
            schema_baseline.restore_baseline(engine)
    finally:
        engine.dispose()


@pytest.fixture(scope="module")
def baseline_engine():
    with temporary_database() as url:
        engine = sa.create_engine(url)
        try:
            schema_baseline.restore_baseline(engine)
            yield engine
        finally:
            engine.dispose()


def test_restored_schema_matches_source_and_has_only_revision_data(baseline_engine):
    manifest, _ = schema_baseline.baseline_snapshot()
    with baseline_engine.connect() as connection:
        assert schema_baseline.fingerprint(connection) == (
            manifest["source_schema_fingerprint"], manifest["source_catalog_entries"],
        )
        assert connection.execute(sa.text(
            "SELECT version_num FROM public.alembic_version"
        )).scalars().all() == [manifest["revision"]]
        tables = sa.inspect(connection).get_table_names(schema="public")
        quote = connection.dialect.identifier_preparer.quote
        for table in tables:
            if table != "alembic_version":
                assert connection.execute(sa.text(
                    f"SELECT count(*) FROM public.{quote(table)}"
                )).scalar_one() == 0


def test_restore_refuses_existing_database_without_changing_it(baseline_engine):
    with pytest.raises(ValueError, match="fresh, empty"):
        schema_baseline.restore_baseline(baseline_engine)
    with baseline_engine.connect() as connection:
        assert connection.execute(sa.text(
            "SELECT count(*) FROM public.alembic_version"
        )).scalar_one() == 1


def test_migration_only_active_identity_constraint_is_enforced(baseline_engine):
    with baseline_engine.connect() as connection:
        transaction = connection.begin()
        try:
            connection.execute(sa.text(
                "INSERT INTO public.account (customer_code, name, _version) "
                "VALUES ('112233', 'Synthetic baseline test', 1)"
            ))
            identity = connection.execute(sa.text(
                "INSERT INTO public.policy (client_customer_code) VALUES ('112233') RETURNING id"
            )).scalar_one()
            insert = sa.text(
                "INSERT INTO public.policy_term "
                "(client_customer_code, policy_id, policy_number, start_date, is_active, "
                "policy_status, renewal_status, billing_type, _version) "
                "VALUES ('112233', :identity, :number, '2026-01-01', true, "
                "'active', 'pending', 'company_bill', 1) RETURNING id"
            )
            term = connection.execute(insert, {"identity": identity, "number": "BASELINE-FIRST"}).scalar_one()
            connection.execute(sa.text(
                "UPDATE public.policy SET current_term_id = :term WHERE id = :identity"
            ), {"term": term, "identity": identity})
            with pytest.raises(sa.exc.IntegrityError) as error:
                with connection.begin_nested():
                    connection.execute(insert, {"identity": identity, "number": "BASELINE-SECOND"})
            assert error.value.orig.diag.constraint_name == "ix_policy_unique_active_identity"
            assert connection.execute(sa.text(
                "SELECT current_term_id FROM public.policy WHERE id = :identity"
            ), {"identity": identity}).scalar_one() == term
        finally:
            transaction.rollback()
