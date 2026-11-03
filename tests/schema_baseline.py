"""Verify and restore the immutable remote schema snapshot on a fresh test DB."""

import hashlib
import json
from pathlib import Path

import sqlalchemy as sa

from tests.db_support import schema_sql, test_database_url

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "migrations/baselines/20261102_drop_client_quotes_001.json"
FINGERPRINT = Path(__file__).with_name("schema_fingerprint.sql")


def baseline_snapshot():
    manifest = json.loads(MANIFEST.read_text())
    if manifest["format_version"] != 1:
        raise ValueError("Unsupported baseline manifest format.")
    path = MANIFEST.parent / manifest["schema_file"]
    if path.parent.resolve() != MANIFEST.parent.resolve():
        raise ValueError("Baseline schema file must be inside the baseline directory.")
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != manifest["sha256"]:
        raise ValueError("Baseline checksum mismatch; refusing to restore modified SQL.")
    statements = []
    for line in content.decode("utf-8").splitlines():
        if line.startswith("\\"):
            if line.split()[0] not in ("\\restrict", "\\unrestrict"):
                raise ValueError("Unexpected psql command in schema baseline.")
            continue
        statements.append(line)
    return manifest, "\n".join(statements)


def fingerprint(connection):
    return tuple(connection.execute(sa.text(FINGERPRINT.read_text())).one())


def restore_baseline(engine):
    if engine.url.set(database="insurance_test") != test_database_url():
        raise ValueError("Baseline restore requires the guarded disposable server connection.")
    manifest, sql = baseline_snapshot()
    with engine.begin() as connection:
        database, user = connection.execute(sa.text(
            "SELECT current_database(), current_user"
        )).one()
        schema_sql(database)
        if user != "insurance_test":
            raise ValueError("Baseline restore requires the disposable database role.")
        if int(connection.execute(sa.text("SHOW server_version_num")).scalar_one()) // 10000 != manifest["postgresql_major"]:
            raise ValueError("Baseline restore requires PostgreSQL 18.")
        objects = connection.execute(sa.text(
            "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname NOT IN ('pg_catalog', 'information_schema') "
            "AND n.nspname NOT LIKE 'pg_toast%'"
        )).scalar_one()
        if objects:
            raise ValueError("Baseline restore requires a fresh, empty test database.")
        connection.execute(sa.text("DROP SCHEMA public"))
        connection.exec_driver_sql(sql)
        connection.execute(sa.text("SELECT set_config('search_path', 'public', false)"))
        expected = (
            manifest["source_schema_fingerprint"], manifest["source_catalog_entries"],
        )
        if fingerprint(connection) != expected:
            raise ValueError("Restored schema does not match the authorized source catalog.")
        # This records the captured schema's proven revision, not historical replay.
        connection.execute(sa.text(
            "INSERT INTO public.alembic_version (version_num) VALUES (:revision)"
        ), {"revision": manifest["revision"]})
    return manifest
