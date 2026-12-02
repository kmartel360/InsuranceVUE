"""Request metadata extraction for active user sessions (device, IP, location)."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import unquote

import sqlalchemy as sa
from fastapi import Request
from sqlalchemy.orm import Session

import models
from app.services.auth.rate_limit import (
    _client_ip,
    _is_trusted_proxy,
    _trust_cloudflare_header,
    _trusted_proxy_networks,
)

UTC = timezone.utc

_MAX_IP_LEN = 64
_MAX_UA_LEN = 512
_MAX_DEVICE_LEN = 120
_MAX_LOCATION_LEN = 160


@dataclass(frozen=True)
class SessionMetadata:
    ip_address: str | None = None
    user_agent: str | None = None
    device_label: str | None = None
    location: str | None = None


def _clean_header(value: str | None, *, max_len: int) -> str | None:
    if not value:
        return None
    cleaned = unquote(value).strip()
    if not cleaned:
        return None
    # Guard against control characters in untrusted headers
    cleaned = "".join(ch for ch in cleaned if ch >= " " and ch != "\x7f").strip()
    if not cleaned:
        return None
    return cleaned[:max_len]


def parse_device_label(user_agent: str | None) -> str:
    """Return a concise human-readable device/browser label from a User-Agent string."""
    ua = (user_agent or "").strip()
    if not ua:
        return "Unknown device"
    lower = ua.lower()

    # Detect OS / platform first
    if "iphone" in lower:
        os_name = "iPhone"
    elif "ipad" in lower:
        os_name = "iPad"
    elif "android" in lower:
        os_name = "Android"
    elif "windows" in lower:
        os_name = "Windows"
    elif "cros" in lower:
        os_name = "ChromeOS"
    elif "mac os x" in lower or "macintosh" in lower:
        os_name = "macOS"
    elif "linux" in lower:
        os_name = "Linux"
    else:
        os_name = ""

    # Tauri / InsureManager native clients
    if "insuremanager" in lower or "tauri" in lower:
        return f"InsureManager ({os_name})" if os_name else "InsureManager App"

    # Android WebView (used by our Tauri Android APK)
    if os_name == "Android" and ("; wv)" in lower or "version/" in lower and "chrome/" in lower):
        return "Android App (WebView)"

    # Browsers (order matters: Edge/Opera/Brave include Chrome/Safari tokens)
    if "edg/" in lower or "edga/" in lower or "edgios/" in lower:
        browser = "Edge"
    elif "opr/" in lower or "opera" in lower:
        browser = "Opera"
    elif "firefox/" in lower or "fxios/" in lower:
        browser = "Firefox"
    elif "chrome/" in lower or "crios/" in lower:
        browser = "Chrome"
    elif "safari/" in lower:
        browser = "Safari"
    elif "curl/" in lower:
        return "curl"
    elif "python-httpx" in lower or "python-requests" in lower:
        return "API Client"
    elif "testclient" in lower:
        return "TestClient"
    else:
        browser = ""

    if browser and os_name:
        label = f"{browser} on {os_name}"
    elif browser:
        label = browser
    elif os_name:
        label = f"Browser on {os_name}"
    else:
        label = "Unknown device"
    return label[:_MAX_DEVICE_LEN]


def _is_private_or_local_ip(ip_address: str | None) -> bool:
    if not ip_address or ip_address == "unknown":
        return False
    try:
        ip_obj = ipaddress.ip_address(ip_address)
    except ValueError:
        return False
    return bool(ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local)


def extract_location(request: Request | None, ip_address: str | None) -> str | None:
    """Resolve approximate location from trusted Cloudflare geo headers or LAN detection."""
    peer_host = (
        request.client.host
        if (request is not None and request.client and request.client.host)
        else ""
    )
    from_trusted_proxy = bool(peer_host and _is_trusted_proxy(peer_host, _trusted_proxy_networks()))
    if request is not None and from_trusted_proxy and _trust_cloudflare_header():
        city = _clean_header(request.headers.get("CF-IPCity"), max_len=80)
        region = _clean_header(
            request.headers.get("CF-Region-Code") or request.headers.get("CF-Region"),
            max_len=60,
        )
        country = _clean_header(request.headers.get("CF-IPCountry"), max_len=16)

        if country and country.upper() == "T1":
            return "Tor network"
        if country and country.upper() == "XX":
            country = None

        parts: list[str] = []
        for part in (city, region, country.upper() if country and len(country) == 2 else country):
            if part and part not in parts:
                parts.append(part)
        if parts:
            return ", ".join(parts)[:_MAX_LOCATION_LEN]

    if _is_private_or_local_ip(ip_address):
        return "Local network"
    return None


def extract_session_metadata(request: Request | None) -> SessionMetadata:
    """Build ``SessionMetadata`` safely from an incoming FastAPI ``Request``."""
    if request is None:
        return SessionMetadata()

    raw_ip = _client_ip(request)
    ip_address = raw_ip[:_MAX_IP_LEN] if raw_ip and raw_ip != "unknown" else None
    user_agent = _clean_header(request.headers.get("user-agent"), max_len=_MAX_UA_LEN)
    device_label = parse_device_label(user_agent) if user_agent else None
    location = extract_location(request, ip_address)
    return SessionMetadata(
        ip_address=ip_address,
        user_agent=user_agent,
        device_label=device_label,
        location=location,
    )


def touch_session_activity(
    session: Session,
    session_jti: str | None,
    metadata: SessionMetadata,
    *,
    min_interval_seconds: int = 300,
) -> None:
    """Update ``last_seen_at`` (and fresh IP/location/device) on an active refresh session.

    Throttled by ``min_interval_seconds`` so frequent ``/api/auth/verify`` calls do not
    amplify write load.
    """
    if not session_jti:
        return
    record = session.execute(
        sa.select(models.RefreshToken).where(
            models.RefreshToken.jti == session_jti,
            models.RefreshToken.revoked.is_(False),
        )
    ).scalar_one_or_none()
    if record is None:
        return

    now = datetime.now(UTC).replace(tzinfo=None)
    needs_meta_backfill = (
        (metadata.ip_address and not record.ip_address)
        or (metadata.device_label and not record.device_label)
        or (metadata.location and not record.location)
    )
    if (
        not needs_meta_backfill
        and record.last_seen_at is not None
        and (now - record.last_seen_at).total_seconds() < min_interval_seconds
    ):
        return

    record.last_seen_at = now
    if metadata.ip_address:
        record.ip_address = metadata.ip_address
    if metadata.user_agent:
        record.user_agent = metadata.user_agent
    if metadata.device_label:
        record.device_label = metadata.device_label
    if metadata.location:
        record.location = metadata.location
    session.commit()
