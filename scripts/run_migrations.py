#!/usr/bin/env python
"""Fail-fast Alembic migration runner serialized via PostgreSQL advisory lock."""

from __future__ import annotations

import contextlib
import os
import sys
from pathlib import Path

app_root = Path(__file__).resolve().parents[1]
os.chdir(app_root)
if str(app_root) not in sys.path:
    sys.path.insert(0, str(app_root))

try:
    import sqlalchemy as sa
    from alembic import command
    from alembic.config import Config as AlembicConfig
    from alembic.script import ScriptDirectory

    from app import create_app
    from app.extensions import db
except ImportError as exc:
    print(f"✗ Import error: {exc}", file=sys.stderr)
    sys.exit(1)

# Stable 64-bit PostgreSQL advisory lock key unique to this application's migrations.
_MIGRATION_ADVISORY_LOCK_KEY = 84291731


def _alembic_config() -> AlembicConfig:
    migrations_dir = app_root / "migrations"
    cfg = AlembicConfig(str(migrations_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(migrations_dir))
    return cfg


def upgrade(revision: str = "head") -> None:
    command.upgrade(_alembic_config(), revision)


def run_migrations() -> int:
    cfg = _alembic_config()
    heads = ScriptDirectory.from_config(cfg).get_heads()
    if len(heads) != 1:
        print(
            f"✗ Expected exactly 1 Alembic head revision, found {len(heads)}: {heads}. "
            "Merge heads locally (`alembic merge heads`) and commit the merge revision.",
            file=sys.stderr,
        )
        return 1

    app = create_app()
    with app.app_context():
        engine = db.get_engine()
        with engine.connect() as lock_conn:
            lock_conn = lock_conn.execution_options(isolation_level="AUTOCOMMIT")
            lock_conn.execute(
                sa.text("SELECT pg_advisory_lock(:key)"),
                {"key": _MIGRATION_ADVISORY_LOCK_KEY},
            )
            try:
                print(f"Running database migrations to head ({heads[0]})...")
                upgrade()
                print("✓ Migrations upgraded successfully")
                return 0
            except Exception as exc:
                print(f"✗ Migration failed: {exc}", file=sys.stderr)
                return 1
            finally:
                with contextlib.suppress(Exception):
                    lock_conn.execute(
                        sa.text("SELECT pg_advisory_unlock(:key)"),
                        {"key": _MIGRATION_ADVISORY_LOCK_KEY},
                    )


if __name__ == "__main__":
    sys.exit(run_migrations())
