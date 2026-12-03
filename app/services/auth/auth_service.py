"""Hardened framework-agnostic authentication service (JWT, Argon2, reset, refresh rotation).

Security improvements over the legacy Flask ``app/auth.py`` implementation:
1. Single-use password reset tokens: reset JTI is persisted in ``TokenBlacklist``
   and all existing ``RefreshToken`` sessions for the user are revoked on reset.
2. Constant-time login verification: runs a dummy Argon2 verify when an email is
   not found to reduce timing-based email enumeration.
3. Transparent Argon2 rehash-on-login when parameters strengthen.
4. Timezone-aware UTC timestamps (no deprecated ``datetime.utcnow()``).
5. Structured ``auth.*`` security event logging via ``app.observability``.
"""

from __future__ import annotations

import os
import smtplib
import uuid
from datetime import UTC, datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

import jwt
import sqlalchemy as sa
from fastapi import BackgroundTasks
from sqlalchemy.orm import Session

import models
from app.config import get_config
from app.observability import get_logger
from app.services.auth.permissions import resolve_effective_access, resolve_user_permissions
from app.services.auth.token_blacklist_cache import (
    is_jti_revoked,
    is_session_revoked,
    mark_jti_revoked_in_cache,
    mark_session_revoked_in_cache,
)
from app.services.auth.session_metadata import SessionMetadata
from app.utils.core.password import check_needs_rehash, hash_password, verify_password

logger = get_logger(__name__)

JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 1
REFRESH_TOKEN_EXPIRATION_DAYS = 30

# Precomputed valid Argon2 hash used for constant-time rejection of unknown emails.
_DUMMY_PASSWORD_HASH = hash_password("dummy-constant-time-verification-secret")


class AuthError(Exception):
    """Typed authentication failure carrying an HTTP status and optional code."""

    def __init__(self, message: str, status_code: int = 401, *, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


def get_jwt_secret() -> str:
    secret = str(get_config("SECRET_KEY", "") or "").strip()
    if not secret:
        raise RuntimeError("SECRET_KEY must be configured for JWT signing and verification.")
    return secret


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _naive_utc(dt: datetime) -> datetime:
    """Return UTC naive datetime matching existing PostgreSQL ``TIMESTAMP`` columns."""
    if dt.tzinfo is not None:
        return dt.astimezone(UTC).replace(tzinfo=None)
    return dt


def serialize_user(user: models.User) -> dict[str, Any]:
    roles: list[Any] = list(getattr(user, "roles", ()) or ())
    effective = resolve_effective_access(user)
    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "active": bool(user.active),
        "is_admin": bool(user.is_admin),
        "brokerage_id": user.brokerage_id,
        "branch_id": user.branch_id,
        "roles": [{"id": role.id, "name": role.name} for role in roles],
        "permissions": resolve_user_permissions(user),
        "effective_scope": effective["scope"],
    }


PASSWORD_RESET_EXPIRATION_HOURS = 1


def _clamped_env_hours(env_var: str, default: int, *, minimum: int = 1, maximum: int = 24) -> int:
    raw = os.environ.get(env_var, "").strip()
    if not raw:
        return default
    try:
        return max(minimum, min(maximum, int(raw)))
    except ValueError:
        return default


def _access_token_expiry_hours(override: int | None = None) -> int:
    if override is not None:
        return override
    return _clamped_env_hours("JWT_ACCESS_EXPIRATION_HOURS", JWT_EXPIRATION_HOURS)


def password_reset_expiry_hours() -> int:
    return _clamped_env_hours("PASSWORD_RESET_EXPIRATION_HOURS", PASSWORD_RESET_EXPIRATION_HOURS)


def generate_access_token(
    user: models.User,
    *,
    expiration_hours: int | None = None,
    token_type: str = "access",
    session_jti: str | None = None,
) -> str:
    now = _utc_now()
    hours = _access_token_expiry_hours(expiration_hours)
    payload: dict[str, Any] = {
        "jti": str(uuid.uuid4()),
        "type": token_type,
        "user_id": user.id,
        "email": user.email,
        "username": user.username,
        "exp": now + timedelta(hours=hours),
        "iat": now,
    }
    if session_jti:
        payload["sid"] = session_jti
    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)


def generate_refresh_token(
    session: Session,
    user: models.User,
    *,
    remember_me: bool = True,
    jti: str | None = None,
    metadata: SessionMetadata | None = None,
) -> str:
    now = _utc_now()
    expires_at = now + timedelta(days=REFRESH_TOKEN_EXPIRATION_DAYS)
    jti = jti or str(uuid.uuid4())
    payload = {
        "jti": jti,
        "type": "refresh",
        "user_id": user.id,
        "remember_me": bool(remember_me),
        "exp": expires_at,
        "iat": now,
    }
    token = jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)
    naive_now = _naive_utc(now)
    record = models.RefreshToken()
    record.jti = jti
    record.user_id = user.id
    record.issued_at = naive_now
    record.expires_at = _naive_utc(expires_at)
    record.last_seen_at = naive_now
    if metadata is not None:
        record.ip_address = metadata.ip_address
        record.user_agent = metadata.user_agent
        record.device_label = metadata.device_label
        record.location = metadata.location
    session.add(record)
    session.commit()
    return token


def verify_token_with_reason(
    session: Session,
    token: str,
    *,
    expected_type: str = "access",
) -> tuple[dict[str, Any] | None, str | None]:
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        return None, "TOKEN_EXPIRED"
    except jwt.InvalidTokenError:
        return None, "TOKEN_INVALID"

    if payload.get("type") != expected_type:
        return None, "TOKEN_INVALID"

    jti = payload.get("jti")
    if jti and is_jti_revoked(session, str(jti)):
        return None, "TOKEN_REVOKED"

    sid = payload.get("sid")
    if sid and is_session_revoked(session, str(sid)):
        return None, "TOKEN_REVOKED"

    return payload, None


def verify_token(
    session: Session,
    token: str,
    *,
    expected_type: str = "access",
) -> dict[str, Any] | None:
    payload, _ = verify_token_with_reason(session, token, expected_type=expected_type)
    return payload


def blacklist_access_token(session: Session, token: str) -> None:
    """Persist a token's ``jti`` in ``token_blacklist`` and mirror to Redis."""
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
    except jwt.InvalidTokenError:
        return
    jti = payload.get("jti")
    user_id = payload.get("user_id")
    if not jti or not isinstance(user_id, int):
        return
    exp_ts = payload.get("exp")
    expires_at = (
        datetime.fromtimestamp(exp_ts, tz=UTC)
        if isinstance(exp_ts, (int, float))
        else _utc_now() + timedelta(hours=JWT_EXPIRATION_HOURS)
    )
    existing = session.execute(
        sa.select(models.TokenBlacklist.id).where(models.TokenBlacklist.jti == jti).limit(1)
    ).scalar_one_or_none()
    if existing is not None:
        mark_jti_revoked_in_cache(str(jti), expires_at)
        return
    entry = models.TokenBlacklist()
    entry.jti = str(jti)
    entry.user_id = user_id
    entry.revoked_at = _naive_utc(_utc_now())
    entry.expires_at = _naive_utc(expires_at)
    session.add(entry)
    mark_jti_revoked_in_cache(str(jti), expires_at)


def authenticate_user(
    session: Session,
    *,
    email: str,
    password: str,
    remember_me: bool = True,
    metadata: SessionMetadata | None = None,
) -> tuple[models.User, str, str]:
    """Validate credentials and mint an ``(user, access_token, refresh_token)`` tuple."""
    normalized_email = email.strip()
    user = session.execute(
        sa.select(models.User).where(sa.func.lower(models.User.email) == normalized_email.lower())
    ).scalar_one_or_none()

    if user is None:
        # Constant-time dummy check reduces timing-based account enumeration.
        verify_password(password, _DUMMY_PASSWORD_HASH)
        logger.warning("auth.login.failed", reason="unknown_email")
        raise AuthError("Invalid email or password", 401)

    if not verify_password(password, user.password):
        logger.warning("auth.login.failed", user_id=user.id, reason="bad_password")
        raise AuthError("Invalid email or password", 401)

    if not user.active:
        logger.warning("auth.login.inactive", user_id=user.id)
        raise AuthError("Account is deactivated", 401)

    if check_needs_rehash(user.password):
        user.password = hash_password(password)
        session.flush()
        logger.info("auth.password.rehashed", user_id=user.id)

    session_jti = str(uuid.uuid4())
    access_token = generate_access_token(user, session_jti=session_jti)
    refresh_token = generate_refresh_token(
        session,
        user,
        remember_me=remember_me,
        jti=session_jti,
        metadata=metadata,
    )
    logger.info("auth.login.succeeded", user_id=user.id, method="password")
    return user, access_token, refresh_token


def logout_session(
    session: Session,
    *,
    access_token: str | None,
    refresh_token: str | None,
) -> None:
    """Blacklist the access token and revoke the associated refresh session."""
    actor_user_id: int | None = None
    session_jtis_to_revoke: set[str] = set()
    if access_token:
        blacklist_access_token(session, access_token)
        try:
            payload = jwt.decode(
                access_token,
                get_jwt_secret(),
                algorithms=[JWT_ALGORITHM],
                options={"verify_exp": False},
            )
            uid = payload.get("user_id")
            if isinstance(uid, int):
                actor_user_id = uid
            # Browser logouts cannot send the HttpOnly refresh_token cookie because
            # its path is scoped to /api/auth/refresh — resolve the session via `sid`.
            sid = payload.get("sid")
            if sid:
                session_jtis_to_revoke.add(str(sid))
        except jwt.InvalidTokenError:
            pass

    if refresh_token:
        try:
            rt_payload = jwt.decode(
                refresh_token,
                get_jwt_secret(),
                algorithms=[JWT_ALGORITHM],
                options={"verify_exp": False},
            )
            rt_jti = rt_payload.get("jti")
            if rt_jti:
                session_jtis_to_revoke.add(str(rt_jti))
        except jwt.InvalidTokenError:
            pass

    for rt_jti in session_jtis_to_revoke:
        rt_record = session.execute(
            sa.select(models.RefreshToken).where(models.RefreshToken.jti == rt_jti)
        ).scalar_one_or_none()
        if rt_record is not None and not rt_record.revoked:
            rt_record.revoked = True
            mark_session_revoked_in_cache(str(rt_record.jti), rt_record.expires_at)
            actor_user_id = actor_user_id or rt_record.user_id

    session.commit()
    logger.info("auth.logout", user_id=actor_user_id)


def refresh_session(
    session: Session,
    *,
    refresh_token: str,
    metadata: SessionMetadata | None = None,
) -> tuple[str, str]:
    """Validate and rotate a refresh token, enforcing replay detection in production."""
    if not refresh_token:
        raise AuthError("Refresh token is required", 401)

    try:
        payload = jwt.decode(refresh_token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        logger.info("auth.refresh.expired")
        raise AuthError("Refresh token has expired, please log in again", 401) from exc
    except jwt.InvalidTokenError as exc:
        logger.warning("auth.refresh.invalid")
        raise AuthError("Invalid refresh token", 401) from exc

    if payload.get("type") != "refresh":
        raise AuthError("Invalid token type", 401)

    jti = payload.get("jti")
    db_token = session.execute(
        sa.select(models.RefreshToken)
        .where(models.RefreshToken.jti == jti)
        .with_for_update()
    ).scalar_one_or_none()
    if db_token is None or db_token.user_id != payload.get("user_id"):
        logger.warning("auth.refresh.unrecognised", user_id=payload.get("user_id"))
        raise AuthError("Refresh token not recognised", 401)

    from app.config import is_development_env

    is_dev = is_development_env()
    if db_token.revoked:
        if not is_dev:
            active_rows = session.execute(
                sa.select(models.RefreshToken.jti, models.RefreshToken.expires_at).where(
                    models.RefreshToken.user_id == db_token.user_id,
                    models.RefreshToken.revoked.is_(False),
                )
            ).all()
            session.execute(
                sa.update(models.RefreshToken)
                .where(
                    models.RefreshToken.user_id == db_token.user_id,
                    models.RefreshToken.revoked.is_(False),
                )
                .values(revoked=True)
            )
            session.commit()
            for row_jti, row_exp in active_rows:
                mark_session_revoked_in_cache(str(row_jti), row_exp)
            logger.warning(
                "auth.refresh.reuse_detected",
                user_id=db_token.user_id,
                action="revoked_all_sessions",
            )
        else:
            logger.warning(
                "auth.refresh.reuse_detected",
                user_id=db_token.user_id,
                action="rejected_dev_mode",
            )
        raise AuthError("Refresh token already used, please log in again", 401)

    user = session.get(models.User, payload["user_id"])
    if user is None or not user.active:
        raise AuthError("User not found or inactive", 401)

    remember_me = bool(payload.get("remember_me", True))

    merged_metadata = SessionMetadata(
        ip_address=(metadata.ip_address if metadata and metadata.ip_address else db_token.ip_address),
        user_agent=(metadata.user_agent if metadata and metadata.user_agent else db_token.user_agent),
        device_label=(metadata.device_label if metadata and metadata.device_label else db_token.device_label),
        location=(metadata.location if metadata and metadata.location else db_token.location),
    )

    if is_dev:
        db_token.last_seen_at = _naive_utc(_utc_now())
        db_token.ip_address = merged_metadata.ip_address
        db_token.user_agent = merged_metadata.user_agent
        db_token.device_label = merged_metadata.device_label
        db_token.location = merged_metadata.location
        session.commit()
        new_access_token = generate_access_token(user, session_jti=str(jti) if jti else None)
        logger.info("auth.refresh.succeeded", user_id=user.id, rotated=False)
        return new_access_token, refresh_token

    db_token.revoked = True
    mark_session_revoked_in_cache(str(db_token.jti), db_token.expires_at)
    next_jti = str(uuid.uuid4())
    new_access_token = generate_access_token(user, session_jti=next_jti)
    new_refresh_token = generate_refresh_token(
        session,
        user,
        remember_me=remember_me,
        jti=next_jti,
        metadata=merged_metadata,
    )
    logger.info("auth.refresh.succeeded", user_id=user.id, rotated=True)
    return new_access_token, new_refresh_token


def _send_reset_email(
    to_email: str,
    reset_token: str,
    *,
    frontend_url: str | None = None,
    expires_hours: int = PASSWORD_RESET_EXPIRATION_HOURS,
) -> None:
    gmail_user = os.environ.get("GMAIL_USER", "").strip()
    gmail_password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()
    resolved_frontend_url = (
        frontend_url
        if frontend_url is not None
        else str(get_config("FRONTEND_URL", "http://localhost:5173"))
    ).rstrip("/")

    if not gmail_user or not gmail_password:
        raise RuntimeError(
            "GMAIL_USER and GMAIL_APP_PASSWORD environment variables must be set "
            "to send password-reset emails."
        )

    expiry_label = f"{expires_hours} hour" if expires_hours == 1 else f"{expires_hours} hours"
    reset_link = f"{resolved_frontend_url}/reset-password?token={reset_token}"
    msg = MIMEMultipart("alternative")
    msg["Subject"] = "InsureManager — Password Reset"
    msg["From"] = f"InsureManager <{gmail_user}>"
    msg["To"] = to_email

    text_body = (
        "You requested a password reset for your InsureManager account.\n\n"
        f"Click the link below to set a new password (expires in {expiry_label}):\n{reset_link}\n\n"
        "If you did not request this, you can safely ignore this email."
    )
    html_body = (
        "<p>You requested a password reset for your <strong>InsureManager</strong> account.</p>"
        f'<p><a href="{reset_link}" style="background:#3B82F6;color:#fff;padding:10px 20px;'
        'border-radius:6px;text-decoration:none;display:inline-block;">Reset Password</a></p>'
        f'<p style="color:#64748b;font-size:12px;">Or paste this URL into your browser:<br>{reset_link}</p>'
        f'<p style="color:#64748b;font-size:12px;">This link expires in {expiry_label}. '
        "If you did not request a password reset, you can safely ignore this email.</p>"
    )
    msg.attach(MIMEText(text_body, "plain"))
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as server:
        server.ehlo()
        server.starttls()
        server.login(gmail_user, gmail_password)
        server.sendmail(gmail_user, to_email, msg.as_string())


def _deliver_reset_email(
    user_id: int,
    to_email: str,
    reset_token: str,
    frontend_url: str,
    expires_hours: int = PASSWORD_RESET_EXPIRATION_HOURS,
) -> None:
    """Deliver a password-reset email safely (designed for FastAPI ``BackgroundTasks``)."""
    try:
        _send_reset_email(
            to_email,
            reset_token,
            frontend_url=frontend_url,
            expires_hours=expires_hours,
        )
        logger.info("auth.password_reset.requested", user_id=user_id, matched=True, sent=True)
    except RuntimeError:
        logger.error("auth.password_reset.smtp_unconfigured", user_id=user_id)
    except Exception:
        logger.exception("auth.password_reset.send_failed", user_id=user_id)


def request_password_reset(
    session: Session,
    *,
    email: str,
    background_tasks: BackgroundTasks | None = None,
) -> str:
    """Send a password reset email if ``email`` matches an active account (never leaks existence).

    When ``background_tasks`` is provided, SMTP delivery runs after the HTTP
    response is sent so ``POST /api/auth/forgot-password`` stays fast and does
    not expose email-existence timing differences.
    """
    normalized = email.strip()
    user = session.execute(
        sa.select(models.User).where(sa.func.lower(models.User.email) == normalized.lower())
    ).scalar_one_or_none()
    generic_message = "If that email is registered, a password reset link has been sent."

    if user is None or not user.active:
        logger.info("auth.password_reset.requested", matched=False)
        return generic_message

    reset_hours = password_reset_expiry_hours()
    frontend_url = str(get_config("FRONTEND_URL", "http://localhost:5173")).rstrip("/")

    reset_token = generate_access_token(
        user,
        expiration_hours=reset_hours,
        token_type="password_reset",
    )
    if background_tasks is not None:
        background_tasks.add_task(
            _deliver_reset_email,
            user.id,
            user.email,
            reset_token,
            frontend_url,
            reset_hours,
        )
    else:
        _deliver_reset_email(user.id, user.email, reset_token, frontend_url, reset_hours)
    return generic_message


def reset_user_password(session: Session, *, reset_token: str, new_password: str) -> None:
    """Complete a password reset, making the token single-use and revoking active sessions."""
    payload = verify_token(session, reset_token, expected_type="password_reset")
    if payload is None:
        logger.warning("auth.password_reset.invalid_token")
        raise AuthError("Invalid or expired reset token", 401)

    user = session.get(models.User, payload["user_id"])
    if user is None:
        raise AuthError("User not found", 404)
    if not user.active:
        logger.warning("auth.password_reset.inactive_user", user_id=user.id)
        raise AuthError("Invalid or expired reset token", 401)

    user.password = hash_password(new_password)
    # Single-use reset token: blacklist its JTI so it cannot be replayed.
    blacklist_access_token(session, reset_token)
    # Invalidate all active refresh tokens (and live access tokens via sid) so stolen sessions cannot survive a reset.
    active_rows = session.execute(
        sa.select(models.RefreshToken.jti, models.RefreshToken.expires_at).where(
            models.RefreshToken.user_id == user.id,
            models.RefreshToken.revoked.is_(False),
        )
    ).all()
    session.execute(
        sa.update(models.RefreshToken)
        .where(
            models.RefreshToken.user_id == user.id,
            models.RefreshToken.revoked.is_(False),
        )
        .values(revoked=True)
    )
    from app.extensions import db
    from app.observability import bind_actor
    from app.utils.core.audit import create_audit_log

    bind_actor(user.id, user.email, brokerage_id=user.brokerage_id, branch_id=user.branch_id)
    create_audit_log(
        db,
        operation="password_reset",
        entity_type="User",
        entity_id=str(user.id),
        note="Password reset completed; active sessions revoked",
    )
    session.commit()
    for row_jti, row_exp in active_rows:
        mark_session_revoked_in_cache(str(row_jti), row_exp)
    logger.info("auth.password_reset.completed", user_id=user.id, sessions_revoked=True)


def unlink_google_identity(session: Session, user: models.User) -> None:
    user.google_sub = None
    user.google_login_email = None
    session.commit()
    logger.info("auth.google.unlinked", user_id=user.id)
