"""FastAPI router for Account Members, Merge/Audit & Relationship Types.

Replaces the legacy Flask ``app/api/account_members.py`` blueprint.
"""

from __future__ import annotations

from typing import Any

from fastapi import Body, Depends, Query, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

import models
from app.fastapi_deps import get_db, require_admin, require_permission
from app.observability import get_logger
from app.routers.base import create_router
from app.schemas.members import (
    AuditLinkStatusLiteral,
    AuditMembersResponse,
    MemberDetailEnvelopeResponse,
    MemberEnvelopeResponse,
    MemberLinkTypeLiteral,
    MemberMergeRequest,
    MemberRelationshipTypeCreateRequest,
    MemberRelationshipTypeDetailResponse,
    MemberRelationshipTypesListResponse,
    MemberRelationshipTypeUpdateRequest,
    MemberSearchEnvelopeResponse,
    MembersListEnvelopeResponse,
    MergePreviewResponse,
)
from app.services.crm import (
    CrmServiceError,
    audit_members,
    create_or_link_account_member,
    create_relationship_type,
    delete_member_global,
    delete_relationship_type,
    execute_member_merge,
    get_member_detail,
    list_account_members,
    list_relationship_types,
    preview_member_merge,
    search_members,
    unlink_account_member,
    update_account_member,
    update_member_global,
    update_relationship_type,
)
from app.utils.core.optimistic_locking import VersionMismatchError
from app.validation import DomainValidationError

logger = get_logger(__name__)

router = create_router(prefix="/api", tags=["Account Members"])


def _crm_error_response(
    exc: CrmServiceError,
    *,
    default_error: str = "Member operation failed",
) -> JSONResponse:
    error_label = exc.error or ("Not found" if exc.status_code == 404 else default_error)
    content: dict[str, Any] = {
        "success": False,
        "error": error_label,
        "message": exc.message,
    }
    if exc.details is not None:
        if error_label == "Cannot delete":
            content.update(exc.details)
        else:
            content["details"] = exc.details
    return JSONResponse(status_code=exc.status_code, content=content)


# ---------------------------------------------------------------------------
# Static Member Subpaths (MUST precede /members/{member_id})
# ---------------------------------------------------------------------------


@router.get("/members/search", response_model=MemberSearchEnvelopeResponse)
def search_members_route(
    q: str = Query(default=""),
    member_type: MemberLinkTypeLiteral | None = Query(default=None, alias="type"),
    limit: int = Query(default=20, ge=1, le=50),
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    return {
        "success": True,
        "data": search_members(
            session,
            user=user,
            query_text=q,
            member_type_filter=member_type,
            limit=limit,
        ),
    }


@router.get("/members/audit", response_model=AuditMembersResponse)
def audit_members_route(
    link_status: AuditLinkStatusLiteral = Query(default="any"),
    missing_phone: bool = Query(default=False),
    missing_email: bool = Query(default=False),
    missing_address: bool = Query(default=False),
    missing_dob: bool = Query(default=False),
    missing_account: bool = Query(default=False),
    include_driver_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=200),
    _actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    return {
        "success": True,
        "data": audit_members(
            session,
            link_status=link_status,
            missing_phone=missing_phone,
            missing_email=missing_email,
            missing_address=missing_address,
            missing_dob=missing_dob,
            missing_account=missing_account,
            include_driver_only=include_driver_only,
            page=page,
            per_page=per_page,
        ),
    }


# ---------------------------------------------------------------------------
# Global Member Operations (/api/members/{member_id})
# ---------------------------------------------------------------------------


@router.get("/members/{member_id}", response_model=MemberDetailEnvelopeResponse)
def get_member_detail_route(
    member_id: int,
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        data = get_member_detail(session, user=user, member_id=member_id)
    except CrmServiceError as exc:
        return _crm_error_response(exc)
    return {"success": True, "data": data}


@router.put("/members/{member_id}", response_model=MemberEnvelopeResponse)
def update_member_global_route(
    member_id: int,
    payload: dict[str, Any] = Body(...),
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        data = update_member_global(session, actor=actor, member_id=member_id, body=payload)
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    except (DomainValidationError, VersionMismatchError, StaleDataError):
        session.rollback()
        raise
    except Exception:
        session.rollback()
        logger.exception("crm.member.update_global_failed", member_id=member_id)
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": "Member update failed",
                "message": "No changes were saved.",
            },
        )
    return {"success": True, "data": data}


@router.get(
    "/members/{survivor_id}/merge-preview/{duplicate_id}",
    response_model=MergePreviewResponse,
)
def merge_member_preview_route(
    survivor_id: int,
    duplicate_id: int,
    user: models.User = Depends(require_permission("clients.merge")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        data = preview_member_merge(
            session,
            user=user,
            survivor_id=survivor_id,
            duplicate_id=duplicate_id,
        )
    except CrmServiceError as exc:
        return _crm_error_response(exc, default_error="Invalid merge")
    return {"success": True, "data": data}


@router.post("/members/{survivor_id}/merge", response_model=MemberEnvelopeResponse)
def merge_member_route(
    survivor_id: int,
    payload: MemberMergeRequest,
    actor: models.User = Depends(require_permission("clients.merge")),
    session: Session = Depends(get_db),
) -> Any:
    overrides_dict = payload.overrides.model_dump(exclude_unset=True)
    try:
        data = execute_member_merge(
            session,
            actor=actor,
            survivor_id=survivor_id,
            duplicate_id=payload.duplicate_id,
            survivor_version=payload.survivor_version,
            duplicate_version=payload.duplicate_version,
            overrides=overrides_dict,
            primary_choices={str(k): int(v) for k, v in payload.primary_choices.items()},
            preview_token=payload.preview_token,
        )
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc, default_error="Invalid merge")
    except (DomainValidationError, VersionMismatchError, StaleDataError):
        session.rollback()
        raise
    except Exception:
        session.rollback()
        logger.exception(
            "crm.member.merge_failed",
            survivor_id=survivor_id,
            duplicate_id=payload.duplicate_id,
        )
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": "Merge failed",
                "message": "The Member merge failed. No merge changes were saved.",
            },
        )
    return {"success": True, "data": data}


@router.delete("/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_member_global_route(
    member_id: int,
    payload: dict[str, Any] | None = Body(default=None),
    actor: models.User = Depends(require_permission("clients.delete")),
    session: Session = Depends(get_db),
) -> Response:
    try:
        delete_member_global(
            session,
            actor=actor,
            member_id=member_id,
            body=payload or {},
        )
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    except (DomainValidationError, VersionMismatchError, StaleDataError):
        session.rollback()
        raise
    except Exception:
        session.rollback()
        logger.exception("crm.member.delete_global_failed", member_id=member_id)
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": "Member deletion failed"},
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Account-Scoped Member Link CRUD (/api/accounts/{customer_code}/members/*)
# ---------------------------------------------------------------------------


@router.get("/accounts/{customer_code}/members", response_model=MembersListEnvelopeResponse)
def list_account_members_route(
    customer_code: str,
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        data = list_account_members(session, user=user, customer_code=customer_code)
    except CrmServiceError as exc:
        return _crm_error_response(exc)
    return {"success": True, "data": data}


@router.post(
    "/accounts/{customer_code}/members",
    response_model=MemberEnvelopeResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_or_link_account_member_route(
    customer_code: str,
    payload: dict[str, Any] = Body(...),
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        data = create_or_link_account_member(
            session,
            actor=actor,
            customer_code=customer_code,
            body=payload,
        )
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    except (DomainValidationError, VersionMismatchError, StaleDataError):
        session.rollback()
        raise
    except Exception:
        session.rollback()
        logger.exception("crm.member.link_failed", customer_code=customer_code)
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": "Link failed",
                "message": "No changes were saved.",
            },
        )
    return {"success": True, "data": data}


@router.put(
    "/accounts/{customer_code}/members/{member_id}",
    response_model=MemberEnvelopeResponse,
)
def update_account_member_route(
    customer_code: str,
    member_id: int,
    payload: dict[str, Any] = Body(...),
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        data = update_account_member(
            session,
            actor=actor,
            customer_code=customer_code,
            member_id=member_id,
            body=payload,
        )
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    except (DomainValidationError, VersionMismatchError, StaleDataError):
        session.rollback()
        raise
    except Exception:
        session.rollback()
        logger.exception(
            "crm.member.update_on_account_failed",
            customer_code=customer_code,
            member_id=member_id,
        )
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": "Member update failed",
                "message": "No changes were saved.",
            },
        )
    return {"success": True, "data": data}


@router.delete(
    "/accounts/{customer_code}/members/{member_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def unlink_account_member_route(
    customer_code: str,
    member_id: int,
    payload: dict[str, Any] | None = Body(default=None),
    actor: models.User = Depends(require_permission("clients.delete")),
    session: Session = Depends(get_db),
) -> Response:
    try:
        unlink_account_member(
            session,
            actor=actor,
            customer_code=customer_code,
            member_id=member_id,
            body=payload or {},
        )
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    except (DomainValidationError, VersionMismatchError, StaleDataError):
        session.rollback()
        raise
    except Exception:
        session.rollback()
        logger.exception(
            "crm.member.unlink_failed",
            customer_code=customer_code,
            member_id=member_id,
        )
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": "Unlink failed",
                "message": "No changes were saved.",
            },
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Member Relationship Types (/api/member-relationship-types/*)
# ---------------------------------------------------------------------------


@router.get(
    "/member-relationship-types",
    response_model=MemberRelationshipTypesListResponse,
    tags=["Member Relationship Types"],
)
def list_relationship_types_route(
    active: bool = Query(default=True),
    _user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    return {"success": True, "data": list_relationship_types(session, active_only=active)}


@router.post(
    "/member-relationship-types",
    response_model=MemberRelationshipTypeDetailResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Member Relationship Types"],
)
def create_relationship_type_route(
    payload: MemberRelationshipTypeCreateRequest,
    actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        data = create_relationship_type(session, actor=actor, payload=payload.model_dump())
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    return {"success": True, "data": data}


@router.put(
    "/member-relationship-types/{type_id}",
    response_model=MemberRelationshipTypeDetailResponse,
    tags=["Member Relationship Types"],
)
def update_relationship_type_route(
    type_id: int,
    payload: MemberRelationshipTypeUpdateRequest,
    actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        data = update_relationship_type(
            session,
            actor=actor,
            type_id=type_id,
            updates=payload.model_dump(exclude_unset=True),
        )
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    return {"success": True, "data": data}


@router.delete(
    "/member-relationship-types/{type_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Member Relationship Types"],
)
def delete_relationship_type_route(
    type_id: int,
    actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Response:
    try:
        delete_relationship_type(session, actor=actor, type_id=type_id)
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
