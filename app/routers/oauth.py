"""FastAPI OAuth Callback & Integration Router (Google OAuth + GitHub Copilot).

Replaces legacy Flask blueprints:
- ``app/api/google_auth.py`` (``GET /auth/google/callback`` — shared redirect URI for
  Google Sign-In ``login``, ``login_link``, and Google Calendar/Contacts ``connect``)
- ``app/api/copilot_integration.py`` (``/api/copilot/github/*`` — GitHub Copilot OAuth
  account linking & isolated campaign-copy endpoint)
"""

from __future__ import annotations

import os
from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
from fastapi import Depends, Query, Request, status
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

import models
from app.config import get_config, is_development_env
from app.extensions import db
from app.fastapi_deps import get_current_user, get_db, resolve_user_from_request
from app.observability import bind_actor, get_logger
from app.routers.auth import _set_auth_cookies
from app.routers.base import create_router
from app.schemas.auth import MessageResponse
from app.schemas.oauth import (
    BufferConnectRequest,
    BufferIntegrationStatusResponse,
    GeminiConnectRequest,
    GeminiIntegrationStatusResponse,
    GitHubCopilotConnectUrlResponse,
    GitHubCopilotStatusResponse,
)
from app.services.auth.auth_service import generate_access_token, generate_refresh_token
from app.services.auth.rate_limit import rate_limit
from app.services.buffer import buffer_service
from app.services.copilot import github_oauth_service as github_oauth
from app.services.gemini import social_generation_service as gemini_service
from app.services.google import oauth_service
from app.services.google.logging_setup import get_google_auth_logger
from app.services.integrations.crypto import (
    IntegrationCryptoError,
    encrypt_secret,
    is_encryption_configured,
)
from app.utils.core.audit import create_audit_log

logger = get_logger(__name__)

router = create_router(prefix="", tags=["OAuth & Integrations"])


def _google_frontend_base() -> str:
    return str(get_config("FRONTEND_URL", "https://insure.kmartel.com") or "https://insure.kmartel.com").rstrip("/")


def _copilot_frontend_redirect(result: str) -> str:
    base = str(get_config("FRONTEND_URL", "http://localhost:5173") or "http://localhost:5173").rstrip("/")
    return f"{base}/account-settings?tab=integrations&{result}"


# ===========================================================================
# Google OAuth Callback (GET /auth/google/callback)
# ===========================================================================


@router.get(
    "/auth/google/callback",
    include_in_schema=False,
    dependencies=[Depends(rate_limit("auth.google.callback", limits=((30, 60),)))],
)
def google_oauth_callback(
    request: Request,
    error: str | None = Query(default=None),
    code: str = Query(default=""),
    state: str = Query(default=""),
    session: Session = Depends(get_db),
) -> RedirectResponse:
    """Handle redirect from Google — dispatches by signed ``state.purpose``."""
    if is_development_env() or get_config("TESTING"):
        os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")
    os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")

    frontend_base = _google_frontend_base()
    gauth_log = get_google_auth_logger()
    redacted_args = {
        k: ("<redacted>" if k in ("code", "state") else v)
        for k, v in request.query_params.items()
    }
    remote_addr = request.client.host if request.client else None
    gauth_log.info("oauth_callback: incoming request args=%s remote_addr=%s", redacted_args, remote_addr)

    if error:
        logger.warning("auth.google.callback.denied", error=error)
        gauth_log.warning("oauth_callback: Google returned error=%s", error)
        resp = RedirectResponse(
            url=f"{frontend_base}/account-settings?google_error=access_denied",
            status_code=status.HTTP_302_FOUND,
        )
        oauth_service.clear_oauth_state_cookie(resp)
        return resp

    if not code or not state:
        logger.warning("auth.google.callback.missing_params", has_code=bool(code), has_state=bool(state))
        gauth_log.error("oauth_callback: missing code or state (code_present=%s state_present=%s)", bool(code), bool(state))
        resp = RedirectResponse(
            url=f"{frontend_base}/account-settings?google_error=invalid_response",
            status_code=status.HTTP_302_FOUND,
        )
        oauth_service.clear_oauth_state_cookie(resp)
        return resp

    state_payload = oauth_service.verify_state_token(state)
    if not state_payload:
        logger.warning("auth.google.callback.invalid_state")
        gauth_log.error("oauth_callback: invalid or expired state token (state_len=%s)", len(state))
        resp = RedirectResponse(
            url=f"{frontend_base}/account-settings?google_error=state_invalid",
            status_code=status.HTTP_302_FOUND,
        )
        oauth_service.clear_oauth_state_cookie(resp)
        return resp

    purpose = str(state_payload.get("purpose") or "connect")
    raw_uid = state_payload.get("user_id")
    user_id = int(raw_uid) if isinstance(raw_uid, int) else None
    state_nonce = str(state_payload.get("nonce") or "")
    cookie_ok, code_verifier = oauth_service.verify_oauth_cookie_value(
        request.cookies.get(oauth_service.OAUTH_STATE_COOKIE),
        state_nonce,
    )
    if not cookie_ok:
        logger.warning("auth.google.callback.cookie_mismatch", purpose=purpose)
        err_url = (
            f"{frontend_base}/login?google_error=state_invalid"
            if purpose == "login"
            else f"{frontend_base}/account-settings?google_error=state_invalid"
        )
        resp = RedirectResponse(url=err_url, status_code=status.HTTP_302_FOUND)
        oauth_service.clear_oauth_state_cookie(resp)
        return resp

    # If the browser carries an authenticated session cookie on a link/connect flow,
    # ensure the logged-in user matches the state's user_id to prevent cross-account linking.
    if purpose in ("login_link", "connect") and user_id is not None:
        cookie_user = resolve_user_from_request(request, session)
        if cookie_user is not None and cookie_user.id != user_id:
            logger.warning("auth.google.callback.actor_mismatch", purpose=purpose)
            resp = RedirectResponse(
                url=f"{frontend_base}/account-settings?google_error=state_invalid",
                status_code=status.HTTP_302_FOUND,
            )
            oauth_service.clear_oauth_state_cookie(resp)
            return resp

    nonce_fresh = oauth_service.consume_oauth_nonce(state_nonce)
    if not nonce_fresh:
        if purpose == "connect" and user_id is not None:
            existing_user = session.get(models.User, user_id)
            if existing_user and existing_user.google_calendar_refresh_token:
                resp = RedirectResponse(
                    url=f"{frontend_base}/account-settings?google_connected=1",
                    status_code=status.HTTP_302_FOUND,
                )
                oauth_service.clear_oauth_state_cookie(resp)
                return resp
        logger.warning("auth.google.callback.state_replayed", purpose=purpose)
        err_url = (
            f"{frontend_base}/login?google_error=state_invalid"
            if purpose == "login"
            else f"{frontend_base}/account-settings?google_error=state_invalid"
        )
        resp = RedirectResponse(url=err_url, status_code=status.HTTP_302_FOUND)
        oauth_service.clear_oauth_state_cookie(resp)
        return resp

    gauth_log.info("oauth_callback: dispatching purpose=%s user_id=%s", purpose, user_id)

    if purpose == "login_link":
        resp = _handle_google_login_link(
            session, code, state, user_id, frontend_base, code_verifier=code_verifier
        )
    elif purpose == "login":
        resp = _handle_google_login(
            session, code, state, frontend_base, code_verifier=code_verifier
        )
    else:
        resp = _handle_google_connect(
            session, code, state, user_id, frontend_base, code_verifier=code_verifier
        )
    oauth_service.clear_oauth_state_cookie(resp)
    return resp


def _handle_google_connect(
    session: Session,
    code: str,
    state: str,
    user_id: int | None,
    frontend_base: str,
    *,
    code_verifier: str | None = None,
) -> RedirectResponse:
    gauth_log = get_google_auth_logger()
    user = session.get(models.User, user_id) if user_id else None
    if user is None or not user.active:
        gauth_log.error("_handle_connect_callback: user_not_found (user_id=%s)", user_id)
        return RedirectResponse(
            url=f"{frontend_base}/account-settings?google_error=user_not_found",
            status_code=status.HTTP_302_FOUND,
        )

    try:
        if code_verifier:
            creds = oauth_service.exchange_code_for_credentials(
                code, state, code_verifier=code_verifier
            )
        else:
            creds = oauth_service.exchange_code_for_credentials(code, state)
        user.google_calendar_access_token = oauth_service.encrypt_google_token(creds.token)
        user.google_calendar_refresh_token = oauth_service.encrypt_google_token(creds.refresh_token)
        user.google_calendar_token_expiry = creds.expiry

        try:
            user_info = oauth_service.get_userinfo(creds)
            user.google_calendar_email = user_info.get("email")
        except Exception:
            logger.warning("auth.google.connect.userinfo_failed", user_id=user.id)
            gauth_log.exception("_handle_connect_callback: get_userinfo failed for user %s", user.id)
            user.google_calendar_email = None

        bind_actor(user.id, user.email)
        create_audit_log(
            db,
            operation="google_connect",
            entity_type="User",
            entity_id=user.id,
            changes={"google_calendar_email": user.google_calendar_email},
            note="Connected Google Calendar/Contacts OAuth",
        )
        session.commit()
        logger.info("auth.google.connect.succeeded", user_id=user.id)
        gauth_log.info("_handle_connect_callback: SUCCESS user=%s email=%s", user.id, user.google_calendar_email)
    except Exception as exc:
        exc_type = type(exc).__name__
        session.rollback()
        if exc_type == "InvalidGrantError":
            fresh_user = session.get(models.User, user_id) if user_id else None
            if fresh_user and fresh_user.google_calendar_refresh_token:
                logger.warning("auth.google.connect.duplicate_callback_ok", user_id=user_id)
                gauth_log.warning(
                    "_handle_connect_callback: invalid_grant treated as success (duplicate callback) user=%s",
                    user_id,
                )
                return RedirectResponse(
                    url=f"{frontend_base}/account-settings?google_connected=1",
                    status_code=status.HTTP_302_FOUND,
                )
        logger.exception("auth.google.connect.failed", user_id=user_id, exc_type=exc_type)
        gauth_log.exception("_handle_connect_callback: token exchange FAILED user=%s exc_type=%s", user_id, exc_type)
        return RedirectResponse(
            url=f"{frontend_base}/account-settings?google_error=token_exchange_failed",
            status_code=status.HTTP_302_FOUND,
        )

    return RedirectResponse(
        url=f"{frontend_base}/account-settings?google_connected=1",
        status_code=status.HTTP_302_FOUND,
    )


def _handle_google_login_link(
    session: Session,
    code: str,
    state: str,
    user_id: int | None,
    frontend_base: str,
    *,
    code_verifier: str | None = None,
) -> RedirectResponse:
    gauth_log = get_google_auth_logger()
    user = session.get(models.User, user_id) if user_id else None
    if user is None or not user.active:
        gauth_log.error("_handle_login_link_callback: user_not_found (user_id=%s)", user_id)
        return RedirectResponse(
            url=f"{frontend_base}/account-settings?tab=integrations&google_signin_error=user_not_found",
            status_code=status.HTTP_302_FOUND,
        )

    try:
        if code_verifier:
            creds = oauth_service.exchange_code_for_credentials(
                code, state, scopes=oauth_service.LOGIN_SCOPES, code_verifier=code_verifier
            )
        else:
            creds = oauth_service.exchange_code_for_credentials(
                code, state, scopes=oauth_service.LOGIN_SCOPES
            )
        info = oauth_service.get_userinfo(creds)
        sub = info.get("id")
        email = info.get("email")
    except Exception:
        session.rollback()
        logger.exception("auth.google.link.failed", user_id=user_id)
        gauth_log.exception("_handle_login_link_callback: token exchange/userinfo FAILED user=%s", user_id)
        return RedirectResponse(
            url=f"{frontend_base}/account-settings?tab=integrations&google_signin_error=token_exchange_failed",
            status_code=status.HTTP_302_FOUND,
        )

    if not sub:
        gauth_log.error("_handle_login_link_callback: userinfo response missing sub (user=%s)", user_id)
        return RedirectResponse(
            url=f"{frontend_base}/account-settings?tab=integrations&google_signin_error=invalid_response",
            status_code=status.HTTP_302_FOUND,
        )

    existing_id = session.execute(
        sa.select(models.User.id).where(models.User.google_sub == sub, models.User.id != user.id).limit(1)
    ).scalar_one_or_none()
    if existing_id is not None:
        logger.warning("auth.google.link.already_linked", user_id=user.id, existing_user_id=existing_id)
        gauth_log.warning("_handle_login_link_callback: sub already linked to user %s", existing_id)
        return RedirectResponse(
            url=f"{frontend_base}/account-settings?tab=integrations&google_signin_error=already_linked",
            status_code=status.HTTP_302_FOUND,
        )

    user.google_sub = sub
    user.google_login_email = email
    bind_actor(user.id, user.email)
    create_audit_log(
        db,
        operation="google_signin_link",
        entity_type="User",
        entity_id=user.id,
        changes={"google_login_email": email},
        note="Linked Google Sign-In identity",
    )
    session.commit()
    logger.info("auth.google.link.succeeded", user_id=user.id)
    gauth_log.info("_handle_login_link_callback: SUCCESS user=%s email=%s", user.id, email)
    return RedirectResponse(
        url=f"{frontend_base}/account-settings?tab=integrations&google_signin_linked=1",
        status_code=status.HTTP_302_FOUND,
    )


def _handle_google_login(
    session: Session,
    code: str,
    state: str,
    frontend_base: str,
    *,
    code_verifier: str | None = None,
) -> RedirectResponse:
    gauth_log = get_google_auth_logger()
    try:
        if code_verifier:
            creds = oauth_service.exchange_code_for_credentials(
                code, state, scopes=oauth_service.LOGIN_SCOPES, code_verifier=code_verifier
            )
        else:
            creds = oauth_service.exchange_code_for_credentials(
                code, state, scopes=oauth_service.LOGIN_SCOPES
            )
        info = oauth_service.get_userinfo(creds)
        sub = info.get("id")
    except Exception:
        logger.exception("auth.google.login.exchange_failed")
        gauth_log.exception("_handle_login_callback: token exchange/userinfo FAILED")
        return RedirectResponse(
            url=f"{frontend_base}/login?google_error=token_exchange_failed",
            status_code=status.HTTP_302_FOUND,
        )

    if not sub:
        gauth_log.error("_handle_login_callback: userinfo response missing sub")
        return RedirectResponse(
            url=f"{frontend_base}/login?google_error=invalid_response",
            status_code=status.HTTP_302_FOUND,
        )

    user = session.execute(
        sa.select(models.User).where(models.User.google_sub == sub).limit(1)
    ).scalar_one_or_none()
    if user is None or not user.active:
        logger.warning("auth.google.login.unlinked")
        gauth_log.warning("_handle_login_callback: unlinked/unknown Google account")
        return RedirectResponse(
            url=f"{frontend_base}/login?google_error=account_not_linked",
            status_code=status.HTTP_302_FOUND,
        )

    import uuid as _uuid

    session_jti = str(_uuid.uuid4())
    access_token = generate_access_token(user, session_jti=session_jti)
    refresh_token = generate_refresh_token(session, user, jti=session_jti)

    resp = RedirectResponse(
        url=f"{frontend_base}/accounts?google_login=1",
        status_code=status.HTTP_302_FOUND,
    )
    _set_auth_cookies(
        resp,
        access_token=access_token,
        refresh_token=refresh_token,
        remember_me=True,
    )
    logger.info("auth.login.succeeded", user_id=user.id, method="google")
    gauth_log.info("_handle_login_callback: SUCCESS user=%s", user.id)
    return resp


# ===========================================================================
# GitHub Copilot OAuth & Campaign Copy (/api/copilot/github/*)
# ===========================================================================


@router.get("/api/copilot/github/status", response_model=GitHubCopilotStatusResponse)
def copilot_github_status(
    current_user: models.User = Depends(get_current_user),
) -> Any:
    return {
        "configured": github_oauth.is_configured(),
        "connected": bool(current_user.github_copilot_access_token),
        "username": current_user.github_copilot_username,
        "connected_at": (
            current_user.github_copilot_connected_at.isoformat()
            if current_user.github_copilot_connected_at
            else None
        ),
    }


@router.get("/api/copilot/github/connect-url", response_model=GitHubCopilotConnectUrlResponse)
def copilot_github_connect_url(
    current_user: models.User = Depends(get_current_user),
) -> Any:
    if not github_oauth.is_configured():
        return JSONResponse(
            status_code=503,
            content={"error": "GitHub Copilot integration is not configured."},
        )
    state = github_oauth.make_state_token(current_user.id)
    state_payload = github_oauth.verify_state_token(state) or {}
    resp = JSONResponse(content={"auth_url": github_oauth.build_authorization_url(state)})
    oauth_service.set_oauth_state_cookie(resp, str(state_payload.get("nonce") or ""))
    return resp


@router.get(
    "/api/copilot/github/callback",
    include_in_schema=False,
    dependencies=[Depends(rate_limit("auth.copilot.callback", limits=((30, 60),)))],
)
def copilot_github_callback(
    request: Request,
    error: str | None = Query(default=None),
    code: str = Query(default=""),
    state: str = Query(default=""),
    session: Session = Depends(get_db),
) -> RedirectResponse:
    if error:
        logger.warning("copilot.github.callback.denied", error=error)
        resp = RedirectResponse(
            url=_copilot_frontend_redirect("copilot_error=access_denied"),
            status_code=status.HTTP_302_FOUND,
        )
        oauth_service.clear_oauth_state_cookie(resp)
        return resp

    state_data = github_oauth.verify_state_token(state) if state else None
    if not code or not state_data:
        logger.warning("copilot.github.callback.invalid_state")
        resp = RedirectResponse(
            url=_copilot_frontend_redirect("copilot_error=state_invalid"),
            status_code=status.HTTP_302_FOUND,
        )
        oauth_service.clear_oauth_state_cookie(resp)
        return resp

    state_nonce = str(state_data.get("nonce") or "")
    cookie_ok, _ = oauth_service.verify_oauth_cookie_value(
        request.cookies.get(oauth_service.OAUTH_STATE_COOKIE),
        state_nonce,
    )
    if not cookie_ok or not oauth_service.consume_oauth_nonce(state_nonce):
        logger.warning("copilot.github.callback.cookie_or_replay_rejected")
        resp = RedirectResponse(
            url=_copilot_frontend_redirect("copilot_error=state_invalid"),
            status_code=status.HTTP_302_FOUND,
        )
        oauth_service.clear_oauth_state_cookie(resp)
        return resp

    raw_uid = state_data.get("user_id")
    user = session.get(models.User, int(raw_uid)) if isinstance(raw_uid, int) else None
    cookie_user = resolve_user_from_request(request, session)
    if cookie_user is not None and user is not None and cookie_user.id != user.id:
        logger.warning("copilot.github.callback.actor_mismatch")
        resp = RedirectResponse(
            url=_copilot_frontend_redirect("copilot_error=state_invalid"),
            status_code=status.HTTP_302_FOUND,
        )
        oauth_service.clear_oauth_state_cookie(resp)
        return resp
    if user is None or not user.active:
        resp = RedirectResponse(
            url=_copilot_frontend_redirect("copilot_error=user_not_found"),
            status_code=status.HTTP_302_FOUND,
        )
        oauth_service.clear_oauth_state_cookie(resp)
        return resp

    try:
        token_data = github_oauth.exchange_code(code)
        github_user = github_oauth.get_github_user(token_data["access_token"])
        linked_id = session.execute(
            sa.select(models.User.id)
            .where(
                models.User.github_copilot_user_id == github_user["id"],
                models.User.id != user.id,
            )
            .limit(1)
        ).scalar_one_or_none()
        if linked_id is not None:
            return RedirectResponse(
                url=_copilot_frontend_redirect("copilot_error=account_already_linked"),
                status_code=status.HTTP_302_FOUND,
            )

        user.github_copilot_access_token = github_oauth.encrypt_token(token_data["access_token"])
        user.github_copilot_refresh_token = github_oauth.encrypt_token(token_data.get("refresh_token"))
        user.github_copilot_access_token_expires_at = github_oauth.expires_at(token_data, "expires_in")
        user.github_copilot_refresh_token_expires_at = github_oauth.expires_at(
            token_data, "refresh_token_expires_in"
        )
        user.github_copilot_user_id = github_user["id"]
        user.github_copilot_username = str(github_user["login"])[:39]
        user.github_copilot_connected_at = datetime.now(UTC).replace(tzinfo=None)

        bind_actor(user.id, user.email)
        create_audit_log(
            db,
            operation="connect",
            entity_type="user_github_copilot",
            entity_id=user.id,
            note=f"GitHub account {user.github_copilot_username} connected.",
        )
        session.commit()
    except Exception as exc:
        session.rollback()
        logger.warning(
            "copilot.github.callback.failed",
            user_id=user.id,
            exc_type=type(exc).__name__,
        )
        return RedirectResponse(
            url=_copilot_frontend_redirect("copilot_error=connection_failed"),
            status_code=status.HTTP_302_FOUND,
        )

    logger.info("copilot.github.connected", user_id=user.id, github_username=user.github_copilot_username)
    resp = RedirectResponse(
        url=_copilot_frontend_redirect("copilot_connected=1"),
        status_code=status.HTTP_302_FOUND,
    )
    oauth_service.clear_oauth_state_cookie(resp)
    return resp


@router.delete("/api/copilot/github/disconnect", response_model=MessageResponse)
def copilot_github_disconnect(
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    session.execute(
        sa.update(models.User)
        .where(models.User.id == current_user.id)
        .values(
            github_copilot_access_token=None,
            github_copilot_refresh_token=None,
            github_copilot_access_token_expires_at=None,
            github_copilot_refresh_token_expires_at=None,
            github_copilot_user_id=None,
            github_copilot_username=None,
            github_copilot_connected_at=None,
        )
    )
    create_audit_log(
        db,
        operation="disconnect",
        entity_type="user_github_copilot",
        entity_id=current_user.id,
        note="GitHub Copilot account disconnected.",
    )
    session.commit()
    logger.info("copilot.github.disconnected", user_id=current_user.id)
    return {"message": "GitHub Copilot account disconnected."}


# ===========================================================================
# Buffer Per-User API Integration (/api/integrations/buffer/*)
# ===========================================================================


@router.get("/api/integrations/buffer/status", response_model=BufferIntegrationStatusResponse)
def buffer_integration_status(
    include_channels: bool = Query(default=True),
    current_user: models.User = Depends(get_current_user),
) -> Any:
    connected = bool(current_user.buffer_api_key)
    channels: list[dict[str, Any]] = []
    channel_error: str | None = None
    org_name = current_user.buffer_organization_name

    if connected and include_channels:
        try:
            api_key = buffer_service.get_user_buffer_api_key(current_user)
            info = buffer_service.validate_and_list_channels(api_key, supported_only=True)
            channels = info["channels"]
            org_name = info["organization_name"] or org_name
        except buffer_service.BufferIntegrationError as exc:
            channel_error = str(exc)

    return {
        "configured": is_encryption_configured(),
        "connected": connected,
        "organization_name": org_name,
        "connected_at": (
            current_user.buffer_connected_at.isoformat()
            if current_user.buffer_connected_at
            else None
        ),
        "publish_now_enabled": bool(get_config("BUFFER_ALLOW_PUBLISH_NOW", False)),
        "channels": channels,
        "channel_error": channel_error,
    }


@router.post("/api/integrations/buffer/connect", response_model=BufferIntegrationStatusResponse)
def buffer_integration_connect(
    payload: BufferConnectRequest,
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    if not is_encryption_configured():
        return JSONResponse(
            status_code=503,
            content={
                "error": "Integration encryption is not configured on the server.",
            },
        )

    try:
        info = buffer_service.validate_and_list_channels(payload.api_key, supported_only=True)
        encrypted = encrypt_secret(payload.api_key)
    except buffer_service.BufferIntegrationError as exc:
        return JSONResponse(
            status_code=exc.status_code,
            content={"success": False, "error": str(exc), "message": str(exc)},
        )
    except IntegrationCryptoError as exc:
        return JSONResponse(
            status_code=503,
            content={"success": False, "error": str(exc), "message": str(exc)},
        )

    now = datetime.now(UTC).replace(tzinfo=None)
    user = session.get(models.User, current_user.id)
    if user is None:
        return JSONResponse(status_code=404, content={"error": "User not found."})

    user.buffer_api_key = encrypted
    user.buffer_organization_id = (info["organization_id"] or "")[:128] or None
    user.buffer_organization_name = (info["organization_name"] or "")[:255] or None
    user.buffer_connected_at = now
    create_audit_log(
        db,
        operation="connect",
        entity_type="user_buffer",
        entity_id=user.id,
        note=f"Connected Buffer account ({len(info['channels'])} supported channels).",
    )
    session.commit()
    logger.info(
        "integrations.buffer.connected",
        user_id=user.id,
        channel_count=len(info["channels"]),
    )
    return {
        "configured": True,
        "connected": True,
        "organization_name": user.buffer_organization_name,
        "connected_at": user.buffer_connected_at.isoformat(),
        "publish_now_enabled": bool(get_config("BUFFER_ALLOW_PUBLISH_NOW", False)),
        "channels": info["channels"],
        "channel_error": None,
    }


@router.delete("/api/integrations/buffer/disconnect", response_model=MessageResponse)
def buffer_integration_disconnect(
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    session.execute(
        sa.update(models.User)
        .where(models.User.id == current_user.id)
        .values(
            buffer_api_key=None,
            buffer_organization_id=None,
            buffer_organization_name=None,
            buffer_connected_at=None,
        )
    )
    create_audit_log(
        db,
        operation="disconnect",
        entity_type="user_buffer",
        entity_id=current_user.id,
        note="Buffer account disconnected.",
    )
    session.commit()
    logger.info("integrations.buffer.disconnected", user_id=current_user.id)
    return {"message": "Buffer account disconnected."}


# ===========================================================================
# Google Gemini Per-User API Integration (/api/integrations/gemini/*)
# ===========================================================================


@router.get("/api/integrations/gemini/status", response_model=GeminiIntegrationStatusResponse)
def gemini_integration_status(
    current_user: models.User = Depends(get_current_user),
) -> Any:
    try:
        api_key, source = gemini_service.resolve_gemini_api_key(current_user)
    except gemini_service.GeminiIntegrationError:
        api_key, source = None, "none"

    server_key = bool(str(get_config("GEMINI_API_KEY", "") or "").strip())
    return {
        "configured": is_encryption_configured() or server_key,
        "connected": bool(api_key),
        "source": source,
        "connected_at": (
            current_user.gemini_connected_at.isoformat()
            if current_user.gemini_connected_at and source == "user"
            else None
        ),
        "text_model": gemini_service.get_text_model(),
        "image_model": gemini_service.get_image_model(),
    }


@router.post("/api/integrations/gemini/connect", response_model=GeminiIntegrationStatusResponse)
def gemini_integration_connect(
    payload: GeminiConnectRequest,
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    if not is_encryption_configured():
        return JSONResponse(
            status_code=503,
            content={
                "error": "Integration encryption is not configured on the server.",
            },
        )

    try:
        models_info = gemini_service.validate_api_key(payload.api_key)
        encrypted = encrypt_secret(payload.api_key)
    except gemini_service.GeminiIntegrationError as exc:
        return JSONResponse(
            status_code=exc.status_code,
            content={"success": False, "error": str(exc), "message": str(exc)},
        )
    except IntegrationCryptoError as exc:
        return JSONResponse(
            status_code=503,
            content={"success": False, "error": str(exc), "message": str(exc)},
        )

    now = datetime.now(UTC).replace(tzinfo=None)
    user = session.get(models.User, current_user.id)
    if user is None:
        return JSONResponse(status_code=404, content={"error": "User not found."})

    user.gemini_api_key = encrypted
    user.gemini_connected_at = now
    create_audit_log(
        db,
        operation="connect",
        entity_type="user_gemini",
        entity_id=user.id,
        note="Connected personal Google Gemini API key.",
    )
    session.commit()
    logger.info("integrations.gemini.connected", user_id=user.id)
    return {
        "configured": True,
        "connected": True,
        "source": "user",
        "connected_at": user.gemini_connected_at.isoformat(),
        "text_model": models_info["text_model"],
        "image_model": models_info["image_model"],
    }


@router.delete("/api/integrations/gemini/disconnect", response_model=MessageResponse)
def gemini_integration_disconnect(
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    session.execute(
        sa.update(models.User)
        .where(models.User.id == current_user.id)
        .values(
            gemini_api_key=None,
            gemini_connected_at=None,
        )
    )
    create_audit_log(
        db,
        operation="disconnect",
        entity_type="user_gemini",
        entity_id=current_user.id,
        note="Google Gemini API key removed.",
    )
    session.commit()
    logger.info("integrations.gemini.disconnected", user_id=current_user.id)
    return {"message": "Google Gemini API key disconnected."}
