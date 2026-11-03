"""The destructive test fixtures must reject every non-disposable target."""

import pytest
import sqlalchemy as sa

from tests.db_support import (
    engine_options, new_schema, schema_sql,
    test_database_url as database_url, verify_database,
)


@pytest.fixture
def local_url():
    return sa.URL.create(
        "postgresql+psycopg", username="insurance_test", password="synthetic-only",
        host="127.0.0.1", port=6432, database="insurance_test",
    )


def test_missing_url_fails_closed(monkeypatch):
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    with pytest.raises(ValueError, match="required"):
        database_url()


def test_valid_disposable_url(monkeypatch, local_url):
    monkeypatch.setenv("TEST_DATABASE_URL", local_url.render_as_string(hide_password=False))
    assert database_url() == local_url


@pytest.mark.parametrize("changes", [
    {"drivername": "postgresql"}, {"host": "localhost"}, {"host": "192.0.2.1"},
    {"port": 6332}, {"port": 5432}, {"database": "insurance_db"},
    {"username": "postgres"}, {"password": ""},
    {"query": {"host": "192.0.2.1"}}, {"query": {"options": "-csearch_path=public"}},
])
def test_other_targets_rejected(monkeypatch, local_url, changes):
    url = local_url.set(**changes)
    monkeypatch.setenv("TEST_DATABASE_URL", url.render_as_string(hide_password=False))
    with pytest.raises(ValueError, match="Refusing database access"):
        database_url()


@pytest.mark.parametrize("raw", [
    "not-a-url-with-private-data",
    "postgresql+psycopg://user:private-data@127.0.0.1:invalid/db",
])
def test_malformed_url_does_not_echo_credentials(monkeypatch, raw):
    monkeypatch.setenv("TEST_DATABASE_URL", raw)
    with pytest.raises(ValueError, match="not a valid SQLAlchemy URL") as error:
        database_url()
    assert "private-data" not in str(error.value)


@pytest.mark.parametrize("schema", ["public", "pytest_schema", 'pytest_"; DROP SCHEMA public;--'])
def test_cleanup_rejects_unowned_schemas(schema):
    with pytest.raises(ValueError, match="not owned"):
        schema_sql(schema)


def test_run_schema_and_timeouts():
    first, second = new_schema(), new_schema()
    assert first != second
    assert schema_sql(first) == f'"{first}"'
    options = engine_options(first)["connect_args"]
    assert options["application_name"] == first
    assert "-clock_timeout=5s" in options["options"]
    assert "-cstatement_timeout=30s" in options["options"]


def test_server_identity_checked_before_schema_write():
    class WrongServer:
        def __init__(self):
            self.statements = []

        def execute(self, statement):
            self.statements.append(str(statement))
            return self

        def one(self):
            return ("insurance_db", "insurance_user")

    connection = WrongServer()
    with pytest.raises(ValueError, match="not the expected"):
        verify_database(connection)
    assert len(connection.statements) == 1
