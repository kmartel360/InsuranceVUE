"""FastAPI router for the Gemini Broker AI Assistant (UW manuals + page-aware help)."""

from __future__ import annotations

from typing import Any

from fastapi import Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

import models
from app.fastapi_deps import get_current_user, get_db
from app.routers.base import create_router
from app.schemas.broker_assistant import (
    BrokerAssistantChatEnvelope,
    BrokerAssistantChatRequest,
    BrokerAssistantStatusEnvelope,
)
from app.services.auth.rate_limit import rate_limit
from app.services.gemini.broker_assistant_service import (
    get_assistant_status,
    run_broker_assistant_chat,
)
from app.services.gemini.social_generation_service import GeminiIntegrationError

router = create_router(prefix="/api/assistant", tags=["Broker Assistant"])

_chat_rate_limit = rate_limit(
    "broker_assistant_chat",
    limits=((20, 60), (150, 3600)),
)


def _error(message: str, status_code: int) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"success": False, "error": message, "message": message},
    )


@router.get("/status", response_model=BrokerAssistantStatusEnvelope)
def assistant_status_route(
    actor: models.User = Depends(get_current_user),
) -> Any:
    """Return Gemini configuration status and available Ontario UW manuals."""
    try:
        data = get_assistant_status(actor)
    except GeminiIntegrationError as exc:
        return _error(str(exc), exc.status_code)
    return {"success": True, "data": data}


@router.post(
    "/chat",
    response_model=BrokerAssistantChatEnvelope,
    dependencies=[Depends(_chat_rate_limit)],
)
def assistant_chat_route(
    payload: BrokerAssistantChatRequest,
    actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    """Answer an underwriting or page-context broker question with Gemini."""
    try:
        data = run_broker_assistant_chat(
            session,
            actor,
            messages=[m.model_dump() for m in payload.messages],
            mode=payload.mode,
            carriers=payload.carriers or None,
            include_page_context=payload.include_page_context,
            page_context_input=(
                payload.page_context.model_dump() if payload.page_context is not None else None
            ),
        )
    except GeminiIntegrationError as exc:
        return _error(str(exc), exc.status_code)
    return {"success": True, "data": data}
