"""Backend tests use only disposable PostgreSQL and run-owned schemas.

The app fixture creates ORM tables. Migration replay is checked separately by
``python -m tests.check_migrations``.
"""
import os
import secrets

os.environ.setdefault("FLASK_ENV", "development")
os.environ.setdefault("SECRET_KEY", secrets.token_hex(32))

import pytest
import sqlalchemy as sa

import models
from app import create_app
from app.config import Config
from app.extensions import db as _db
from app.utils.password import hash_password
from tests.auth_support import established_session_headers
from tests.db_support import (
    create_schema, drop_schema, engine_options, new_schema, schema_sql,
    test_database_url as database_url, verify_database,
)


@pytest.fixture(scope="session")
def app(tmp_path_factory):
    try:
        url = database_url()
    except ValueError as exc:
        raise pytest.UsageError(str(exc)) from None
    schema = new_schema()
    directory = tmp_path_factory.mktemp("backend")

    class TestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = url
        SQLALCHEMY_ENGINE_OPTIONS = engine_options(schema)
        SESSION_TYPE = "filesystem"
        SESSION_FILE_DIR = str(directory / "sessions")
        UPLOAD_FOLDER = str(directory / "uploads")
        TEMPLATE_FOLDER = str(directory / "templates")
        RATELIMIT_ENABLED = False
        LOG_LEVEL = "ERROR"

    engine = sa.create_engine(url, connect_args={"connect_timeout": 5})
    try:
        create_schema(engine, schema)
        try:
            application = create_app(TestConfig)
            # Startup file migrations must not touch the workspace during tests.
            application._startup_migrations_done = True
            with application.app_context():
                verify_database(_db.session)
                _db.create_all()
                _db.session.remove()
            try:
                yield application
            finally:
                with application.app_context():
                    _db.session.remove()
                    _db.engine.dispose()
        finally:
            drop_schema(engine, schema)
    finally:
        engine.dispose()


@pytest.fixture
def db(app):
    """Clean only this run's schema; leaked locks fail instead of killing sessions."""
    with app.app_context():
        try:
            yield _db
        finally:
            _db.session.remove()
            try:
                verify_database(_db.session)
                schema = _db.session.execute(sa.text("SELECT current_schema()")).scalar_one()
                qualified = schema_sql(schema)
                tables = sa.inspect(_db.engine).get_table_names(schema=schema)
                if tables:
                    names = ", ".join(
                        f"{qualified}.{_db.engine.dialect.identifier_preparer.quote(name)}"
                        for name in tables
                    )
                    _db.session.execute(sa.text(f"TRUNCATE TABLE {names} RESTART IDENTITY CASCADE"))
                _db.session.commit()
            finally:
                _db.session.remove()


@pytest.fixture
def client(app, db):
    return app.test_client()


@pytest.fixture(scope="session")
def asgi_app(app):
    from app.asgi import create_asgi_app

    return create_asgi_app(app)


@pytest.fixture
def asgi_client(asgi_app, db):
    from fastapi.testclient import TestClient

    with TestClient(asgi_app) as test_client:
        yield test_client


@pytest.fixture
def make_user(db):
    def _make(email="user@example.com", password="TestPass123!", is_admin=False, **kwargs):
        defaults = dict(
            email=email,
            username=email.split("@")[0],
            password=hash_password(password),
            active=True,
            is_admin=is_admin,
        )
        defaults.update(kwargs)
        user = models.User(**defaults)
        db.session.add(user)
        db.session.commit()
        return user

    return _make


@pytest.fixture
def test_user(make_user, db):
    # Scope-specific tests create ordinary agents explicitly.
    brokerage = models.Brokerage(name="Fixture brokerage")
    db.session.add(brokerage)
    db.session.flush()
    branch = models.Branch(brokerage_id=brokerage.id, name="Fixture branch", office_code="FIXTURE")
    db.session.add(branch)
    db.session.flush()
    return make_user(
        can_view_all_clients=True, branch_id=branch.id, brokerage_id=brokerage.id,
    )


@pytest.fixture
def auth_headers(app, test_user):
    with app.app_context():
        user = _db.session.get(models.User, test_user.id)
        headers = established_session_headers(user)
        _db.session.remove()
    return headers


@pytest.fixture
def admin_headers(app, make_user):
    admin = make_user(email="admin@example.com", is_admin=True)
    with app.app_context():
        user = _db.session.get(models.User, admin.id)
        headers = established_session_headers(user)
        _db.session.remove()
    return headers
