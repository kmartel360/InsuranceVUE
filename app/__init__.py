"""Application runtime bootstrap (pure SQLAlchemy 2.0 + FastAPI, zero Flask)."""

from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path
from typing import Any

import click

from .config import Config, get_instance_path, load_config_object
from .extensions import db
from .observability import configure_logging


class AppRuntime:
    """Lightweight runtime container holding config, instance path, CLI, and DB lifecycle."""

    def __init__(self, config: dict[str, Any], instance_path: Path) -> None:
        self.config = config
        self.instance_path = str(instance_path)
        self.cli = click.Group("app")

    def app_context(self) -> Any:
        """No-op context manager preserving compatibility with scripts and tests."""
        return nullcontext(self)

    def test_cli_runner(self) -> Any:
        from click.testing import CliRunner

        runner = CliRunner()
        cli_group = self.cli

        class _BoundRunner:
            def invoke(self, args=None, **kwargs):
                return runner.invoke(cli_group, args, **kwargs)

        return _BoundRunner()


def create_app(config_object: Any = Config) -> AppRuntime:
    """Initialize logging, runtime config, and the SQLAlchemy 2.0 engine."""
    config = load_config_object(config_object)
    instance_path = get_instance_path()
    instance_path.mkdir(parents=True, exist_ok=True)

    configure_logging(
        log_level=str(config.get("LOG_LEVEL", "INFO")),
        instance_path=str(instance_path),
    )

    database_url = config.get("SQLALCHEMY_DATABASE_URI")
    engine_options = config.get("SQLALCHEMY_ENGINE_OPTIONS") or {}
    if database_url:
        db.configure(database_url, engine_options)

    # Ensure all ORM models are registered on db.metadata
    import models  # noqa: F401

    runtime = AppRuntime(config=config, instance_path=instance_path)

    from app.services.policy.rewrite_legacy_import.cli import register_cli as register_legacy_import_cli

    register_legacy_import_cli(runtime)
    return runtime


__all__ = ["AppRuntime", "create_app", "db"]
