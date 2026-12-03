"""FastAPI router for the Gemini Broker AI Assistant (UW manuals + page-aware help)."""

from __future__ import annotations

from typing import Any

from fastapi import Depends
from fastapi.responses import FileResponse, JSONResponse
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
from app.services.gemini.uw_manual_service import UnderwritingManualError, resolve_manual_pdf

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
    session: Session = Depends(get_db),
) -> Any:
    """Return Gemini configuration status and available Ontario UW manuals."""
    try:
        data = get_assistant_status(actor, session=session)
    except GeminiIntegrationError as exc:
        return _error(str(exc), exc.status_code)
    return {"success": True, "data": data}


@router.get("/manuals/{manual_id}/view")
def assistant_view_manual_route(
    manual_id: int,
    _actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    """Allow authenticated brokers to view/open an active underwriting manual PDF."""
    try:
        manual, path = resolve_manual_pdf(session, manual_id, require_active=True)
    except UnderwritingManualError as exc:
        return _error(str(exc), exc.status_code)
    safe_name = str(manual.original_filename or path.name).replace('"', "")
    return FileResponse(
        path=path,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{safe_name}"',
            "Access-Control-Expose-Headers": "Content-Disposition",
            "Cache-Control": "no-store",
        },
    )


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
            line_categories=payload.line_categories or None,
            include_page_context=payload.include_page_context,
            include_correspondence=payload.include_correspondence,
            page_context_input=(
                payload.page_context.model_dump() if payload.page_context is not None else None
            ),
        )
    except GeminiIntegrationError as exc:
        return _error(str(exc), exc.status_code)
    return {"success": True, "data": data}
