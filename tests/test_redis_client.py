"""Unit and integration tests for Redis connectivity verification."""

from __future__ import annotations

from typing import Any

import redis

from app.services import redis_client


class _FakeRedis:
    def __init__(
        self,
        *,
        ping_result: bool = True,
        ping_error: Exception | None = None,
        version: str = "7.4.2",
        break_get: bool = False,
    ) -> None:
        self.ping_result = ping_result
        self.ping_error = ping_error
        self.version = version
        self.break_get = break_get
        self.store: dict[str, str] = {}
        self.closed = False

    def ping(self) -> bool:
        if self.ping_error is not None:
            raise self.ping_error
        return self.ping_result

    def set(self, key: str, value: str, ex: int | None = None) -> bool:
        self.store[key] = value
        return True

    def get(self, key: str) -> str | None:
        if self.break_get:
            return "corrupted"
        return self.store.get(key)

    def delete(self, key: str) -> int:
        return 1 if self.store.pop(key, None) is not None else 0

    def info(self, section: str = "server") -> dict[str, Any]:
        assert section == "server"
        return {"redis_version": self.version}

    def close(self) -> None:
        self.closed = True


def test_check_redis_unconfigured(monkeypatch):
    redis_client.reset_redis_client()
    monkeypatch.delenv("REDIS_URL", raising=False)

    status = redis_client.check_redis_connection()
    assert status == {
        "configured": False,
        "connected": False,
        "latency_ms": None,
        "server_version": None,
        "error": None,
    }


def test_check_redis_connected_with_round_trip(monkeypatch):
    redis_client.reset_redis_client()
    fake = _FakeRedis(version="7.4.1")
    monkeypatch.setenv("REDIS_URL", "redis://:supersecret@redis:6379/0")
    monkeypatch.setattr(redis.Redis, "from_url", classmethod(lambda cls, *a, **kw: fake))

    status = redis_client.check_redis_connection(verify_round_trip=True)
    assert status["configured"] is True
    assert status["connected"] is True
    assert status["server_version"] == "7.4.1"
    assert isinstance(status["latency_ms"], float)
    assert status["error"] is None
    assert fake.store == {}
    redis_client.reset_redis_client()


def test_check_redis_auth_error_never_leaks_password(monkeypatch):
    redis_client.reset_redis_client()
    fake = _FakeRedis(
        ping_error=redis.AuthenticationError("WRONGPASS invalid username-password pair supersecret")
    )
    monkeypatch.setenv("REDIS_URL", "redis://:supersecret@redis:6379/0")
    monkeypatch.setattr(redis.Redis, "from_url", classmethod(lambda cls, *a, **kw: fake))

    status = redis_client.check_redis_connection()
    assert status["configured"] is True
    assert status["connected"] is False
    assert status["error"] is not None
    assert "supersecret" not in status["error"]
    assert "Authentication failed" in status["error"]
    redis_client.reset_redis_client()


def test_check_redis_connection_error_sanitizes_password(monkeypatch):
    redis_client.reset_redis_client()
    fake = _FakeRedis(
        ping_error=redis.ConnectionError("Error connecting to redis://:topsecret99@redis:6379/0")
    )
    monkeypatch.setenv("REDIS_URL", "redis://:topsecret99@redis:6379/0")
    monkeypatch.setattr(redis.Redis, "from_url", classmethod(lambda cls, *a, **kw: fake))

    status = redis_client.check_redis_connection()
    assert status["configured"] is True
    assert status["connected"] is False
    assert status["error"] is not None
    assert "topsecret99" not in status["error"]
    assert "***" in status["error"]
    redis_client.reset_redis_client()


def test_system_settings_status_includes_redis_health(asgi_client, db, admin_headers, monkeypatch):
    redis_client.reset_redis_client()
    fake = _FakeRedis(version="7.4.3")
    monkeypatch.setenv("REDIS_URL", "redis://:secret@redis:6379/0")
    monkeypatch.setattr(redis.Redis, "from_url", classmethod(lambda cls, *a, **kw: fake))

    resp = asgi_client.get("/api/system-settings/status", headers=admin_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["redis"]["configured"] is True
    assert body["redis"]["connected"] is True
    assert body["redis"]["server_version"] == "7.4.3"
    assert body["redis"]["error"] is None
    redis_client.reset_redis_client()
