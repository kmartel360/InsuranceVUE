#!/usr/bin/env python
"""Auto-merge migration heads and upgrade to latest revision via native Alembic."""
import os
import sys
from pathlib import Path

# Ensure we're in the app root directory
script_dir = os.path.dirname(os.path.abspath(__file__))
app_root = script_dir if os.path.exists(os.path.join(script_dir, "run.py")) else os.path.dirname(script_dir)
os.chdir(app_root)
sys.path.insert(0, app_root)

print(f"Working directory: {os.getcwd()}")
print(f"Python path: {sys.path[:3]}")

try:
    from alembic import command
    from alembic.config import Config as AlembicConfig

    from app import create_app
except ImportError as e:
    print(f"✗ Import error: {e}")
    print(f"Current directory: {os.getcwd()}")
    print(f"Files in directory: {os.listdir('.')}")
    sys.exit(1)


def _alembic_config() -> AlembicConfig:
    migrations_dir = Path(app_root) / "migrations"
    cfg = AlembicConfig(str(migrations_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(migrations_dir))
    return cfg


def upgrade(revision: str = "head") -> None:
    command.upgrade(_alembic_config(), revision)


def merge(message: str = "auto_merge_production_heads", heads: str = "heads") -> None:
    command.merge(_alembic_config(), heads, message=message)


def run_migrations() -> int:
    app = create_app()
    with app.app_context():
        try:
            print("Running database migrations...")
            upgrade()
            print("✓ Migrations upgraded successfully")
            return 0
        except Exception as e:
            error_msg = str(e)
            if "Multiple head revisions" in error_msg or "Multiple heads" in error_msg:
                print("⚠ Multiple heads detected, attempting auto-merge...")
                try:
                    merge(message="auto_merge_production_heads", heads="heads")
                    print("✓ Heads merged successfully")
                    upgrade()
                    print("✓ Migrations upgraded successfully")
                    return 0
                except Exception as merge_error:
                    print(f"✗ Failed to merge heads: {merge_error}")
                    return 1
            print(f"✗ Migration error: {error_msg}")
            return 1


if __name__ == "__main__":
    sys.exit(run_migrations())
