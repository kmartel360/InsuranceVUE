"""PostgreSQL smoke coverage for schema isolation and ordinary-user fixtures."""

import time

import pytest
import sqlalchemy as sa

import models
from tests.db_support import (
    create_schema, drop_schema, new_schema, schema_sql,
    test_database_url as database_url,
)


@pytest.fixture
def independent_session():
    engine = sa.create_engine(database_url())
    schema = new_schema()
    table = f"{schema_sql(schema)}.cleanup_sentinel"
    try:
        create_schema(engine, schema)
        try:
            with engine.begin() as connection:
                connection.execute(sa.text(f"CREATE TABLE {table} (id integer PRIMARY KEY)"))
                connection.execute(sa.text(f"INSERT INTO {table} VALUES (1)"))
            with engine.connect() as connection:
                connection.execute(sa.text(f"SELECT * FROM {table}"))
                # The old cleanup terminated other idle transactions after one second.
                time.sleep(1.1)
                try:
                    yield connection
                finally:
                    assert connection.execute(sa.text(f"SELECT count(*) FROM {table}")).scalar_one() == 1
        finally:
            drop_schema(engine, schema)
    finally:
        engine.dispose()


def test_fixture_uses_run_owned_schema(db):
    assert db.session.execute(sa.text("SELECT current_database()")).scalar_one() == "insurance_test"
    schema = db.session.execute(sa.text("SELECT current_schema()")).scalar_one()
    assert schema_sql(schema)
    assert db.session.execute(sa.text("SHOW lock_timeout")).scalar_one() == "5s"


def test_committed_rows_are_cleaned(db):
    db.session.add(models.Account(customer_code="112233", name="Synthetic fixture probe"))
    db.session.commit()
    assert db.session.get(models.Account, "112233") is not None


def test_previous_committed_rows_are_absent(db):
    assert db.session.get(models.Account, "112233") is None


def test_ordinary_agent_is_not_unrestricted(make_user):
    agent = make_user(email="fixture-agent@example.com", user_level="agent")
    assert not agent.is_admin
    assert not agent.can_view_all_clients


def test_cleanup_preserves_independent_session(independent_session, db):
    # db tears down before independent_session, whose final assertion checks survival.
    assert independent_session.execute(sa.text("SELECT 1")).scalar_one() == 1
