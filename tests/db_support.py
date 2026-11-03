"""Fail-closed access to the local disposable PostgreSQL test service."""

import os
import re
from contextlib import contextmanager
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.engine import make_url


def test_database_url():
    raw = os.environ.get("TEST_DATABASE_URL")
    if not raw:
        raise ValueError(
            "TEST_DATABASE_URL is required. Start compose.test-db.yml and follow "
            "docs/testing-postgres.md; no development-database fallback is allowed."
        )
    try:
        url = make_url(raw)
    except (sa.exc.ArgumentError, ValueError):
        raise ValueError("TEST_DATABASE_URL is not a valid SQLAlchemy URL.") from None
    if (
        url.drivername != "postgresql+psycopg"
        or url.host != "127.0.0.1"
        or url.port != 6432
        or url.database != "insurance_test"
        or url.username != "insurance_test"
        or not url.password
        or url.query
    ):
        raise ValueError(
            "Refusing database access: TEST_DATABASE_URL must use postgresql+psycopg, "
            "127.0.0.1:6432, database/user insurance_test, a password, and no query options."
        )
    return url


def verify_database(connection):
    row = connection.execute(sa.text(
        "SELECT current_database(), current_user"
    )).one()
    if tuple(row) != ("insurance_test", "insurance_test"):
        raise ValueError("Connected server is not the expected disposable test database/user.")


def new_schema():
    return f"pytest_{uuid4().hex}"


def schema_sql(schema):
    if not re.fullmatch(r"pytest_[0-9a-f]{32}", schema):
        raise ValueError("Refusing to modify a schema not owned by this test run.")
    return f'"{schema}"'


def engine_options(schema):
    schema_sql(schema)
    return {
        "connect_args": {
            "connect_timeout": 5,
            "application_name": schema,
            "options": f"-csearch_path={schema} -clock_timeout=5s -cstatement_timeout=30s",
        },
    }


def create_schema(engine, schema):
    with engine.begin() as connection:
        verify_database(connection)
        connection.execute(sa.text(f"CREATE SCHEMA {schema_sql(schema)}"))


def drop_schema(engine, schema):
    with engine.begin() as connection:
        verify_database(connection)
        connection.execute(sa.text("SET LOCAL lock_timeout = '5s'"))
        connection.execute(sa.text(f"DROP SCHEMA {schema_sql(schema)} CASCADE"))


@contextmanager
def temporary_database():
    """Create a fresh database on the guarded service, never on a source server."""
    url = test_database_url()
    name = new_schema()
    quoted = schema_sql(name)
    admin = sa.create_engine(
        url, isolation_level="AUTOCOMMIT", connect_args={"connect_timeout": 5},
    )
    try:
        with admin.connect() as connection:
            verify_database(connection)
            connection.execute(sa.text("SET lock_timeout = '5s'"))
            connection.execute(sa.text(f"CREATE DATABASE {quoted} TEMPLATE template0"))
        try:
            yield url.set(database=name)
        finally:
            with admin.connect() as connection:
                verify_database(connection)
                connection.execute(sa.text("SET lock_timeout = '5s'"))
                connection.execute(sa.text(f"DROP DATABASE {quoted}"))
    finally:
        admin.dispose()
