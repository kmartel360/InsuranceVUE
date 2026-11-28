"""Verify metadata invariants and the data-preserving baseline-to-head upgrade."""

from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic import command as alembic_command
from alembic.autogenerate import compare_metadata
from alembic.config import Config as AlembicConfig
from alembic.migration import MigrationContext

from app.config import get_runtime_config
from app.extensions import db, include_migration_object
from tests.db_support import temporary_database
from tests.schema_baseline import baseline_snapshot, fingerprint, restore_baseline

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
HEAD = "schema_index_names_001"


def _alembic_cfg(engine):
    cfg = AlembicConfig(str(MIGRATIONS / "alembic.ini"))
    cfg.set_main_option("script_location", str(MIGRATIONS))
    cfg.attributes["engine"] = engine
    return cfg


@pytest.fixture(scope="module", params=["orm", "migrated"])
def reconciled_engine(request):
    with temporary_database() as url:
        engine = sa.create_engine(url)
        try:
            if request.param == "orm":
                db.metadata.create_all(bind=engine)
            else:
                restore_baseline(engine)
                alembic_command.upgrade(_alembic_cfg(engine), "head")
            yield engine
        finally:
            engine.dispose()


@pytest.fixture
def connection(reconciled_engine):
    with reconciled_engine.connect() as connection:
        transaction = connection.begin()
        try:
            yield connection
        finally:
            transaction.rollback()


def test_comparison_does_not_hide_unexpected_application_tables(connection):
    connection.execute(sa.text("CREATE TABLE unexpected_app_table (id integer PRIMARY KEY)"))
    context = MigrationContext.configure(connection, opts={
        "compare_type": True, "include_object": include_migration_object,
    })
    diffs = compare_metadata(context, db.metadata)
    assert len(diffs) == 1
    assert diffs[0][0] == "remove_table"
    assert diffs[0][1].name == "unexpected_app_table"


def test_session_exclusion_is_scoped_to_reflected_extension_table(monkeypatch):
    monkeypatch.setitem(get_runtime_config(), "SESSION_SQLALCHEMY_TABLE", "custom_sessions")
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
        engine = sa.create_engine(url)
        cfg = _alembic_cfg(engine)
        try:
            restore_baseline(engine)
            with engine.begin() as connection:
                connection.execute(sa.text(
                    "INSERT INTO account (customer_code, name, notes, _version) "
                    "VALUES ('445566', 'Synthetic round-trip', 'Keep these notes', 1)"
                ))
                connection.execute(sa.text(
                    "INSERT INTO sessions (session_id, data) VALUES ('synthetic', :data)"
                ), {"data": b"synthetic-session-only"})
                original = index_catalog(connection)
                source_fingerprint = fingerprint(connection)
            alembic_command.upgrade(cfg, HEAD)
            with engine.connect() as connection:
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
            alembic_command.downgrade(cfg, baseline_snapshot()[0]["revision"])
            with engine.connect() as connection:
                assert index_catalog(connection) == original
                assert fingerprint(connection) == source_fingerprint
                assert connection.execute(sa.text(
                    "SELECT notes FROM account WHERE customer_code = '445566'"
                )).scalar_one() == "Keep these notes"
                assert connection.execute(sa.text(
                    "SELECT data FROM sessions WHERE session_id = 'synthetic'"
                )).scalar_one() == b"synthetic-session-only"
            alembic_command.upgrade(cfg, HEAD)
            with engine.connect() as connection:
                assert index_catalog(connection) == upgraded
            # Later migrations may intentionally remove retired tables.
            # Verify current metadata separately from rename-only OID safety.
            alembic_command.upgrade(cfg, "head")
            alembic_command.check(cfg)
        finally:
            engine.dispose()
