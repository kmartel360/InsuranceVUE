"""FastAPI Auth & IAM router (replaces legacy Flask ``auth_bp``)."""

from __future__ import annotations

import secrets
from typing import Any, Literal

from fastapi import BackgroundTasks, Body, Depends, HTTPException, Request, Response, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

import models
from app.config import get_config
from app.fastapi_deps import get_current_user, get_db
from app.observability import get_logger
from app.routers.base import create_router
from app.schemas.auth import (
    AuthProvidersResponse,
    ForgotPasswordRequest,
    GoogleAuthUrlResponse,
    GoogleSignInStatusResponse,
    LoginRequest,
    LoginResponse,
    LogoutRequest,
    MessageResponse,
    RefreshRequest,
    RefreshResponse,
    ResetPasswordRequest,
    VerifyResponse,
)
from app.services.auth import (
    JWT_EXPIRATION_HOURS,
    REFRESH_TOKEN_EXPIRATION_DAYS,
    AuthError,
    authenticate_user,
    list_enabled_providers,
    logout_session,
    rate_limit,
    refresh_session,
    request_password_reset,
    reset_user_password,
    serialize_user,
    unlink_google_identity,
    verify_token,
)

logger = get_logger(__name__)

router = create_router(prefix="/api/auth", tags=["Auth & IAM"])


def _cookie_secure() -> bool:
    from app.config import is_development_env

    return not is_development_env()


def _cookie_samesite(secure: bool) -> Literal["none", "lax"]:
    return "none" if secure else "lax"


def _set_auth_cookies(
    response: Response,
    *,
    access_token: str,
    refresh_token: str | None = None,
    remember_me: bool = True,
) -> str:
    secure = _cookie_secure()
    samesite = _cookie_samesite(secure)
    csrf = secrets.token_hex(32)
    access_max_age = JWT_EXPIRATION_HOURS * 3600 if remember_me else None
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=secure,
        samesite=samesite,
        max_age=access_max_age,
    )
    response.set_cookie(
        key="csrf_token",
        value=csrf,
        httponly=False,
        secure=secure,
        samesite=samesite,
        max_age=access_max_age,
    )
    if refresh_token is not None:
        max_age = REFRESH_TOKEN_EXPIRATION_DAYS * 86400 if remember_me else None
        response.set_cookie(
            key="refresh_token",
            value=refresh_token,
            httponly=True,
            secure=secure,
            samesite=samesite,
            path="/api/auth/refresh",
            max_age=max_age,
        )
    return csrf


def _clear_auth_cookies(response: Response) -> None:
    secure = _cookie_secure()
    samesite = _cookie_samesite(secure)
    for name in ("access_token", "csrf_token"):
        response.delete_cookie(key=name, secure=secure, samesite=samesite)
    response.delete_cookie(
        key="refresh_token",
        path="/api/auth/refresh",
        secure=secure,
        samesite=samesite,
    )


def _extract_bearer_or_cookie(request: Request) -> str:
    token = request.cookies.get("access_token", "")
    if token:
        return token
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header.split(" ", 1)[1]
    return ""


@router.post("/register", status_code=status.HTTP_403_FORBIDDEN)
def register_disabled() -> dict[str, str]:
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={"error": "Registration is disabled. Contact your administrator to create an account."},
    )


@router.post(
    "/login",
    response_model=LoginResponse,
    dependencies=[Depends(rate_limit("auth.login", limits=((20, 60), (100, 3600))))],
)
def login(
    payload: LoginRequest,
    response: Response,
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        user, access_token, refresh_token = authenticate_user(
            session,
            email=payload.email,
            password=payload.password,
            remember_me=payload.remember_me,
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"error": exc.message}) from exc

    csrf = _set_auth_cookies(
        response,
        access_token=access_token,
        refresh_token=refresh_token,
        remember_me=payload.remember_me,
    )
    return {
        "user": serialize_user(user),
        "message": "Login successful",
        "csrf_token": csrf,
        "access_token": access_token,
        "refresh_token": refresh_token,
    }


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: Request,
    response: Response,
    payload: LogoutRequest | None = Body(default=None),
    session: Session = Depends(get_db),
) -> dict[str, str]:
    access_token = _extract_bearer_or_cookie(request)
    body_refresh = payload.refresh_token if payload is not None else ""
    refresh_token = request.cookies.get("refresh_token", "") or body_refresh
    logout_session(session, access_token=access_token, refresh_token=refresh_token)
    _clear_auth_cookies(response)
    return {"message": "Logout successful"}


@router.post(
    "/refresh",
    response_model=RefreshResponse,
    dependencies=[Depends(rate_limit("auth.refresh", limits=((60, 60),)))],
)
def refresh(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = Body(default=None),
    session: Session = Depends(get_db),
) -> dict[str, str]:
    body_refresh = payload.refresh_token.strip() if payload is not None else ""
    refresh_token = request.cookies.get("refresh_token", "").strip() or body_refresh
    try:
        new_access_token, new_refresh_token = refresh_session(session, refresh_token=refresh_token)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"error": exc.message}) from exc

    remember_me = True
    try:
        import jwt as _jwt

        from app.services.auth.auth_service import JWT_ALGORITHM, get_jwt_secret

        rt_claims = _jwt.decode(
            new_refresh_token,
            get_jwt_secret(),
            algorithms=[JWT_ALGORITHM],
            options={"verify_exp": False},
        )
        remember_me = bool(rt_claims.get("remember_me", True))
    except Exception:
        remember_me = True

    csrf = _set_auth_cookies(
        response,
        access_token=new_access_token,
        refresh_token=new_refresh_token,
        remember_me=remember_me,
    )
    return {
        "message": "Token refreshed",
        "csrf_token": csrf,
        "access_token": new_access_token,
        "refresh_token": new_refresh_token,
    }


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit("auth.forgot_password", limits=((5, 60), (20, 3600))))],
)
def forgot_password(
    payload: ForgotPasswordRequest,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_db),
) -> dict[str, str]:
    message = request_password_reset(
        session,
        email=payload.email,
        background_tasks=background_tasks,
    )
    return {"message": message}


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit("auth.reset_password", limits=((10, 60),)))],
)
def reset_password(
    payload: ResetPasswordRequest,
    session: Session = Depends(get_db),
) -> dict[str, str]:
    try:
        reset_user_password(
            session,
            reset_token=payload.reset_token,
            new_password=payload.new_password,
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"error": exc.message}) from exc
    return {"message": "Password reset successful"}


@router.get("/verify", response_model=VerifyResponse)
def verify(
    request: Request,
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    token = _extract_bearer_or_cookie(request)
    if not token:
        raise HTTPException(status_code=401, detail={"error": "No token provided"})
    payload = verify_token(session, token)
    if payload is None:
        raise HTTPException(status_code=401, detail={"error": "Invalid or expired token"})
    user = session.get(models.User, payload["user_id"])
    if user is None or not user.active:
        raise HTTPException(status_code=401, detail={"error": "User not found or inactive"})
    csrf_token = request.cookies.get("csrf_token", "")
    return {"user": serialize_user(user), "csrf_token": csrf_token}


@router.get("/ping", response_class=PlainTextResponse)
def ping() -> str:
    return "auth ok"


@router.get("/providers", response_model=AuthProvidersResponse)
def auth_providers() -> dict[str, Any]:
    """Discover enabled authentication methods (password + configured Authlib OIDC providers)."""
    return {"providers": list_enabled_providers()}


@router.get("/google/login-url", response_model=GoogleAuthUrlResponse)
def google_login_url() -> dict[str, str]:
    if not get_config("GOOGLE_CLIENT_ID"):
        logger.warning("auth.google.not_configured")
        raise HTTPException(status_code=503, detail={"error": "Google sign-in is not configured"})
    from app.services.google import oauth_service

    try:
        state = oauth_service.make_state_token(purpose="login")
        auth_url = oauth_service.build_auth_url(state, scopes=oauth_service.LOGIN_SCOPES)
        return {"auth_url": auth_url}
    except Exception as exc:
        logger.exception("auth.google.login_url_failed")
        raise HTTPException(status_code=500, detail={"error": "Failed to start Google sign-in"}) from exc


@router.get("/google/link-url", response_model=GoogleAuthUrlResponse)
def google_link_url(user: models.User = Depends(get_current_user)) -> dict[str, str]:
    if not get_config("GOOGLE_CLIENT_ID"):
        logger.warning("auth.google.not_configured", user_id=user.id)
        raise HTTPException(status_code=503, detail={"error": "Google sign-in is not configured"})
    from app.services.google import oauth_service

    try:
        state = oauth_service.make_state_token(user.id, purpose="login_link")
        auth_url = oauth_service.build_auth_url(state, scopes=oauth_service.LOGIN_SCOPES)
        return {"auth_url": auth_url}
    except Exception as exc:
        logger.exception("auth.google.link_url_failed", user_id=user.id)
        raise HTTPException(status_code=500, detail={"error": "Failed to start Google sign-in"}) from exc


@router.get("/google/status", response_model=GoogleSignInStatusResponse)
def google_signin_status(user: models.User = Depends(get_current_user)) -> dict[str, Any]:
    return {"linked": bool(user.google_sub), "email": user.google_login_email}


@router.delete("/google/unlink", response_model=MessageResponse)
def google_unlink(
    user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> dict[str, str]:
    unlink_google_identity(session, user)
    return {"message": "Google Sign-In unlinked"}
