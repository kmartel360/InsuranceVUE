"""FastAPI Organizations router: Brokerages, Branches, User Assignments & Commission Split Agreements.

Replaces the legacy Flask ``app/api/organizations.py`` blueprint.
"""

from __future__ import annotations

from typing import Any

from fastapi import Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

import models
from app.fastapi_deps import get_current_user, get_db, require_admin, require_permission
from app.routers.base import create_router
from app.schemas.organizations import (
    AssignUserResponse,
    BranchCreateRequest,
    BranchDetailResponse,
    BranchesListResponse,
    BranchMutationResponse,
    BranchUpdateRequest,
    BrokerageAgreementCreateRequest,
    BrokerageAgreementMutationResponse,
    BrokerageAgreementsListResponse,
    BrokerageAgreementUpdateRequest,
    BrokerageCreateRequest,
    BrokerageDetailResponse,
    BrokerageMutationResponse,
    BrokeragesListResponse,
    BrokerageUpdateRequest,
    OrganizationDeleteResponse,
    RemoveUserResponse,
    UnassignedUsersResponse,
    UserAgreementCreateRequest,
    UserAgreementMutationResponse,
    UserAgreementsListResponse,
    UserAgreementUpdateRequest,
)
from app.services.auth.permissions import user_has_permission
from app.services.auth.rbac import get_account_branch_scope, user_is_admin
from app.services.organizations import (
    OrganizationError,
    assign_user_to_branch,
    create_branch,
    create_brokerage,
    create_brokerage_agreement,
    create_user_agreement,
    deactivate_brokerage_agreement,
    deactivate_user_agreement,
    delete_branch,
    delete_brokerage,
    get_branch_detail,
    get_brokerage_detail,
    get_user_commission_agreements,
    list_branches,
    list_brokerage_agreements,
    list_brokerages,
    list_unassigned_users,
    list_user_agreements,
    remove_user_from_branch,
    update_branch,
    update_brokerage,
    update_brokerage_agreement,
    update_user_agreement,
)

router = create_router(prefix="/api/organizations", tags=["Organizations"])


def _handle_error(exc: OrganizationError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"success": False, "error": exc.message})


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


def _can_manage_orgs(user: models.User) -> bool:
    return user_is_admin(user) or user_has_permission(user, "branches.manage")


def _can_manage_commissions(user: models.User) -> bool:
    return user_is_admin(user) or user_has_permission(user, "commissions.manage")


def _ensure_branch_read_access(session: Session, user: models.User, branch_id: int) -> None:
    if user_is_admin(user) or getattr(user, "can_view_all_clients", False):
        return
    branch = session.get(models.Branch, branch_id)
    if branch is None:
        return  # let service raise clean 404
    if getattr(user, "user_level", None) == "corporate":
        if user.brokerage_id and branch.brokerage_id == user.brokerage_id:
            return
    elif branch.id in get_account_branch_scope(user):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={"success": False, "error": "Branch access denied."},
    )


def _ensure_brokerage_read_access(user: models.User, brokerage_id: int) -> None:
    if user_is_admin(user) or getattr(user, "can_view_all_clients", False):
        return
    if user.brokerage_id == brokerage_id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={"success": False, "error": "Brokerage access denied."},
    )


def _ensure_brokerage_manage_access(actor: models.User, brokerage_id: int) -> None:
    if user_is_admin(actor):
        return
    if getattr(actor, "user_level", None) == "corporate" and actor.brokerage_id == brokerage_id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={"success": False, "error": "Brokerage management access denied."},
    )


def _ensure_branch_manage_access(session: Session, actor: models.User, branch_id: int) -> None:
    if user_is_admin(actor):
        return
    branch = session.get(models.Branch, branch_id)
    if branch is None:
        return  # let service raise clean 404
    if getattr(actor, "user_level", None) == "corporate":
        if actor.brokerage_id and branch.brokerage_id == actor.brokerage_id:
            return
    elif branch.id in get_account_branch_scope(actor) and (
        bool(actor.brokerage_id) and branch.brokerage_id == actor.brokerage_id
    ):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={"success": False, "error": "Branch management access denied."},
    )


def _ensure_commission_branch_access(session: Session, actor: models.User, branch_id: int) -> None:
    if user_is_admin(actor):
        return
    branch = session.get(models.Branch, branch_id)
    if branch is None:
        return  # let service raise clean 404
    if not actor.brokerage_id or branch.brokerage_id != actor.brokerage_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"success": False, "error": "Cross-brokerage commission access denied."},
        )


def _ensure_user_assignment_scope(
    session: Session,
    actor: models.User,
    branch_id: int,
    user_id: int,
) -> None:
    _ensure_branch_manage_access(session, actor, branch_id)
    if user_is_admin(actor):
        return
    target = session.get(models.User, user_id)
    if target is None:
        return  # let service raise clean 404
    if user_is_admin(target):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"success": False, "error": "Cannot modify an administrator's branch assignment."},
        )
    if target.brokerage_id is not None and target.brokerage_id != actor.brokerage_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"success": False, "error": "Cannot modify users from another brokerage."},
        )
    if (
        target.branch_id
        and getattr(actor, "user_level", None) != "corporate"
        and target.branch_id not in get_account_branch_scope(actor)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"success": False, "error": "Target user is outside your branch scope."},
        )


# ===========================================================================
# Brokerages
# ===========================================================================


@router.get("/brokerages", response_model=BrokeragesListResponse)
def list_brokerages_endpoint(
    is_active: str | None = Query(default=None),
    search: str = Query(default=""),
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    allowed_brok = (
        None
        if (user_is_admin(current_user) or getattr(current_user, "can_view_all_clients", False))
        else (current_user.brokerage_id or -1)
    )
    rows = list_brokerages(
        session,
        is_active=_parse_optional_bool(is_active),
        search=search.strip(),
        allowed_brokerage_id=allowed_brok,
    )
    return {"success": True, "brokerages": rows, "count": len(rows)}


@router.post(
    "/brokerages",
    response_model=BrokerageMutationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_brokerage_endpoint(
    payload: BrokerageCreateRequest,
    actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        created = create_brokerage(session, payload.model_dump(), actor=actor)
    except OrganizationError as exc:
        return _handle_error(exc)
    return {"success": True, "brokerage": created, "message": "Brokerage created successfully"}


@router.get("/brokerages/{brokerage_id}", response_model=BrokerageDetailResponse)
def get_brokerage_endpoint(
    brokerage_id: int,
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    _ensure_brokerage_read_access(current_user, brokerage_id)
    try:
        detail = get_brokerage_detail(session, brokerage_id)
    except OrganizationError as exc:
        return _handle_error(exc)
    return {"success": True, **detail}


@router.put("/brokerages/{brokerage_id}", response_model=BrokerageMutationResponse)
def update_brokerage_endpoint(
    brokerage_id: int,
    payload: BrokerageUpdateRequest,
    actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        updated = update_brokerage(
            session,
            brokerage_id,
            payload.model_dump(exclude_unset=True),
            actor=actor,
        )
    except OrganizationError as exc:
        return _handle_error(exc)
    return {"success": True, "brokerage": updated, "message": "Brokerage updated successfully"}


@router.delete("/brokerages/{brokerage_id}", response_model=OrganizationDeleteResponse)
def delete_brokerage_endpoint(
    brokerage_id: int,
    actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        delete_brokerage(session, brokerage_id, actor=actor)
    except OrganizationError as exc:
        return _handle_error(exc)
    return {"success": True, "message": "Brokerage deleted successfully"}


# ===========================================================================
# Branches
# ===========================================================================


@router.get("/branches", response_model=BranchesListResponse)
def list_branches_endpoint(
    brokerage_id: int | None = Query(default=None),
    is_active: str | None = Query(default=None),
    search: str = Query(default=""),
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    allowed_branch_ids: set[int] | None = None
    allowed_brok_id: int | None = None
    if not (user_is_admin(current_user) or getattr(current_user, "can_view_all_clients", False)):
        if getattr(current_user, "user_level", None) == "corporate":
            allowed_brok_id = current_user.brokerage_id or -1
        else:
            allowed_branch_ids = set(get_account_branch_scope(current_user))

    rows = list_branches(
        session,
        brokerage_id=brokerage_id,
        is_active=_parse_optional_bool(is_active),
        search=search.strip(),
        allowed_branch_ids=allowed_branch_ids,
        allowed_brokerage_id=allowed_brok_id,
    )
    return {"success": True, "branches": rows, "count": len(rows)}


@router.post(
    "/branches",
    response_model=BranchMutationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_branch_endpoint(
    payload: BranchCreateRequest,
    actor: models.User = Depends(require_permission("branches.manage")),
    session: Session = Depends(get_db),
) -> Any:
    _ensure_brokerage_manage_access(actor, payload.brokerage_id)
    try:
        created = create_branch(session, payload.model_dump(), actor=actor)
    except OrganizationError as exc:
        return _handle_error(exc)
    return {"success": True, "branch": created, "message": "Branch created successfully"}


@router.get("/branches/{branch_id}", response_model=BranchDetailResponse)
def get_branch_endpoint(
    branch_id: int,
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    _ensure_branch_read_access(session, current_user, branch_id)
    try:
        detail = get_branch_detail(session, branch_id)
    except OrganizationError as exc:
        return _handle_error(exc)
    # Hide other users' private split rates from ordinary agents without commission/branch perms.
    if not (_can_manage_orgs(current_user) or _can_manage_commissions(current_user)):
        detail["user_agreements"] = [
            a for a in detail["user_agreements"] if a["user_id"] == current_user.id
        ]
    return {"success": True, **detail}


@router.put("/branches/{branch_id}", response_model=BranchMutationResponse)
def update_branch_endpoint(
    branch_id: int,
    payload: BranchUpdateRequest,
    actor: models.User = Depends(require_permission("branches.manage")),
    session: Session = Depends(get_db),
) -> Any:
    _ensure_branch_manage_access(session, actor, branch_id)
    update_data = payload.model_dump(exclude_unset=True)
    if update_data.get("brokerage_id") is not None:
        _ensure_brokerage_manage_access(actor, int(update_data["brokerage_id"]))
    try:
        updated = update_branch(
            session,
            branch_id,
            update_data,
            actor=actor,
        )
    except OrganizationError as exc:
        return _handle_error(exc)
    return {"success": True, "branch": updated, "message": "Branch updated successfully"}


@router.delete("/branches/{branch_id}", response_model=OrganizationDeleteResponse)
def delete_branch_endpoint(
    branch_id: int,
    actor: models.User = Depends(require_permission("branches.manage")),
    session: Session = Depends(get_db),
) -> Any:
    _ensure_branch_manage_access(session, actor, branch_id)
    try:
        delete_branch(session, branch_id, actor=actor)
    except OrganizationError as exc:
        return _handle_error(exc)
    return {"success": True, "message": "Branch deleted successfully"}


# ===========================================================================
# Brokerage <-> Branch Split Agreements
# ===========================================================================


@router.get(
    "/branches/{branch_id}/agreements/brokerage",
    response_model=BrokerageAgreementsListResponse,
)
def list_brokerage_agreements_endpoint(
    branch_id: int,
    include_inactive: bool = Query(default=False),
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    _ensure_branch_read_access(session, current_user, branch_id)
    try:
        rows = list_brokerage_agreements(session, branch_id, include_inactive=include_inactive)
    except OrganizationError as exc:
        return _handle_error(exc)
    return {"success": True, "agreements": rows, "branch_id": branch_id}


@router.post(
    "/branches/{branch_id}/agreements/brokerage",
    response_model=BrokerageAgreementMutationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_brokerage_agreement_endpoint(
    branch_id: int,
    payload: BrokerageAgreementCreateRequest,
    actor: models.User = Depends(require_permission("commissions.manage")),
    session: Session = Depends(get_db),
) -> Any:
    _ensure_commission_branch_access(session, actor, branch_id)
    try:
        created, auto_closed_id = create_brokerage_agreement(
            session,
            branch_id,
            payload.model_dump(),
            actor=actor,
        )
    except OrganizationError as exc:
        return _handle_error(exc)
    return {
        "success": True,
        "agreement": created,
        "auto_closed_agreement_id": auto_closed_id,
    }


@router.put(
    "/branches/{branch_id}/agreements/brokerage/{agr_id}",
    response_model=BrokerageAgreementMutationResponse,
)
def update_brokerage_agreement_endpoint(
    branch_id: int,
    agr_id: int,
    payload: BrokerageAgreementUpdateRequest,
    actor: models.User = Depends(require_permission("commissions.manage")),
    session: Session = Depends(get_db),
) -> Any:
    _ensure_commission_branch_access(session, actor, branch_id)
    try:
        updated = update_brokerage_agreement(
            session,
            branch_id,
            agr_id,
            payload.model_dump(exclude_unset=True),
            actor=actor,
        )
    except OrganizationError as exc:
        return _handle_error(exc)
    return {"success": True, "agreement": updated}


@router.delete(
    "/branches/{branch_id}/agreements/brokerage/{agr_id}",
    response_model=OrganizationDeleteResponse,
)
def delete_brokerage_agreement_endpoint(
    branch_id: int,
    agr_id: int,
    actor: models.User = Depends(require_permission("commissions.manage")),
    session: Session = Depends(get_db),
) -> Any:
    _ensure_commission_branch_access(session, actor, branch_id)
    try:
        deactivate_brokerage_agreement(session, branch_id, agr_id, actor=actor)
    except OrganizationError as exc:
        return _handle_error(exc)
    return {"success": True, "message": "Agreement deactivated"}


# ===========================================================================
# User <-> Branch Commission Split Agreements
# ===========================================================================


@router.get(
    "/branches/{branch_id}/agreements/users",
    response_model=UserAgreementsListResponse,
)
def list_user_agreements_endpoint(
    branch_id: int,
    include_inactive: bool = Query(default=False),
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    _ensure_branch_read_access(session, current_user, branch_id)
    try:
        rows = list_user_agreements(session, branch_id, include_inactive=include_inactive)
    except OrganizationError as exc:
        return _handle_error(exc)
    if not (_can_manage_orgs(current_user) or _can_manage_commissions(current_user)):
        rows = [a for a in rows if a["user_id"] == current_user.id]
    return {"success": True, "agreements": rows, "branch_id": branch_id}


@router.post(
    "/branches/{branch_id}/agreements/users",
    response_model=UserAgreementMutationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_user_agreement_endpoint(
    branch_id: int,
    payload: UserAgreementCreateRequest,
    actor: models.User = Depends(require_permission("commissions.manage")),
    session: Session = Depends(get_db),
) -> Any:
    _ensure_commission_branch_access(session, actor, branch_id)
    if not user_is_admin(actor):
        target_user = session.get(models.User, payload.user_id)
        if target_user is not None and (
            not actor.brokerage_id or target_user.brokerage_id != actor.brokerage_id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"success": False, "error": "Cannot create commission agreement for user in another brokerage."},
            )
    try:
        created, auto_closed_id = create_user_agreement(
            session,
            branch_id,
            payload.model_dump(),
            actor=actor,
        )
    except OrganizationError as exc:
        return _handle_error(exc)
    return {
        "success": True,
        "agreement": created,
        "auto_closed_agreement_id": auto_closed_id,
    }


@router.put(
    "/branches/{branch_id}/agreements/users/{agr_id}",
    response_model=UserAgreementMutationResponse,
)
def update_user_agreement_endpoint(
    branch_id: int,
    agr_id: int,
    payload: UserAgreementUpdateRequest,
    actor: models.User = Depends(require_permission("commissions.manage")),
    session: Session = Depends(get_db),
) -> Any:
    _ensure_commission_branch_access(session, actor, branch_id)
    try:
        updated = update_user_agreement(
            session,
            branch_id,
            agr_id,
            payload.model_dump(exclude_unset=True),
            actor=actor,
        )
    except OrganizationError as exc:
        return _handle_error(exc)
    return {"success": True, "agreement": updated}


@router.delete(
    "/branches/{branch_id}/agreements/users/{agr_id}",
    response_model=OrganizationDeleteResponse,
)
def delete_user_agreement_endpoint(
    branch_id: int,
    agr_id: int,
    actor: models.User = Depends(require_permission("commissions.manage")),
    session: Session = Depends(get_db),
) -> Any:
    _ensure_commission_branch_access(session, actor, branch_id)
    try:
        deactivate_user_agreement(session, branch_id, agr_id, actor=actor)
    except OrganizationError as exc:
        return _handle_error(exc)
    return {"success": True, "message": "Agreement deactivated"}


# ===========================================================================
# User-Branch Assignments & Per-User Agreement Lookup
# ===========================================================================


@router.get("/users/unassigned", response_model=UnassignedUsersResponse)
def get_unassigned_users_endpoint(
    actor: models.User = Depends(require_permission("branches.manage")),
    session: Session = Depends(get_db),
) -> Any:
    return {
        "success": True,
        "users": list_unassigned_users(
            session,
            brokerage_id=actor.brokerage_id,
            restrict_to_brokerage=not user_is_admin(actor),
        ),
    }


@router.post("/branches/{branch_id}/users/{user_id}/assign", response_model=AssignUserResponse)
def assign_user_endpoint(
    branch_id: int,
    user_id: int,
    actor: models.User = Depends(require_permission("branches.manage")),
    session: Session = Depends(get_db),
) -> Any:
    _ensure_user_assignment_scope(session, actor, branch_id, user_id)
    try:
        res = assign_user_to_branch(session, branch_id, user_id, actor=actor)
    except OrganizationError as exc:
        return _handle_error(exc)
    return {"success": True, "message": "User assigned to branch", **res}


@router.delete("/branches/{branch_id}/users/{user_id}/remove", response_model=RemoveUserResponse)
def remove_user_endpoint(
    branch_id: int,
    user_id: int,
    actor: models.User = Depends(require_permission("branches.manage")),
    session: Session = Depends(get_db),
) -> Any:
    _ensure_user_assignment_scope(session, actor, branch_id, user_id)
    try:
        remove_user_from_branch(session, branch_id, user_id, actor=actor)
    except OrganizationError as exc:
        return _handle_error(exc)
    return {"success": True, "message": "User removed from branch", "user_id": user_id}


@router.get(
    "/users/{user_id}/commission-agreements",
    response_model=UserAgreementsListResponse,
)
def get_user_commission_agreements_endpoint(
    user_id: int,
    include_inactive: bool = Query(default=False),
    all_branches: bool = Query(default=True),
    current_user: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    if current_user.id != user_id and not user_is_admin(current_user):
        if not (_can_manage_commissions(current_user) or _can_manage_orgs(current_user)):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"success": False, "error": "Access denied."},
            )
        target = session.get(models.User, user_id)
        if target is not None:
            if not current_user.brokerage_id or target.brokerage_id != current_user.brokerage_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail={"success": False, "error": "Access denied."},
                )
            if (
                not _can_manage_commissions(current_user)
                and getattr(current_user, "user_level", None) != "corporate"
                and (target.branch_id not in get_account_branch_scope(current_user))
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail={"success": False, "error": "Access denied."},
                )
    try:
        rows = get_user_commission_agreements(
            session,
            user_id,
            include_inactive=include_inactive,
            all_branches=all_branches,
        )
    except OrganizationError as exc:
        return _handle_error(exc)
    return {"success": True, "agreements": rows}
