"""Authorization helpers: token creation and decoding.

This module centralizes JWT creation/validation and refresh-token persistence
so blueprints can import it directly without relying on `app._create_tokens`.
Functions perform lazy imports of `models` to avoid circular imports at module
import time.

Functions:
- create_tokens(user, *, secret=None, now=None) -> (access_token, refresh_token, rt_or_none)
- decode_token(token, *, secret=None) -> payload | {"error": ...}
"""
from datetime import datetime, timedelta, date
import hashlib
import jwt
from flask import current_app


def create_tokens(user, *, secret: str | None = None, now: datetime | None = None):
    """Create access and refresh JWTs for a `User` object and persist refresh token hash.

    Returns (access_token, refresh_token, RefreshTokenRow|None).
    """
    now = now or datetime.utcnow()
    secret = secret or current_app.config.get("SECRET_KEY")

    # Use email as the subject claim (fall back to username for backward compatibility)
    user_identifier = user.email or user.username
    
    access_payload = {
        "sub": user_identifier,
        "iat": now,
        "exp": now + timedelta(minutes=15),
        "type": "access",
    }
    refresh_payload = {
        "sub": user_identifier,
        "iat": now,
        "exp": now + timedelta(days=30),
        "type": "refresh",
    }
    access_token = jwt.encode(access_payload, secret, algorithm="HS256")
    refresh_token = jwt.encode(refresh_payload, secret, algorithm="HS256")

    rt = None
    try:
        # Lazy import to avoid circular import during app startup
        from models import RefreshToken, db

        token_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
        expires_at = date.today() + timedelta(days=30)
        rt = RefreshToken(
            user_id=user.id,
            token_hash=token_hash,
            issued_at=date.today(),
            expires_at=expires_at,
        )
        try:
            db.session.add(rt)
            db.session.commit()
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass
            rt = None
    except Exception:
        rt = None

    return access_token, refresh_token, rt


def decode_token(token: str, *, secret: str | None = None):
    """Decode a JWT using app's secret. Returns payload dict or an error dict."""
    secret = secret or current_app.config.get("SECRET_KEY")
    try:
        payload = jwt.decode(token, secret, algorithms=["HS256"])
        return payload
    except jwt.ExpiredSignatureError:
        return {"error": "expired"}
    except Exception as e:
        return {"error": str(e)}
