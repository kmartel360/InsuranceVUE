"""Authlib-backed OIDC provider registry (Google Sign-In + Keycloak/Entra-ready foundation).

Using Authlib's Starlette/OIDC integration gives us one standards-compliant
OAuth2/OIDC client layer:
- Google Sign-In works immediately via ``GOOGLE_CLIENT_ID`` / ``GOOGLE_CLIENT_SECRET``.
- An external enterprise IdP (Keycloak, Microsoft Entra ID, Okta) can be enabled
  later purely via ``OIDC_ISSUER_URL``, ``OIDC_CLIENT_ID``, ``OIDC_CLIENT_SECRET``,
  and ``OIDC_REDIRECT_URI`` without rewriting auth routes.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from authlib.integrations.starlette_client import OAuth

from app.config import get_config


@dataclass(frozen=True)
class OidcProviderInfo:
    id: str
    name: str
    kind: str  # "password" | "oidc"
    enabled: bool
    login_url: str | None = None


def _google_configured() -> bool:
    return bool(get_config("GOOGLE_CLIENT_ID"))


def _enterprise_oidc_config() -> dict[str, str] | None:
    issuer = str(get_config("OIDC_ISSUER_URL", "") or os.getenv("OIDC_ISSUER_URL", "")).strip()
    client_id = str(get_config("OIDC_CLIENT_ID", "") or os.getenv("OIDC_CLIENT_ID", "")).strip()
    client_secret = str(
        get_config("OIDC_CLIENT_SECRET", "") or os.getenv("OIDC_CLIENT_SECRET", "")
    ).strip()
    if not (issuer and client_id and client_secret):
        return None
    name = str(
        get_config("OIDC_PROVIDER_NAME", "") or os.getenv("OIDC_PROVIDER_NAME", "SSO")
    ).strip() or "SSO"
    return {
        "issuer": issuer.rstrip("/"),
        "client_id": client_id,
        "client_secret": client_secret,
        "name": name,
    }


def get_oidc_registry() -> OAuth:
    """Build an Authlib ``OAuth`` client registry for all configured OIDC providers."""
    oauth = OAuth()

    google_id = str(get_config("GOOGLE_CLIENT_ID", "") or "").strip()
    google_secret = str(get_config("GOOGLE_CLIENT_SECRET", "") or "").strip()
    if google_id and google_secret:
        oauth.register(
            name="google",
            client_id=google_id,
            client_secret=google_secret,
            server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
            client_kwargs={"scope": "openid email profile"},
        )

    enterprise = _enterprise_oidc_config()
    if enterprise is not None:
        oauth.register(
            name="oidc",
            client_id=enterprise["client_id"],
            client_secret=enterprise["client_secret"],
            server_metadata_url=f"{enterprise['issuer']}/.well-known/openid-configuration",
            client_kwargs={"scope": "openid email profile"},
        )

    return oauth


def list_enabled_providers() -> list[dict[str, Any]]:
    """Return login providers currently enabled for the frontend login screen."""
    providers: list[OidcProviderInfo] = [
        OidcProviderInfo(
            id="password",
            name="Email & Password",
            kind="password",
            enabled=True,
            login_url="/api/auth/login",
        ),
    ]
    if _google_configured():
        providers.append(
            OidcProviderInfo(
                id="google",
                name="Google",
                kind="oidc",
                enabled=True,
                login_url="/api/auth/google/login-url",
            )
        )
    enterprise = _enterprise_oidc_config()
    if enterprise is not None:
        providers.append(
            OidcProviderInfo(
                id="oidc",
                name=enterprise["name"],
                kind="oidc",
                enabled=True,
                login_url=None,
            )
        )
    return [
        {
            "id": p.id,
            "name": p.name,
            "kind": p.kind,
            "enabled": p.enabled,
            "login_url": p.login_url,
        }
        for p in providers
    ]
