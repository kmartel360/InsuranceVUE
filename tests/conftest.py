"""Backend tests use only disposable PostgreSQL and run-owned schemas.

The app fixture creates ORM tables. Migration replay is checked separately by
``python -m tests.check_migrations``.
"""
import os
import secrets

os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("SECRET_KEY", secrets.token_hex(32))

import pytest
import sqlalchemy as sa

import models
from app import create_app
from app.config import Config
from app.extensions import db as _db
from app.utils.core.password import hash_password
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
def client(compat_asgi_client):
    return compat_asgi_client


def get_asgi_app(runtime):
    cached = getattr(runtime, "_cached_asgi_app", None)
    if cached is None:
        from app.asgi import create_asgi_app

        cached = create_asgi_app(runtime)
        runtime._cached_asgi_app = cached
    return cached


def compat_client_for(runtime):
    """Build a compat ASGI TestClient from an ``AppRuntime`` fixture."""
    from fastapi.testclient import TestClient

    return _FlaskCompatAsgiClient(TestClient(get_asgi_app(runtime)))


@pytest.fixture(scope="session")
def asgi_app(app):
    return get_asgi_app(app)


@pytest.fixture
def asgi_client(asgi_app, db):
    from fastapi.testclient import TestClient

    with TestClient(asgi_app) as test_client:
        yield test_client


class _FlaskCompatResponse:
    """Wrap an httpx/Starlette TestClient response with Flask TestResponse conveniences."""

    def __init__(self, response):
        self._resp = response
        self.status_code = response.status_code
        self.headers = response.headers
        self.data = response.content
        self.text = response.text

    @property
    def mimetype(self):
        return self.headers.get("content-type", "").split(";", 1)[0].strip()

    @property
    def cache_control(self):
        raw = self.headers.get("cache-control") or ""
        directives = {}
        for part in raw.split(","):
            token = part.strip()
            if not token:
                continue
            if "=" in token:
                k, v = token.split("=", 1)
                directives[k.strip().lower().replace("-", "_")] = v.strip().strip('"')
            else:
                directives[token.lower().replace("-", "_")] = True

        class _CacheControl:
            def __getattr__(self, name):
                return directives.get(name, False)

        return _CacheControl()

    @property
    def json(self):
        return self.get_json()

    def get_json(self, silent=True):
        try:
            return self._resp.json()
        except Exception:
            if silent:
                return None
            raise


class _FlaskCompatAsgiClient:
    """Flask-style adapter over Starlette ``TestClient`` for incremental FastAPI migration."""

    def __init__(self, client):
        self._client = client

    def _request(self, method, path, *, query_string=None, params=None, data=None, json=None, headers=None, content_type=None, **kwargs):
        effective_params = params if params is not None else query_string
        effective_headers = dict(headers or {})
        files = None
        form_data = None
        if isinstance(data, dict):
            files_list = {}
            fields_dict = {}
            for key, value in data.items():
                if isinstance(value, tuple) and len(value) in (2, 3) and hasattr(value[0], "read"):
                    stream = value[0]
                    if hasattr(stream, "seek"):
                        stream.seek(0)
                    if len(value) == 2:
                        files_list[key] = (value[1], stream)
                    else:
                        files_list[key] = (value[1], stream, value[2])
                elif hasattr(value, "read"):
                    if hasattr(value, "seek"):
                        value.seek(0)
                    files_list[key] = (getattr(value, "filename", "upload"), value)
                else:
                    fields_dict[key] = value
            if files_list:
                files = files_list
                form_data = fields_dict or None
            else:
                form_data = fields_dict
        elif data is not None:
            form_data = data

        resp = self._client.request(
            method,
            path,
            params=effective_params,
            data=form_data,
            files=files,
            json=json,
            headers=effective_headers,
            **kwargs,
        )
        return _FlaskCompatResponse(resp)

    def request(self, method, path, **kwargs):
        return self._request(method, path, **kwargs)

    def get(self, path, **kwargs):
        return self._request("GET", path, **kwargs)

    def post(self, path, **kwargs):
        return self._request("POST", path, **kwargs)

    def put(self, path, **kwargs):
        return self._request("PUT", path, **kwargs)

    def patch(self, path, **kwargs):
        return self._request("PATCH", path, **kwargs)

    def delete(self, path, **kwargs):
        return self._request("DELETE", path, **kwargs)


@pytest.fixture
def compat_asgi_client(asgi_client):
    return _FlaskCompatAsgiClient(asgi_client)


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
def auth_headers(test_user):
    return established_session_headers(test_user)


@pytest.fixture
def admin_headers(make_user):
    admin = make_user(email="admin@example.com", is_admin=True)
    return established_session_headers(admin)


@pytest.fixture
def commissioned(db, make_user):
    """Seed a commissioned account, legacy PolicyTerm, writer, and operator headers."""
    from datetime import date
    from decimal import Decimal
    from tests.factories import make_account, make_branch, make_policy

    branch = make_branch(db)
    writer = make_user(email="writer@example.test", branch_id=branch.id, brokerage_id=branch.brokerage_id)
    operator = make_user(email="operator@example.test", can_view_all_clients=True)
    company = models.InsuranceCompany(name="History insurer")
    lob = models.LineOfBusiness(name="History LOB")
    db.session.add_all([company, lob])
    db.session.flush()
    agreement = models.CommissionCompanyAgreement(
        insurance_company_id=company.id, line_of_business_id=lob.id,
        commission_rate=Decimal("0.1"), effective_date=date(2020, 1, 1),
    )
    db.session.add(agreement)
    for kind in ("NBS", "RWL"):
        db.session.add(models.BrokerageBranchAgreement(
            brokerage_id=branch.brokerage_id, branch_id=branch.id,
            transaction_type=kind, brokerage_percentage=10,
        ))
        db.session.add(models.UserCommissionAgreement(
            branch_id=branch.id, user_id=writer.id, transaction_type=kind, user_percentage=60,
        ))
    db.session.commit()
    account = make_account(db, branch_id=branch.id, writing_user_id=writer.id)
    term = make_policy(
        db, account=account, writing_user_id=writer.id, branch_id=branch.id,
        insurance_company_id=company.id, line_of_business_id=lob.id,
        commission_agreement_id=agreement.id, premium=1000, latest_premium=1000,
    )
    headers = established_session_headers(operator)
    return term, writer, operator, headers
