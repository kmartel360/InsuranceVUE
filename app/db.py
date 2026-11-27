"""Native SQLAlchemy 2.0 engine, metadata, and ContextVar-scoped session manager.

Replaces ``Flask-SQLAlchemy`` with zero Flask coupling while preserving the
``db.Model`` / ``db.session`` / ``Model.query`` / ``db.Column`` interface across
all models, services, Alembic migrations, and tests.
"""

from __future__ import annotations

import re
import threading
import uuid
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any, ClassVar, cast

import sqlalchemy as sa
import sqlalchemy.orm as sa_orm
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, declared_attr, scoped_session, sessionmaker

_session_scope_id: ContextVar[str | None] = ContextVar("_session_scope_id", default=None)
_CAMEL_RE_1 = re.compile(r"(.)([A-Z][a-z]+)")
_CAMEL_RE_2 = re.compile(r"([a-z0-9])([A-Z])")


def utc_now() -> datetime:
    """Return current UTC time as a naive datetime (matches TIMESTAMP WITHOUT TIME ZONE)."""
    return datetime.now(UTC).replace(tzinfo=None)


def _camel_to_snake(name: str) -> str:
    step1 = _CAMEL_RE_1.sub(r"\1_\2", name)
    return _CAMEL_RE_2.sub(r"\1_\2", step1).lower()


def _current_session_scope() -> str | int:
    scope = _session_scope_id.get()
    if scope is not None:
        return scope
    return threading.get_ident()


class BaseModel(DeclarativeBase):
    """Typed declarative base exposing SQLAlchemy's legacy ``query`` property."""

    __allow_unmapped__ = True
    query: ClassVar[Any]


class Database:
    """Framework-agnostic SQLAlchemy 2.0 database facade."""

    def __init__(self) -> None:
        self.metadata = sa.MetaData()
        self._engine: Engine | None = None
        self._session_factory: sessionmaker[Session] = sessionmaker(
            autocommit=False,
            autoflush=True,
            expire_on_commit=True,
        )
        self.session: scoped_session[Session] = scoped_session(
            self._session_factory,
            scopefunc=_current_session_scope,
        )

        meta = self.metadata
        query_prop = self.session.query_property()

        class _Base(DeclarativeBase):
            __allow_unmapped__ = True
            metadata = meta
            query: ClassVar[Any] = query_prop

            @declared_attr.directive
            @classmethod
            def __tablename__(cls) -> str:
                return _camel_to_snake(cls.__name__)

        self.Model: type[BaseModel] = cast(type[BaseModel], _Base)

    def configure(
        self,
        database_url: str | sa.URL,
        engine_options: Mapping[str, Any] | None = None,
    ) -> Engine:
        """Create and bind a new SQLAlchemy Engine to the shared session factory."""
        self.session.remove()
        if self._engine is not None:
            self._engine.dispose()
        options = dict(engine_options or {})
        self._engine = sa.create_engine(database_url, **options)
        self._session_factory.configure(bind=self._engine)
        return self._engine

    @property
    def engine(self) -> Engine:
        if self._engine is None:
            from app.config import get_config

            url = get_config("SQLALCHEMY_DATABASE_URI")
            if not url:
                raise RuntimeError("Database engine is not configured and DATABASE_URL is unset.")
            options = get_config("SQLALCHEMY_ENGINE_OPTIONS") or {}
            return self.configure(url, options)
        return self._engine

    def get_engine(self) -> Engine:
        return self.engine

    def create_all(self) -> None:
        self.metadata.create_all(bind=self.engine)

    def drop_all(self) -> None:
        self.metadata.drop_all(bind=self.engine)

    def dispose(self) -> None:
        self.session.remove()
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None

    @contextmanager
    def session_scope(self) -> Iterator[Session]:
        """Isolate ``db.session`` for a single request or background operation."""
        token = _session_scope_id.set(uuid.uuid4().hex)
        try:
            session = self.session()
            try:
                yield session
            except Exception:
                self.session.rollback()
                raise
            finally:
                self.session.remove()
        finally:
            _session_scope_id.reset(token)

    def Table(self, *args: Any, **kwargs: Any) -> sa.Table:  # noqa: N802
        """Construct a ``sqlalchemy.Table`` bound to ``self.metadata`` by default."""
        if len(args) >= 2 and isinstance(args[1], sa.MetaData):
            return sa.Table(*args, **kwargs)
        if not args:
            return sa.Table(*args, **kwargs)
        return sa.Table(args[0], self.metadata, *args[1:], **kwargs)

    def __getattr__(self, name: str) -> Any:
        if hasattr(sa, name):
            return getattr(sa, name)
        if hasattr(sa_orm, name):
            return getattr(sa_orm, name)
        raise AttributeError(f"Database object has no attribute {name!r}")
