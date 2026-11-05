"""Generate reviewable social copy using the connected user's Copilot account."""

from __future__ import annotations

import asyncio
import json
import logging
import tempfile
from typing import Any
from uuid import uuid4

from copilot import CopilotClient
from flask import current_app

from app.services.copilot.github_oauth_service import (
    CopilotIntegrationError,
    provide_github_token,
)

logger = logging.getLogger(__name__)

_CAMPAIGN_COPY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "title": {"type": "string", "minLength": 1, "maxLength": 180},
        "caption": {"type": "string", "minLength": 1, "maxLength": 5000},
    },
    "required": ["title", "caption"],
}

_SYSTEM_MESSAGE = """
You write social media drafts for a Canadian insurance brokerage. The user must review every draft.
Never provide individualized insurance advice or imply that a person, property, vehicle, or business is covered.
Never invent coverage terms, insurer names, prices, discounts, eligibility, claims outcomes, contact details, or legal facts.
Use cautious general language and invite readers to speak with their broker about their own situation.
Do not include customer-specific personal information. Keep captions clear, concise, and suitable for the selected platforms.
Return only the requested structured fields. Do not include an explanation outside them.
""".strip()


def generate_campaign_copy(user_id: int, brief: dict[str, Any]) -> dict[str, str]:
    app = current_app._get_current_object()

    def token_provider(args):
        with app.app_context():
            return provide_github_token(user_id, args)

    prompt = "\n".join((
        "Create one editable social post draft from this brief.",
        f"Audience: {brief['audience']} insurance clients.",
        f"Platforms: {', '.join(brief['platforms'])}.",
        f"Tone: {brief['tone']}.",
        f"Campaign brief: {brief['brief']}",
        "Return a short internal title and one caption. Do not add made-up brand or policy specifics.",
    ))

    async def run() -> dict[str, str]:
        try:
            with tempfile.TemporaryDirectory(prefix="copilot-campaign-") as runtime_home:
                async with CopilotClient(
                    mode="empty",
                    base_directory=runtime_home,
                    use_logged_in_user=False,
                    log_level="error",
                ) as client:
                    async with await client.create_session(
                        model="auto",
                        session_id=f"campaign-{user_id}-{uuid4().hex}",
                        github_token_provider=token_provider,
                        available_tools=[],
                        system_message={"mode": "append", "content": _SYSTEM_MESSAGE},
                        enable_session_store=False,
                        enable_session_telemetry=False,
                        interactive_user=False,
                        infinite_sessions={"enabled": False},
                    ) as session:
                        response = await session.send_and_wait(
                            prompt,
                            response_schema=_CAMPAIGN_COPY_SCHEMA,
                            timeout=90,
                        )
        except CopilotIntegrationError:
            raise
        except asyncio.CancelledError:
            raise
        except OSError as exc:
            logger.warning(
                "Copilot runtime OS failure (%s, errno=%s, path=%s)",
                type(exc).__name__, exc.errno, exc.filename,
            )
            raise CopilotIntegrationError("Copilot runtime could not start. Contact your administrator.") from exc
        except Exception as exc:
            logger.warning("Copilot runtime request failed (%s)", type(exc).__name__)
            raise CopilotIntegrationError("Copilot could not generate campaign copy.") from exc

        content = getattr(getattr(response, "data", None), "content", None)
        if not isinstance(content, str):
            raise CopilotIntegrationError("Copilot returned no campaign copy.")
        try:
            result = json.loads(content)
        except (json.JSONDecodeError, TypeError) as exc:
            raise CopilotIntegrationError("Copilot returned an invalid campaign draft.") from exc
        if not isinstance(result, dict):
            raise CopilotIntegrationError("Copilot returned an invalid campaign draft.")
        title = result.get("title")
        caption = result.get("caption")
        if not isinstance(title, str) or not title.strip() or len(title) > 180:
            raise CopilotIntegrationError("Copilot returned an invalid campaign title.")
        if not isinstance(caption, str) or not caption.strip() or len(caption) > 5000:
            raise CopilotIntegrationError("Copilot returned an invalid campaign caption.")
        return {"title": title.strip(), "caption": caption.strip()}

    async def bounded_run():
        try:
            return await asyncio.wait_for(run(), timeout=40)
        except TimeoutError:
            raise CopilotIntegrationError(
                "Copilot generation timed out. Please try again."
            ) from None

    return asyncio.run(bounded_run())