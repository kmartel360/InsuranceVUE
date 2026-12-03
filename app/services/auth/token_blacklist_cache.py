"""Redis fast-path cache for JWT ``TokenBlacklist`` revocation lookups.

Design:
- PostgreSQL (``token_blacklist`` table) remains the durable source of truth.
- When ``REDIS_URL`` is configured, revoked JTIs are mirrored into Redis with a
  TTL matching the token's remaining lifetime (key ``insure:revoked_jti:<jti>``).
- A warm-state sentinel (``insure:revoked_jti:_warm``, TTL 300s) indicates that
  active PostgreSQL revocations have been hydrated into Redis.
  * Hot path: one ``MGET`` checks both ``_warm`` and ``<jti>`` (~0.3 ms, 0 DB
    queries).
  * Cold / post-flush / every 5 min: hydrates active revocations from Postgres
    in a single query, then answers via Redis.
  * Redis unconfigured or unreachable: falls back transparently to PostgreSQL.
"""

from __future__ import annotations

import contextlib
import time
from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Session

import models
from app.observability import get_logger
from app.services.redis_client import get_redis_client

logger = get_logger(__name__)

_KEY_PREFIX = "insure:revoked_jti:"
_SID_KEY_PREFIX = "insure:revoked_sid:"
_WARM_KEY = f"{_KEY_PREFIX}_warm"
_SID_WARM_KEY = f"{_SID_KEY_PREFIX}_warm"
_WARM_TTL_SECONDS = 300
_MIN_JTI_TTL_SECONDS = 60

# If a Redis revocation mirror write fails, bypass the positive-warm cache for
# the warm TTL window so this worker never fails open on a recently revoked token.
_jti_cache_bypass_until: float = 0.0
_sid_cache_bypass_until: float = 0.0


def _remaining_ttl_seconds(expires_at: datetime | None, *, fallback_seconds: int = 86400) -> int:
    if expires_at is None:
        return fallback_seconds
    now = datetime.now(UTC)
    target = expires_at.replace(tzinfo=UTC) if expires_at.tzinfo is None else expires_at
    delta = int((target - now).total_seconds())
    return max(_MIN_JTI_TTL_SECONDS, delta)


def mark_jti_revoked_in_cache(jti: str, expires_at: datetime | None = None) -> None:
    """Mirror a newly revoked JTI into Redis; fail safe if Redis write fails."""
    global _jti_cache_bypass_until
    client = get_redis_client()
    if client is None or not jti:
        return
    ttl = _remaining_ttl_seconds(expires_at)
    try:
        client.set(f"{_KEY_PREFIX}{jti}", "1", ex=ttl)
    except Exception as exc:
        _jti_cache_bypass_until = time.monotonic() + _WARM_TTL_SECONDS
        with contextlib.suppress(Exception):
            client.delete(_WARM_KEY)
        logger.warning(
            "auth.token_blacklist.redis_write_failed",
            error=exc.__class__.__name__,
        )


def _hydrate_from_db(session: Session, client: Any) -> set[str]:
    """Load all unexpired revoked JTIs from Postgres into Redis and set ``_warm``."""
    now_naive = datetime.now(UTC).replace(tzinfo=None)
    rows = session.execute(
        sa.select(models.TokenBlacklist.jti, models.TokenBlacklist.expires_at).where(
            sa.or_(
                models.TokenBlacklist.expires_at.is_(None),
                models.TokenBlacklist.expires_at > now_naive,
            )
        )
    ).all()

    active_jtis: set[str] = set()
    try:
        pipe = client.pipeline(transaction=False)
        for row_jti, row_expires_at in rows:
            if not row_jti:
                continue
            jti_str = str(row_jti)
            active_jtis.add(jti_str)
            pipe.set(f"{_KEY_PREFIX}{jti_str}", "1", ex=_remaining_ttl_seconds(row_expires_at))
        pipe.set(_WARM_KEY, "1", ex=_WARM_TTL_SECONDS)
        pipe.execute()
    except Exception as exc:
        logger.warning(
            "auth.token_blacklist.redis_hydrate_failed",
            error=exc.__class__.__name__,
        )
        # Still return accurate DB truth even if Redis write failed
        for row_jti, _ in rows:
            if row_jti:
                active_jtis.add(str(row_jti))
    return active_jtis


def is_jti_revoked(session: Session, jti: str) -> bool:
    """Return ``True`` if ``jti`` is revoked (Redis fast path with Postgres fallback)."""
    if not jti:
        return False

    client = get_redis_client()
    if client is not None and time.monotonic() >= _jti_cache_bypass_until:
        try:
            values: Any = client.mget(_WARM_KEY, f"{_KEY_PREFIX}{jti}")
            if isinstance(values, (list, tuple)) and len(values) == 2:
                warm_val, revoked_val = values
                if revoked_val is not None:
                    return True
                if warm_val is not None:
                    return False
                # Redis is reachable but cold — hydrate active JTIs from Postgres once.
                active_jtis = _hydrate_from_db(session, client)
                return jti in active_jtis
        except Exception as exc:
            logger.warning(
                "auth.token_blacklist.redis_fallback",
                error=exc.__class__.__name__,
            )

    # Postgres fallback (also used when REDIS_URL is unset, e.g. dev/tests)
    revoked = session.execute(
        sa.select(models.TokenBlacklist.id).where(models.TokenBlacklist.jti == jti).limit(1)
    ).scalar_one_or_none()
    return revoked is not None


def _hydrate_revoked_sessions_from_db(session: Session, client: Any) -> set[str]:
    """Load unexpired revoked refresh-session JTIs from Postgres into Redis."""
    now_naive = datetime.now(UTC).replace(tzinfo=None)
    rows = session.execute(
        sa.select(models.RefreshToken.jti, models.RefreshToken.expires_at).where(
            models.RefreshToken.revoked.is_(True),
            sa.or_(
                models.RefreshToken.expires_at.is_(None),
                models.RefreshToken.expires_at > now_naive,
            ),
        )
    ).all()

    revoked_sids: set[str] = set()
    try:
        pipe = client.pipeline(transaction=False)
        for row_sid, row_expires_at in rows:
            if not row_sid:
                continue
            sid_str = str(row_sid)
            revoked_sids.add(sid_str)
            pipe.set(f"{_SID_KEY_PREFIX}{sid_str}", "1", ex=_remaining_ttl_seconds(row_expires_at))
        pipe.set(_SID_WARM_KEY, "1", ex=_WARM_TTL_SECONDS)
        pipe.execute()
    except Exception as exc:
        logger.warning(
            "auth.session_revocation.redis_hydrate_failed",
            error=exc.__class__.__name__,
        )
        for row_sid, _ in rows:
            if row_sid:
                revoked_sids.add(str(row_sid))
    return revoked_sids


def mark_session_revoked_in_cache(sid: str, expires_at: datetime | None = None) -> None:
    """Mirror a revoked refresh-session ``sid`` into Redis; fail safe if write fails."""
    global _sid_cache_bypass_until
    client = get_redis_client()
    if client is None or not sid:
        return
    ttl = _remaining_ttl_seconds(expires_at, fallback_seconds=86400)
    try:
        client.set(f"{_SID_KEY_PREFIX}{sid}", "1", ex=ttl)
    except Exception as exc:
        _sid_cache_bypass_until = time.monotonic() + _WARM_TTL_SECONDS
        with contextlib.suppress(Exception):
            client.delete(_SID_WARM_KEY)
        logger.warning(
            "auth.session_revocation.redis_write_failed",
            error=exc.__class__.__name__,
        )


def is_session_revoked(session: Session, sid: str) -> bool:
    """Return ``True`` if the session ``sid`` (refresh token JTI) has been revoked."""
    if not sid:
        return False

    client = get_redis_client()
    if client is not None and time.monotonic() >= _sid_cache_bypass_until:
        try:
            values: Any = client.mget(_SID_WARM_KEY, f"{_SID_KEY_PREFIX}{sid}")
            if isinstance(values, (list, tuple)) and len(values) == 2:
                warm_val, revoked_val = values
                if revoked_val is not None:
                    return True
                if warm_val is not None:
                    return False
                revoked_sids = _hydrate_revoked_sessions_from_db(session, client)
                return sid in revoked_sids
        except Exception as exc:
            logger.warning(
                "auth.session_revocation.redis_fallback",
                error=exc.__class__.__name__,
            )

    revoked = session.execute(
        sa.select(models.RefreshToken.id)
        .where(
            models.RefreshToken.jti == sid,
            models.RefreshToken.revoked.is_(True),
        )
        .limit(1)
    ).scalar_one_or_none()
    return revoked is not None
