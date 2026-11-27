"""Validate captured-baseline upgrades, or explicitly replay the broken history."""

import argparse
import json
import os
import re
import secrets
from pathlib import Path

import sqlalchemy as sa
from alembic import command as alembic_command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory

from tests.db_support import temporary_database
from tests.schema_baseline import restore_baseline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--historical", action="store_true", help="Replay the original chain from empty (known failure).")
    parser.add_argument("--drift-report", type=Path, help="Write inspected ORM/schema differences as JSON.")
    args = parser.parse_args()
    os.environ["SECRET_KEY"] = secrets.token_hex(32)

    with temporary_database() as url:
        os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
        from app.config import get_config
        from app.extensions import db, include_migration_object
        import models  # noqa: F401

        directory = Path(__file__).resolve().parents[1] / "migrations"
        config = Config(str(directory / "alembic.ini"))
        config.set_main_option("script_location", str(directory))
        scripts = ScriptDirectory.from_config(config)
        heads = scripts.get_heads()
        print(
            f"Migration graph: {len(list(scripts.walk_revisions()))} revisions, "
            f"{len(scripts.get_bases())} bases, heads={heads}",
            flush=True,
        )
        if len(heads) != 1:
            raise RuntimeError("Expected one head; automatic merge is forbidden.")

        engine = sa.create_engine(url, connect_args={"connect_timeout": 5})
        config.attributes["engine"] = engine
        try:
            if args.historical:
                print("Replaying historical base -> head from empty.", flush=True)
            else:
                manifest = restore_baseline(engine)
                if scripts.get_revision(manifest["revision"]) is None:
                    raise RuntimeError("Captured revision is absent from migration history.")
                print(
                    f"Verified schema-only baseline at {manifest['revision']}; "
                    "historical migrations were NOT replayed.",
                    flush=True,
                )
            alembic_command.upgrade(config, "head")
            with engine.connect() as connection:
                revisions = connection.execute(
                    sa.text("SELECT version_num FROM public.alembic_version")
                ).scalars().all()
                if set(revisions) != set(heads):
                    raise RuntimeError("Applied revisions do not match the migration head.")
                context = MigrationContext.configure(
                    connection,
                    opts={
                        "compare_type": True,
                        "include_object": include_migration_object,
                    },
                )
                diffs = compare_metadata(context, db.metadata)
            print(
                f"Upgrade reached expected head. ORM/schema drift operations: {len(diffs)}",
                flush=True,
            )
            if args.drift_report:
                report = {
                    "head": heads,
                    "historical_replay": args.historical,
                    "operation_count": len(diffs),
                    "externally_managed_tables": [
                        get_config("SESSION_SQLALCHEMY_TABLE", "sessions"),
                    ],
                    "operations": [
                        re.sub(r" at 0x[0-9a-f]+", "", repr(diff)) for diff in diffs
                    ],
                    "limitations": "Alembic comparison: server defaults, checks, triggers, and data are not certified.",
                }
                args.drift_report.write_text(json.dumps(report, indent=2) + "\n")
            if diffs:
                raise RuntimeError(
                    "Baseline restore/upgrade succeeded, but ORM/schema parity is not verified. "
                    "Use --drift-report to inspect differences; no fixes were auto-applied."
                )
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
