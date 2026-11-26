"""FastAPI router for Policy Rewrite Template Lines (/api/policy-rewrite/template-versions/* & /lines/*/template).

Replaces the legacy Flask ``app/api/policy_rewrite_template.py`` blueprint.
"""

from __future__ import annotations

from typing import Any

from fastapi import Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

import models
from app.fastapi_deps import get_db, require_permission
from app.routers.base import create_router
from app.schemas.policy_rewrite_work_queue import (
    RewriteLineTemplateEnvelope,
    RewriteTemplateVersionEnvelope,
)
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_template import structure as templates

router = create_router(prefix="/api/policy-rewrite", tags=["Policy Rewrite Templates"])


def _error_response(
    message: str,
    status_code: int,
    *,
    label: str = "Policy rewrite request failed",
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"success": False, "error": label, "message": message},
    )


@router.get("/template-versions/{version_id}", response_model=RewriteTemplateVersionEnvelope)
def get_template_version_route(
    version_id: int,
    _user: models.User = Depends(require_permission("policies.read")),
    session: Session = Depends(get_db),
) -> Any:
    version = session.get(models.PolicyRewriteTemplateVersion, version_id)
    if version is None:
        return _error_response("Template version not found.", 404)
    return {"success": True, "data": {"id": version.id, "structure": version.structure}}


@router.get("/lines/{line_id}/template", response_model=RewriteLineTemplateEnvelope)
def get_line_template_route(
    line_id: int,
    specialty_step_ids: str = Query(default=""),
    _user: models.User = Depends(require_permission("policies.read")),
    session: Session = Depends(get_db),
) -> Any:
    line = session.get(models.LineOfBusiness, line_id)
    if line is None or not line.is_active:
        return _error_response("Line of business not found.", 404)
    try:
        specialty_ids = [
            int(value) for value in specialty_step_ids.split(",") if value.strip()
        ]
    except ValueError:
        return _error_response(
            "specialty_step_ids must be a comma-separated list of ids.",
            422,
            label="Validation failed",
        )
    try:
        structure = templates.live_structure(line, specialty_ids)
    except PolicyRewriteQuoteError as error:
        return _error_response(str(error), error.status_code)
    return {
        "success": True,
        "data": {"structure": structure, "specialty_catalogue": templates.specialty_catalogue()},
    }
