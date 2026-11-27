"""Buffer GraphQL API client for per-user Facebook and Instagram scheduling."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from typing import Any

import requests
import structlog

from app.config import get_config
from app.services.integrations.crypto import (
    IntegrationCryptoError,
    decrypt_secret,
)

logger = structlog.get_logger(__name__)

BUFFER_GRAPHQL_URL = "https://api.buffer.com"
SUPPORTED_SERVICES: tuple[str, ...] = ("facebook", "instagram")
ALLOWED_MODES: tuple[str, ...] = ("draft", "add_to_queue", "custom_scheduled")
_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")

_ORGANIZATIONS_QUERY = """
query GetOrganizations {
  account {
    organizations {
      id
      name
    }
  }
}
""".strip()

_CREATE_POST_MUTATION = """
mutation CreatePost($input: CreatePostInput!) {
  createPost(input: $input) {
    __typename
    ... on PostActionSuccess {
      post {
        id
        status
        dueAt
      }
    }
    ... on MutationError {
      message
    }
  }
}
""".strip()


class BufferIntegrationError(Exception):
    """Raised when Buffer credentials are invalid or a GraphQL request fails."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def get_user_buffer_api_key(user: Any) -> str:
    if not user or not getattr(user, "buffer_api_key", None):
        raise BufferIntegrationError(
            "Connect your Buffer account in Account Settings first.",
            status_code=400,
        )
    try:
        key = decrypt_secret(user.buffer_api_key)
    except IntegrationCryptoError as exc:
        raise BufferIntegrationError(str(exc), status_code=503) from exc
    if not key:
        raise BufferIntegrationError(
            "Connect your Buffer account in Account Settings first.",
            status_code=400,
        )
    return key


def _graphql_request(
    api_key: str,
    query: str,
    variables: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"query": query}
    if variables is not None:
        payload["variables"] = variables

    try:
        response = requests.post(
            BUFFER_GRAPHQL_URL,
            headers={
                "Authorization": f"Bearer {api_key.strip()}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=(5, 20),
        )
    except requests.Timeout as exc:
        raise BufferIntegrationError(
            "Buffer did not respond in time. Please try again.",
            status_code=503,
        ) from exc
    except requests.RequestException as exc:
        logger.warning("buffer.request_failed", exc_type=type(exc).__name__)
        raise BufferIntegrationError(
            "Could not reach Buffer right now. Please try again.",
            status_code=503,
        ) from exc

    if response.status_code in (401, 403):
        raise BufferIntegrationError(
            "Buffer rejected this API key. Verify your Personal API Key from publish.buffer.com/settings/api.",
            status_code=422,
        )
    if response.status_code == 429:
        raise BufferIntegrationError(
            "Buffer API rate limit reached. Please wait a few minutes and try again.",
            status_code=429,
        )
    if response.status_code >= 400:
        detail = f"Buffer returned an error (HTTP {response.status_code})."
        try:
            err_body = response.json()
            if isinstance(err_body, dict) and isinstance(err_body.get("errors"), list) and err_body["errors"]:
                first = err_body["errors"][0]
                if isinstance(first, dict) and first.get("message"):
                    detail = str(first["message"])
        except ValueError:
            pass
        raise BufferIntegrationError(detail, status_code=400)

    try:
        body = response.json()
    except ValueError as exc:
        raise BufferIntegrationError(
            "Buffer returned an unexpected response.",
            status_code=503,
        ) from exc

    if not isinstance(body, dict):
        raise BufferIntegrationError("Buffer returned an unexpected response.", status_code=503)

    errors = body.get("errors")
    if isinstance(errors, list) and errors:
        first = errors[0]
        msg = (
            str(first.get("message"))
            if isinstance(first, dict) and first.get("message")
            else "Buffer rejected the request."
        )
        lowered = msg.lower()
        code = 422 if ("unauthorized" in lowered or "unauthenticated" in lowered or "token" in lowered) else 400
        raise BufferIntegrationError(msg, status_code=code)

    data = body.get("data")
    if not isinstance(data, dict):
        raise BufferIntegrationError("Buffer returned an empty response.", status_code=503)
    return data


def normalize_service(service: Any) -> str:
    value = str(service or "").strip().lower()
    if value in ("fb", "facebook", "facebook_page", "facebook_group"):
        return "facebook"
    if value in ("ig", "instagram", "instagram_business"):
        return "instagram"
    return value


def normalize_post_status(status_value: Any, fallback: str = "queued") -> str:
    value = str(status_value or "").strip().lower()
    if value in ("draft", "idea"):
        return "draft"
    if value in ("buffer", "queued"):
        return "queued"
    if value in ("scheduled", "custom_scheduled", "sending"):
        return "scheduled"
    if value in ("sent", "published"):
        return "sent"
    if value in ("error", "failed"):
        return "error"
    return fallback


def parse_buffer_datetime(value: Any) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if cleaned.endswith("Z"):
        cleaned = f"{cleaned[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(cleaned)
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        return parsed.astimezone(UTC).replace(tzinfo=None)
    return parsed


def _list_org_channels(api_key: str, organization_id: str) -> list[dict[str, Any]]:
    if not _SAFE_ID_RE.fullmatch(organization_id):
        return []
    query = f"""
    query GetChannels {{
      channels(input: {{ organizationId: {json.dumps(organization_id)} }}) {{
        id
        name
        service
      }}
    }}
    """.strip()
    data = _graphql_request(api_key, query)
    raw = data.get("channels")
    return raw if isinstance(raw, list) else []


def validate_and_list_channels(
    api_key: str,
    *,
    supported_only: bool = True,
) -> dict[str, Any]:
    """Verify a Buffer API key and return organization + Facebook/Instagram channels."""
    data = _graphql_request(api_key, _ORGANIZATIONS_QUERY)
    account = data.get("account")
    if not isinstance(account, dict):
        raise BufferIntegrationError(
            "Buffer returned no account data for this API key.",
            status_code=422,
        )

    organizations = account.get("organizations") or []
    org_id: str | None = None
    org_name: str | None = None
    channels: list[dict[str, Any]] = []

    for org in organizations:
        if not isinstance(org, dict) or not org.get("id"):
            continue
        current_org_id = str(org["id"])
        current_org_name = str(org.get("name") or "") or None
        if org_id is None:
            org_id = current_org_id
            org_name = current_org_name

        raw_channels = org.get("channels")
        if not isinstance(raw_channels, list):
            raw_channels = _list_org_channels(api_key, current_org_id)

        for channel in raw_channels:
            if not isinstance(channel, dict) or not channel.get("id"):
                continue
            service = normalize_service(channel.get("service"))
            if supported_only and service not in SUPPORTED_SERVICES:
                continue
            channels.append(
                {
                    "id": str(channel["id"]),
                    "name": str(channel.get("name") or service.title()),
                    "service": service,
                    "organization_id": current_org_id,
                    "organization_name": current_org_name,
                }
            )

    return {
        "organization_id": org_id,
        "organization_name": org_name,
        "channels": channels,
    }


def create_post(
    api_key: str,
    *,
    channel_id: str,
    text: str,
    service: str,
    mode: str,
    due_at: datetime | None = None,
    image_url: str | None = None,
) -> dict[str, Any]:
    """Send a post to Buffer as a draft, queue entry, or custom-scheduled post.

    Immediate publishing (``share_now``) is intentionally disabled by default via
    ``BUFFER_ALLOW_PUBLISH_NOW`` to prevent accidental live posts while testing.
    """
    if mode == "share_now" and not get_config("BUFFER_ALLOW_PUBLISH_NOW", False):
        raise BufferIntegrationError(
            "Immediate publishing to Buffer is disabled for safety. Use Draft, Queue, or Schedule.",
            status_code=403,
        )
    if mode not in ALLOWED_MODES:
        raise BufferIntegrationError(f"Unsupported Buffer delivery mode: {mode}.", status_code=422)

    normalized_service = normalize_service(service)
    if normalized_service not in SUPPORTED_SERVICES:
        raise BufferIntegrationError(
            "Only Facebook and Instagram channels are currently enabled.",
            status_code=422,
        )

    post_input: dict[str, Any] = {
        "text": text,
        "channelId": channel_id,
        "schedulingType": "automatic",
    }

    if mode == "draft":
        post_input["saveToDraft"] = True
    elif mode == "add_to_queue":
        post_input["mode"] = "addToQueue"
    elif mode == "custom_scheduled":
        if due_at is None:
            raise BufferIntegrationError(
                "Choose a scheduled date and time for custom scheduling.",
                status_code=422,
            )
        utc_due = due_at.replace(tzinfo=UTC) if due_at.tzinfo is None else due_at.astimezone(UTC)
        post_input["mode"] = "customScheduled"
        post_input["dueAt"] = utc_due.strftime("%Y-%m-%dT%H:%M:%S.000Z")

    if image_url:
        post_input["assets"] = [{"image": {"url": image_url}}]

    data = _graphql_request(api_key, _CREATE_POST_MUTATION, variables={"input": post_input})
    result = data.get("createPost")
    if not isinstance(result, dict):
        raise BufferIntegrationError("Buffer did not return a post result.", status_code=503)

    if result.get("__typename") == "MutationError" or (
        result.get("message") and not result.get("post")
    ):
        raise BufferIntegrationError(
            str(result.get("message") or "Buffer rejected the post."),
            status_code=422,
        )

    post = result.get("post")
    if not isinstance(post, dict) or not post.get("id"):
        raise BufferIntegrationError("Buffer did not return a created post ID.", status_code=503)

    default_status = "draft" if mode == "draft" else ("scheduled" if mode == "custom_scheduled" else "queued")
    return {
        "buffer_post_id": str(post["id"]),
        "status": normalize_post_status(post.get("status"), fallback=default_status),
        "due_at": parse_buffer_datetime(post.get("dueAt")),
    }


def get_post_status(api_key: str, buffer_post_id: str) -> dict[str, Any]:
    """Fetch the current lifecycle status and live link for a Buffer post."""
    if not _SAFE_ID_RE.fullmatch(buffer_post_id):
        raise BufferIntegrationError("Invalid Buffer post identifier.", status_code=422)

    query = f"""
    query GetPostStatus {{
      post(input: {{ id: {json.dumps(buffer_post_id)} }}) {{
        id
        status
        dueAt
        sentAt
        externalLink
      }}
    }}
    """.strip()

    data = _graphql_request(api_key, query)
    post = data.get("post")
    if not isinstance(post, dict):
        raise BufferIntegrationError("Buffer post could not be found.", status_code=404)

    return {
        "buffer_post_id": str(post.get("id") or buffer_post_id),
        "status": normalize_post_status(post.get("status"), fallback="queued"),
        "due_at": parse_buffer_datetime(post.get("dueAt")),
        "sent_at": parse_buffer_datetime(post.get("sentAt")),
        "external_link": str(post.get("externalLink") or "").strip() or None,
    }
