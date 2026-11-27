"""Shared SQLAlchemy 2.0 database singleton and Alembic filter helper."""

from __future__ import annotations

from typing import Any

from app.config import get_config
from app.db import Database


def include_migration_object(
    obj: Any, name: str | None, kind: str, reflected: bool, compare_to: Any
) -> bool:
    """Leave externally managed session tables outside app-owned migrations."""
    session_table = str(get_config("SESSION_SQLALCHEMY_TABLE", "sessions") or "sessions")
    return not (
        kind == "table"
        and reflected
        and compare_to is None
        and name == session_table
    )


db = Database()
