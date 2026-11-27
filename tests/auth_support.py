"""Stable signed test credentials for HTTP domain regressions."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt

from app.services.auth.auth_service import JWT_ALGORITHM, get_jwt_secret


def established_session_headers(user):
    """Avoid host-clock issued-at skew in tests unrelated to token freshness."""
    token = jwt.encode(
        {
            "jti": str(uuid4()),
            "type": "access",
            "user_id": user.id,
            "email": user.email,
            "username": user.username,
            "iat": datetime(2020, 1, 1, tzinfo=timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        },
        get_jwt_secret(),
        algorithm=JWT_ALGORITHM,
    )
    return {"Authorization": f"Bearer {token}"}
