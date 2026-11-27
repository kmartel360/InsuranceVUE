"""Regression tests for Track 4 production operations hardening."""

from __future__ import annotations

from pathlib import Path

from app.config import _build_db_connect_args

_ROOT = Path(__file__).resolve().parents[1]


def test_build_db_connect_args_sets_postgres_timeouts_and_honors_env(monkeypatch):
    monkeypatch.delenv("DB_CONNECT_TIMEOUT", raising=False)
    monkeypatch.delenv("DB_STATEMENT_TIMEOUT_MS", raising=False)
    monkeypatch.delenv("DB_IDLE_TX_TIMEOUT_MS", raising=False)

    args = _build_db_connect_args("postgresql+psycopg://user:pass@db:5432/app")
    assert args["connect_timeout"] == 10
    assert "-c statement_timeout=60000" in args["options"]
    assert "-c idle_in_transaction_session_timeout=60000" in args["options"]

    monkeypatch.setenv("DB_CONNECT_TIMEOUT", "5")
    monkeypatch.setenv("DB_STATEMENT_TIMEOUT_MS", "0")
    monkeypatch.setenv("DB_IDLE_TX_TIMEOUT_MS", "15000")
    custom = _build_db_connect_args("postgresql+psycopg://user:pass@db:5432/app")
    assert custom == {
        "connect_timeout": 5,
        "options": "-c idle_in_transaction_session_timeout=15000",
    }

    assert _build_db_connect_args("sqlite:///:memory:") == {}


def test_gunicorn_config_defines_asgi_worker_and_recycling_guards():
    import importlib.util  # noqa: PLC0415

    spec = importlib.util.spec_from_file_location("repo_gunicorn_conf", _ROOT / "gunicorn.conf.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    assert mod.worker_class == "uvicorn.workers.UvicornWorker"
    assert mod.graceful_timeout >= 15
    assert mod.keepalive >= 2
    assert mod.max_requests >= 500
    assert mod.max_requests_jitter >= 50


def test_run_migrations_fails_fast_on_multiple_heads(monkeypatch, capsys):
    import scripts.run_migrations as run_migrations_mod  # noqa: PLC0415

    class _FakeScriptDir:
        def get_heads(self) -> list[str]:
            return ["rev_a", "rev_b"]

    monkeypatch.setattr(
        run_migrations_mod.ScriptDirectory,
        "from_config",
        staticmethod(lambda _cfg: _FakeScriptDir()),
    )

    rc = run_migrations_mod.run_migrations()
    captured = capsys.readouterr()
    assert rc == 1
    assert "Expected exactly 1 Alembic head revision" in captured.err


def test_entrypoint_and_dockerfile_fail_fast_without_dead_copilot_step():
    entrypoint = (_ROOT / "docker-entrypoint.sh").read_text(encoding="utf-8")
    assert "Migrations failed, but continuing" not in entrypoint
    assert "scripts/run_migrations.py" in entrypoint

    dockerfile = (_ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "download-runtime" not in dockerfile
    assert "COPILOT_CLI_EXTRACT_DIR" not in dockerfile
