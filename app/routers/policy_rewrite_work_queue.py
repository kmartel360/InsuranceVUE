"""FastAPI router for Policy Rewrite Work Queue (/api/policy-rewrite/work-queue)."""

from __future__ import annotations

from typing import Any

from fastapi import Depends, Query
from sqlalchemy.orm import Session

import models
from app.fastapi_deps import get_db, require_permission
from app.routers.base import create_router
from app.schemas.policy_rewrite_work_queue import WorkQueueEnvelopeResponse
from app.services.policy import rewrite_work_queue_service as service
from app.validation import DomainValidationError

router = create_router(prefix="/api/policy-rewrite/work-queue", tags=["Policy Rewrite Work Queue"])


def _parse_kinds(raw_kind: str | None) -> list[str] | None:
    if raw_kind is None:
        return None
    parts = [part.strip() for part in raw_kind.split(",") if part.strip()]
    if not parts:
        raise DomainValidationError({"kind": ["Provide at least one valid work-queue kind."]})
    invalid = [part for part in parts if part not in service.WORK_QUEUE_KINDS]
    if invalid:
        raise DomainValidationError({"kind": [f"Invalid kind value(s): {', '.join(invalid)}."]})
    return parts


@router.get("", response_model=WorkQueueEnvelopeResponse)
def get_work_queue_route(
    kind: str | None = Query(default=None, max_length=120),
    limit: int | None = Query(default=None, ge=1, le=200),
    user: models.User = Depends(require_permission("policies.read")),
    _session: Session = Depends(get_db),
) -> Any:
    kinds = _parse_kinds(kind)
    payload = service.get_work_queue(user, kinds=kinds, limit=limit)
    return {"success": True, "data": payload}
