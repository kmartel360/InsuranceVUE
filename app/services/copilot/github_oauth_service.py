"""GitHub OAuth and encrypted credential helpers for Copilot account linking."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import jwt
import requests
from cryptography.fernet import Fernet, InvalidToken
from flask import current_app

from app.extensions import db
import models


class CopilotIntegrationError(Exception):
    """Raised when GitHub linking is unavailable or its credentials are invalid."""


def _fernet() -> Fernet:
    key = current_app.config.get("COPILOT_TOKEN_ENCRYPTION_KEY", "")
    if not key:
        raise CopilotIntegrationError("Copilot token encryption is not configured.")
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError):
        raise CopilotIntegrationError("Copilot token encryption key is invalid.") from None


def is_configured() -> bool:
    if not all((
        current_app.config.get("GITHUB_COPILOT_CLIENT_ID"),
        current_app.config.get("GITHUB_COPILOT_CLIENT_SECRET"),
        current_app.config.get("GITHUB_COPILOT_REDIRECT_URI"),
    )):
        return False
    try:
        _fernet()
    except CopilotIntegrationError:
        return False
    return True


def make_state_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "user_id": user_id,
            "purpose": "github_copilot_link",
            "nonce": secrets.token_urlsafe(24),
            "iat": now,
            "exp": now + timedelta(minutes=10),
        },
        current_app.config["SECRET_KEY"],
        algorithm="HS256",
    )


def verify_state_token(token: str) -> dict | None:
    try:
        payload = jwt.decode(
            token,
            current_app.config["SECRET_KEY"],
            algorithms=["HS256"],
            options={"require": ["exp", "iat", "nonce", "user_id", "purpose"]},
        )
    except jwt.InvalidTokenError:
        return None
    if payload.get("purpose") != "github_copilot_link":
        return None
    return payload


def build_authorization_url(state: str) -> str:
    params = {
        "client_id": current_app.config["GITHUB_COPILOT_CLIENT_ID"],
        "redirect_uri": current_app.config["GITHUB_COPILOT_REDIRECT_URI"],
        "state": state,
    }
    return f"https://github.com/login/oauth/authorize?{urlencode(params)}"


def exchange_code(code: str) -> dict:
    response = requests.post(
        "https://github.com/login/oauth/access_token",
        headers={"Accept": "application/json"},
        json={
            "client_id": current_app.config["GITHUB_COPILOT_CLIENT_ID"],
            "client_secret": current_app.config["GITHUB_COPILOT_CLIENT_SECRET"],
            "code": code,
            "redirect_uri": current_app.config["GITHUB_COPILOT_REDIRECT_URI"],
        },
        timeout=(5, 15),
    )
    response.raise_for_status()
    data = response.json()
    if not data.get("access_token") or data.get("error"):
        raise CopilotIntegrationError("GitHub did not return an access token.")
    return data


def refresh_access_token(refresh_token: str) -> dict:
    response = requests.post(
        "https://github.com/login/oauth/access_token",
        headers={"Accept": "application/json"},
        json={
            "client_id": current_app.config["GITHUB_COPILOT_CLIENT_ID"],
            "client_secret": current_app.config["GITHUB_COPILOT_CLIENT_SECRET"],
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        },
        timeout=(5, 15),
    )
    response.raise_for_status()
    data = response.json()
    if not data.get("access_token") or data.get("error"):
        raise CopilotIntegrationError("GitHub could not refresh the Copilot connection.")
    return data


def provide_github_token(user_id: int, _args) -> dict:
    """Return a valid token to the SDK, refreshing and re-encrypting when needed."""
    user = db.session.get(models.User, user_id)
    if not user or not user.active or not user.github_copilot_access_token:
        raise CopilotIntegrationError("Connect your GitHub Copilot account to continue.")

    access_token = decrypt_token(user.github_copilot_access_token)
    expiry = user.github_copilot_access_token_expires_at
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    refresh_soon = expiry is not None and expiry <= now + timedelta(minutes=5)
    if refresh_soon:
        refresh_token = decrypt_token(user.github_copilot_refresh_token)
        if not refresh_token:
            raise CopilotIntegrationError("Reconnect your GitHub Copilot account to continue.")
        refreshed = refresh_access_token(refresh_token)
        access_token = refreshed["access_token"]
        user.github_copilot_access_token = encrypt_token(access_token)
        if refreshed.get("refresh_token"):
            user.github_copilot_refresh_token = encrypt_token(refreshed["refresh_token"])
        user.github_copilot_access_token_expires_at = expires_at(refreshed, "expires_in")
        user.github_copilot_refresh_token_expires_at = expires_at(
            refreshed, "refresh_token_expires_in"
        ) or user.github_copilot_refresh_token_expires_at
        db.session.commit()
        expiry = user.github_copilot_access_token_expires_at

    seconds_remaining = int((expiry - now).total_seconds()) if expiry else 8 * 60 * 60
    if seconds_remaining <= 0:
        raise CopilotIntegrationError("Reconnect your GitHub Copilot account to continue.")
    return {
        "kind": "token",
        "accessToken": access_token,
        "expiresIn": seconds_remaining,
    }


def get_github_user(access_token: str) -> dict:
    response = requests.get(
        "https://api.github.com/user",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {access_token}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        timeout=(5, 15),
    )
    response.raise_for_status()
    data = response.json()
    if not isinstance(data.get("id"), int) or not data.get("login"):
        raise CopilotIntegrationError("GitHub returned an incomplete user profile.")
    return data


def encrypt_token(token: str | None) -> str | None:
    if not token:
        return None
    return _fernet().encrypt(token.encode("utf-8")).decode("ascii")


def decrypt_token(token: str | None) -> str | None:
    if not token:
        return None
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeEncodeError):
        raise CopilotIntegrationError("Stored Copilot credentials cannot be decrypted.") from None


def expires_at(token_data: dict, key: str) -> datetime | None:
    seconds = token_data.get(key)
    if not isinstance(seconds, (int, float)) or isinstance(seconds, bool) or seconds <= 0:
        return None
    return datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(seconds=seconds)