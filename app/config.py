"""Application configuration and runtime settings lookup (framework-agnostic)."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

# Load .env file if it exists
env_path = Path(__file__).resolve().parents[1] / ".env"
if env_path.exists():
    load_dotenv(env_path)


def get_app_env() -> str:
    """Return the active runtime environment (``APP_ENV`` with legacy ``FLASK_ENV`` fallback)."""
    raw = os.getenv("APP_ENV")
    if raw is None or not raw.strip():
        raw = os.getenv("FLASK_ENV")
    return (raw or "production").strip().lower()


def is_development_env() -> bool:
    """Return True when running in local development mode."""
    return get_app_env() == "development"


def is_testing_env() -> bool:
    """Return True when running under automated tests."""
    return (
        get_app_env() == "testing"
        or bool(os.getenv("PYTEST_CURRENT_TEST"))
        or os.getenv("TESTING", "").strip().lower() in ("1", "true", "yes")
    )


_WEAK_SECRET_KEYS = frozenset({"", "change-me-dev-only", "change-me", "secret", "dev"})


def validate_secret_key(secret_key: str, *, app_env: str | None = None) -> None:
    """Fail closed if SECRET_KEY is missing, weak, or <32 chars outside dev/testing."""
    env = (app_env if app_env is not None else get_app_env()).strip().lower()
    if env in ("development", "testing") or (app_env is None and is_testing_env()):
        return
    if secret_key.strip() in _WEAK_SECRET_KEYS or len(secret_key.strip()) < 32:
        raise ValueError(
            f"CRITICAL: SECRET_KEY is missing or weak for APP_ENV='{env}'. "
            "Configure a random SECRET_KEY of at least 32 characters."
        )


def _build_db_connect_args(database_url: str) -> dict[str, Any]:
    """Build PostgreSQL connection & statement timeout options for SQLAlchemy."""
    if not database_url.lower().startswith("postgres"):
        return {}
    connect_timeout = int(os.getenv("DB_CONNECT_TIMEOUT", "10"))
    stmt_timeout_ms = int(os.getenv("DB_STATEMENT_TIMEOUT_MS", "60000"))
    idle_tx_timeout_ms = int(os.getenv("DB_IDLE_TX_TIMEOUT_MS", "60000"))

    connect_args: dict[str, Any] = {"connect_timeout": connect_timeout}
    pg_options: list[str] = []
    if stmt_timeout_ms > 0:
        pg_options.append(f"-c statement_timeout={stmt_timeout_ms}")
    if idle_tx_timeout_ms > 0:
        pg_options.append(f"-c idle_in_transaction_session_timeout={idle_tx_timeout_ms}")
    if pg_options:
        connect_args["options"] = " ".join(pg_options)
    return connect_args


class Config:
    _secret_key = os.getenv("SECRET_KEY", "change-me-dev-only")
    validate_secret_key(_secret_key)
    SECRET_KEY = _secret_key

    # Cookie security — httpOnly auth cookies
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = not is_development_env()
    SESSION_COOKIE_SAMESITE = "Strict"

    _database_url = os.getenv("DATABASE_URL")
    if not _database_url:
        raise ValueError(
            "CRITICAL: DATABASE_URL is not set. Configure the DATABASE_URL environment variable "
            "(Postgres only — SQLite is not supported)."
        )
    SQLALCHEMY_DATABASE_URI = _database_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Connection pool hardening sized for 4 Gunicorn workers (max 4 * (5 + 10) = 60 <= PG default 100)
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": int(os.getenv("DB_POOL_RECYCLE", "1800")),
        "pool_size": int(os.getenv("DB_POOL_SIZE", "5")),
        "max_overflow": int(os.getenv("DB_MAX_OVERFLOW", "10")),
        "pool_timeout": int(os.getenv("DB_POOL_TIMEOUT", "30")),
        "connect_args": _build_db_connect_args(_database_url),
    }

    # Retained for Alembic include_migration_object filter compatibility
    SESSION_SQLALCHEMY_TABLE = os.getenv("SESSION_SQLALCHEMY_TABLE", "sessions")

    # File upload configuration — matches DocumentService.MAX_FILE_SIZE (10 MB).
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", "instance/uploads")
    TEMPLATE_FOLDER = os.getenv("TEMPLATE_FOLDER", "instance/document_templates")

    # Email template broker information
    BROKER_NAME = os.getenv("BROKER_NAME", "Your Insurance Broker")
    BROKER_EMAIL = os.getenv("BROKER_EMAIL", "broker@example.com")
    BROKER_PHONE = os.getenv("BROKER_PHONE", "(555) 123-4567")

    # Google Maps — server-side Places API proxy key
    GOOGLE_MAPS_KEY = os.getenv("GOOGLE_MAPS_KEY", "")

    # Logging — structured logs written to stdout + instance/logs/app.log
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FORMAT = os.getenv("LOG_FORMAT", "")

    # Google Calendar OAuth2
    GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
    GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
    GOOGLE_REDIRECT_URI = os.getenv(
        "GOOGLE_REDIRECT_URI", "http://localhost:5000/auth/google/callback"
    )

    # GitHub Copilot account connection
    GITHUB_COPILOT_CLIENT_ID = os.getenv("GITHUB_COPILOT_CLIENT_ID", "")
    GITHUB_COPILOT_CLIENT_SECRET = os.getenv("GITHUB_COPILOT_CLIENT_SECRET", "")
    GITHUB_COPILOT_REDIRECT_URI = os.getenv(
        "GITHUB_COPILOT_REDIRECT_URI",
        "http://localhost:5000/api/copilot/github/callback",
    )
    COPILOT_TOKEN_ENCRYPTION_KEY = os.getenv("COPILOT_TOKEN_ENCRYPTION_KEY", "")
    INTEGRATION_ENCRYPTION_KEY = os.getenv("INTEGRATION_ENCRYPTION_KEY", "")

    # Buffer & Google Gemini social content integrations
    PUBLIC_API_URL = os.getenv("PUBLIC_API_URL", "").rstrip("/")
    BUFFER_ALLOW_PUBLISH_NOW = os.getenv("BUFFER_ALLOW_PUBLISH_NOW", "false").lower() in (
        "1",
        "true",
        "yes",
    )
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_TEXT_MODEL = os.getenv("GEMINI_TEXT_MODEL", "gemini-3.8-flash")
    GEMINI_IMAGE_MODEL = os.getenv("GEMINI_IMAGE_MODEL", "gemini-nano-banana-2.1")

    FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")


_runtime_config: dict[str, Any] = {}


def load_config_object(config_object: Any) -> dict[str, Any]:
    """Populate the shared runtime config dictionary from a Config class or mapping."""
    _runtime_config.clear()
    if isinstance(config_object, Mapping):
        for key, value in config_object.items():
            if isinstance(key, str) and key.isupper():
                _runtime_config[key] = value
    else:
        for key in dir(config_object):
            if key.isupper():
                _runtime_config[key] = getattr(config_object, key)
    return _runtime_config


def get_runtime_config() -> dict[str, Any]:
    return _runtime_config


def get_config(key: str, default: Any = None) -> Any:
    """Read a runtime config value from active runtime config, ``Config``, or env."""
    if key in _runtime_config:
        return _runtime_config[key]
    if hasattr(Config, key):
        return getattr(Config, key)
    return os.getenv(key, default)


def get_instance_path() -> Path:
    """Return the runtime instance directory."""
    configured = _runtime_config.get("INSTANCE_PATH")
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[1] / "instance"
