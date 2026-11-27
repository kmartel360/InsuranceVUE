"""FastAPI IAM, Users, Roles, Sessions, and Access Control Router.

Replaces the legacy Flask blueprints:
- ``app/api/user.py`` (self-service + shadowed user CRUD)
- ``app/api/user_management.py`` (admin user CRUD & password resets)
- ``app/api/users_extended.py`` (organizational, branch-access, targets, commission-summary)

And adds the Admin IAM & Access Control Dashboard API under ``/api/iam/*``.
"""

from __future__ import annotations

from typing import Any

import jwt
import sqlalchemy as sa
from fastapi import Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

import models
from app.config import get_config
from app.fastapi_deps import get_current_user, get_db, require_admin
from app.routers.base import create_router
from app.schemas.auth import MessageResponse
from app.schemas.iam import (
    AdminCreateUserRequest,
    AdminResetPasswordRequest,
    AdminUpdateUserRequest,
    BranchAccessResponse,
    BranchAccessUpdateResponse,
    ChangeSelfPasswordRequest,
    CreateRoleRequest,
    DeactivateUserResponse,
    IamAuditLogsResponse,
    IamOverviewResponse,
    IamUserResponse,
    PasswordResetResponse,
    PermissionCatalogueResponse,
    RevokeSessionsResponse,
    RoleEnvelope,
    RolesListResponse,
    UpdateBranchAccessRequest,
    UpdateRoleRequest,
    UpdateSelfProfileRequest,
    UpdateUserOrganizationalRequest,
    UserCommissionSummaryResponse,
    UserDetailEnvelope,
    UserMutationResponse,
    UserOrganizationalResponse,
    UsersByBranchResponse,
    UserSessionsEnvelope,
    UsersListResponse,
    UserTargetsResponse,
)
from app.services.auth.iam_service import (
    IamError,
    admin_reset_password,
    change_self_password,
    create_role,
    create_user,
    deactivate_user,
    delete_role,
    get_iam_overview,
    get_user_detail,
    list_iam_audit_logs,
    list_roles,
    list_user_sessions,
    list_users,
    revoke_single_user_session,
    revoke_user_sessions,
    serialize_iam_user,
    update_branch_access,
    update_role,
    update_self_profile,
    update_user,
)
from app.services.auth.permissions import (
    permission_catalogue_payload,
    resolve_effective_access,
)
from app.services.auth.rate_limit import rate_limit
from app.services.auth.rbac import get_account_branch_scope, user_is_admin

router = create_router(prefix="/api", tags=["IAM & Users"])


def _handle_iam_error(exc: IamError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"error": exc.message})


def _parse_optional_bool(raw: str | None) -> bool | None:
    if raw is None:
        return None
    lowered = raw.strip().lower()
    if lowered in ("", "all"):
        return None
    if lowered in ("true", "1", "yes"):
        return True
    if lowered in ("false", "0", "no"):
        return False
    return None


def _ensure_admin_or_self(current_user: models.User, target_user_id: int) -> None:
    if current_user.id == target_user_id or user_is_admin(current_user):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={"success": False, "error": "Forbidden", "message": "Access denied."},
    )


def _user_can_view_branch(user: models.User, branch: models.Branch) -> bool:
    if user_is_admin(user) or getattr(user, "can_view_all_clients", False):
        return True
    if getattr(user, "user_level", None) == "corporate":
        return bool(user.brokerage_id and branch.brokerage_id == user.brokerage_id)
    return branch.id in get_account_branch_scope(user)


# ===========================================================================
# Self-Service Endpoints (/api/users/me*)
# ===========================================================================


@router.get("/users/me", response_model=IamUserResponse)
def get_me(
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    return get_user_detail(session, current_user.id)


@router.put("/users/me", response_model=IamUserResponse)
def update_me(
    payload: UpdateSelfProfileRequest,
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    data = payload.model_dump(exclude_unset=True)
    if not data:
        return JSONResponse(status_code=400, content={"error": "No data provided"})
    try:
        return update_self_profile(session, current_user, data)
    except IamError as exc:
        return _handle_iam_error(exc)


def _extract_refresh_jti(request: Request) -> str | None:
    """Resolve the current session's refresh-token JTI from access_token ``sid`` or refresh cookie."""
    secret = str(get_config("SECRET_KEY", "change-me") or "change-me")

    access_token = request.cookies.get("access_token", "")
    if not access_token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            access_token = auth_header.split(" ", 1)[1]
    if access_token:
        try:
            payload = jwt.decode(access_token, secret, algorithms=["HS256"])
            sid = payload.get("sid")
            if sid:
                return str(sid)
        except jwt.InvalidTokenError:
            pass

    raw_refresh = request.cookies.get("refresh_token", "")
    if not raw_refresh:
        return None
    try:
        payload = jwt.decode(raw_refresh, secret, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        return None
    if payload.get("type") != "refresh":
        return None
    jti = payload.get("jti")
    return str(jti) if jti else None


@router.post(
    "/users/me/change-password",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit("users.change_password", limits=((10, 60), (30, 3600))))],
)
def change_my_password(
    payload: ChangeSelfPasswordRequest,
    request: Request,
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    try:
        revoked = change_self_password(
            session,
            current_user,
            current_password=payload.current_password,
            new_password=payload.new_password,
            keep_refresh_jti=_extract_refresh_jti(request),
        )
    except IamError as exc:
        return _handle_iam_error(exc)
    suffix = f" Signed out {revoked} other session(s)." if revoked else ""
    return {"message": f"Password changed successfully.{suffix}"}


@router.get("/users/me/sessions", response_model=UserSessionsEnvelope)
def list_my_sessions(
    request: Request,
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    sessions = list_user_sessions(
        session,
        current_user.id,
        current_refresh_jti=_extract_refresh_jti(request),
    )
    return {"user_id": current_user.id, "data": sessions}


@router.post("/users/me/sessions/revoke-others", response_model=RevokeSessionsResponse)
def revoke_my_other_sessions(
    request: Request,
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    revoked = revoke_user_sessions(
        session,
        current_user.id,
        actor=current_user,
        exclude_jti=_extract_refresh_jti(request),
    )
    return {
        "success": True,
        "user_id": current_user.id,
        "revoked_count": revoked,
        "message": (
            f"Signed out {revoked} other active session(s)."
            if revoked
            else "No other active sessions to sign out."
        ),
    }


@router.delete("/users/me/sessions/{session_id}", response_model=MessageResponse)
def revoke_my_single_session(
    session_id: int,
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    try:
        revoke_single_user_session(session, current_user.id, session_id, actor=current_user)
    except IamError as exc:
        return _handle_iam_error(exc)
    return {"message": "Session revoked."}


# ===========================================================================
# Admin User Management & Legacy-Compatible /api/users/* Endpoints
# ===========================================================================


@router.get("/users", response_model=UsersListResponse)
def list_users_endpoint(
    search: str = Query(default=""),
    active: str | None = Query(default=None),
    role: str = Query(default=""),
    brokerage_id: int | None = Query(default=None),
    scope: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=500),
    _admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    return list_users(
        session,
        search=search.strip(),
        active=_parse_optional_bool(active),
        role=role.strip(),
        brokerage_id=brokerage_id,
        scope=scope.strip(),
        page=page,
        per_page=per_page,
    )


@router.post("/users", response_model=UserMutationResponse, status_code=status.HTTP_201_CREATED)
def create_user_endpoint(
    payload: AdminCreateUserRequest,
    admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        created = create_user(session, payload.model_dump(), actor=admin)
    except IamError as exc:
        return _handle_iam_error(exc)
    return {"success": True, "message": "User created successfully", "data": created}


@router.get("/users/roles", response_model=RolesListResponse)
def list_user_roles_compat(
    _admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    return {"data": list_roles(session)}


@router.get("/users/by-branch/{branch_id}", response_model=UsersByBranchResponse)
def list_users_by_branch_endpoint(
    branch_id: int,
    is_active: str | None = Query(default=None),
    user_level: str | None = Query(default=None),
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    branch = session.get(models.Branch, branch_id)
    if branch is None:
        return JSONResponse(status_code=404, content={"success": False, "error": "Branch not found"})
    if not _user_can_view_branch(current_user, branch):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"success": False, "error": "Forbidden", "message": "Branch access denied."},
        )

    stmt = sa.select(models.User).where(models.User.branch_id == branch_id)
    parsed_active = _parse_optional_bool(is_active)
    if parsed_active is not None:
        stmt = stmt.where(models.User.active.is_(parsed_active))
    if user_level:
        stmt = stmt.where(models.User.user_level == user_level.strip())
    users = list(session.execute(stmt.order_by(models.User.username)).scalars().all())
    return {
        "success": True,
        "branch_id": branch_id,
        "users": [serialize_iam_user(u) for u in users],
        "count": len(users),
    }


@router.get("/users/{user_id}", response_model=UserDetailEnvelope)
def get_user_endpoint(
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    _ensure_admin_or_self(current_user, user_id)
    try:
        return {"data": get_user_detail(session, user_id)}
    except IamError as exc:
        return _handle_iam_error(exc)


@router.put("/users/{user_id}", response_model=UserMutationResponse)
def update_user_endpoint(
    user_id: int,
    payload: AdminUpdateUserRequest,
    admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        updated = update_user(session, user_id, payload.model_dump(exclude_unset=True), actor=admin)
    except IamError as exc:
        return _handle_iam_error(exc)
    return {"success": True, "message": "User updated successfully", "data": updated}


@router.delete("/users/{user_id}", response_model=DeactivateUserResponse)
def deactivate_user_endpoint(
    user_id: int,
    admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        revoked = deactivate_user(session, user_id, actor=admin)
    except IamError as exc:
        return _handle_iam_error(exc)
    return {
        "success": True,
        "message": "User deactivated successfully",
        "sessions_revoked": revoked,
    }


@router.post(
    "/users/{user_id}/reset-password",
    response_model=PasswordResetResponse,
    dependencies=[Depends(rate_limit("users.admin_reset_password", limits=((10, 60), (30, 3600))))],
)
def reset_user_password_endpoint(
    user_id: int,
    payload: AdminResetPasswordRequest,
    admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        revoked = admin_reset_password(
            session,
            user_id,
            new_password=payload.new_password,
            actor=admin,
        )
    except IamError as exc:
        return _handle_iam_error(exc)
    return {
        "success": True,
        "message": "Password reset successfully",
        "sessions_revoked": revoked,
    }


@router.put("/users/{user_id}/organizational", response_model=UserOrganizationalResponse)
def update_user_organizational_endpoint(
    user_id: int,
    payload: UpdateUserOrganizationalRequest,
    admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        updated = update_user(session, user_id, payload.model_dump(exclude_unset=True), actor=admin)
    except IamError as exc:
        return JSONResponse(status_code=exc.status_code, content={"success": False, "error": exc.message})
    return {
        "success": True,
        "user": updated,
        "message": "User organizational details updated successfully",
    }


@router.get("/users/{user_id}/branch-access", response_model=BranchAccessResponse)
def get_user_branch_access_endpoint(
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    _ensure_admin_or_self(current_user, user_id)
    user = session.get(models.User, user_id)
    if user is None:
        return JSONResponse(status_code=404, content={"success": False, "error": "User not found"})
    return {
        "success": True,
        "user_id": user.id,
        "primary_branch_id": user.branch_id,
        "can_manage_branches": bool(user.can_manage_branches),
        "can_view_all_clients": bool(user.can_view_all_clients),
        "accessible_branches": list(user.accessible_branch_ids)
        if user.accessible_branch_ids
        else ([user.branch_id] if user.branch_id else []),
        "effective_access": resolve_effective_access(user),
    }


@router.put("/users/{user_id}/branch-access", response_model=BranchAccessUpdateResponse)
def update_user_branch_access_endpoint(
    user_id: int,
    payload: UpdateBranchAccessRequest,
    admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        result = update_branch_access(
            session,
            user_id,
            accessible_branch_ids=payload.accessible_branch_ids,
            can_view_all_clients=payload.can_view_all_clients,
            can_manage_branches=payload.can_manage_branches,
            actor=admin,
        )
    except IamError as exc:
        return JSONResponse(status_code=exc.status_code, content={"success": False, "error": exc.message})
    return {
        "success": True,
        "message": "Branch access updated successfully",
        **result,
    }


@router.get("/users/{user_id}/commission-summary", response_model=UserCommissionSummaryResponse)
def get_user_commission_summary_endpoint(
    user_id: int,
    period: str | None = Query(default=None),
    year: int | None = Query(default=None),
    current_user: models.User = Depends(get_current_user),
    _session: Session = Depends(get_db),
) -> Any:
    _ensure_admin_or_self(current_user, user_id)
    from app.services.user_performance_service import UserPerformanceService

    try:
        result = UserPerformanceService.commission_summary(
            user_id=user_id,
            period=period,
            year=year,
        )
    except LookupError as exc:
        return JSONResponse(status_code=404, content={"success": False, "error": str(exc)})
    return {"success": True, "user_id": user_id, **result}


@router.get("/users/{user_id}/targets", response_model=UserTargetsResponse)
def get_user_targets_endpoint(
    user_id: int,
    year: int | None = Query(default=None),
    current_user: models.User = Depends(get_current_user),
    _session: Session = Depends(get_db),
) -> Any:
    _ensure_admin_or_self(current_user, user_id)
    from app.services.user_performance_service import UserPerformanceService

    try:
        result = UserPerformanceService.monthly_targets(user_id=user_id, year=year)
    except LookupError as exc:
        return JSONResponse(status_code=404, content={"success": False, "error": str(exc)})
    return {"success": True, "user_id": user_id, **result}


# ===========================================================================
# Admin IAM & Access Control Dashboard (/api/iam/*)
# ===========================================================================


@router.get("/iam/overview", response_model=IamOverviewResponse)
def iam_overview_endpoint(
    _admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    return get_iam_overview(session)


@router.get("/iam/permissions", response_model=PermissionCatalogueResponse)
def iam_permissions_catalogue_endpoint(
    _admin: models.User = Depends(require_admin),
) -> Any:
    return {"data": permission_catalogue_payload()}


@router.get("/iam/roles", response_model=RolesListResponse)
def iam_list_roles_endpoint(
    _admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    return {"data": list_roles(session)}


@router.post("/iam/roles", response_model=RoleEnvelope, status_code=status.HTTP_201_CREATED)
def iam_create_role_endpoint(
    payload: CreateRoleRequest,
    admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        role = create_role(
            session,
            name=payload.name,
            description=payload.description,
            permissions=payload.permissions,
            actor=admin,
        )
    except IamError as exc:
        return _handle_iam_error(exc)
    return {"message": "Role created successfully", "data": role}


@router.put("/iam/roles/{role_id}", response_model=RoleEnvelope)
def iam_update_role_endpoint(
    role_id: int,
    payload: UpdateRoleRequest,
    admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        role = update_role(
            session,
            role_id,
            name=payload.name,
            description=payload.description,
            permissions=payload.permissions,
            actor=admin,
        )
    except IamError as exc:
        return _handle_iam_error(exc)
    return {"message": "Role updated successfully", "data": role}


@router.delete("/iam/roles/{role_id}", response_model=MessageResponse)
def iam_delete_role_endpoint(
    role_id: int,
    admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        delete_role(session, role_id, actor=admin)
    except IamError as exc:
        return _handle_iam_error(exc)
    return {"message": "Role deleted successfully"}


@router.get("/iam/users/{user_id}/sessions", response_model=UserSessionsEnvelope)
def iam_list_user_sessions_endpoint(
    user_id: int,
    _admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        sessions = list_user_sessions(session, user_id)
    except IamError as exc:
        return _handle_iam_error(exc)
    return {"user_id": user_id, "data": sessions}


@router.post("/iam/users/{user_id}/revoke-sessions", response_model=RevokeSessionsResponse)
def iam_revoke_user_sessions_endpoint(
    user_id: int,
    admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        revoked = revoke_user_sessions(session, user_id, actor=admin)
    except IamError as exc:
        return _handle_iam_error(exc)
    return {
        "success": True,
        "user_id": user_id,
        "revoked_count": revoked,
        "message": f"Revoked {revoked} active session(s).",
    }


@router.get("/iam/audit-logs", response_model=IamAuditLogsResponse)
def iam_audit_logs_endpoint(
    operation: str = Query(default=""),
    operator: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=25, ge=1, le=200),
    _admin: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    return list_iam_audit_logs(
        session,
        operation=operation.strip(),
        operator=operator.strip(),
        page=page,
        per_page=per_page,
    )
