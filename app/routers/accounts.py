"""FastAPI router for Accounts and Admin-only Test Account Reset (/api/accounts/*, /api/test-account-resets/*).

Replaces the legacy Flask ``app/api/account.py`` (excluding the legacy
``POST /api/accounts/<customer_code>/policies`` policy-event shim) and
``app/api/test_account_reset.py`` routes.
"""

from __future__ import annotations

from typing import Any

from fastapi import Body, Depends, Query, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

import models
from app.fastapi_deps import get_db, require_admin, require_permission
from app.observability import get_logger
from app.routers.base import create_router
from app.schemas.accounts import (
    AccountFinancialsResponse,
    AccountListResponse,
    AccountMergePreviewResponse,
    AccountMergeRequest,
    AccountMergeResultResponse,
    AccountPolicyRewriteEnrollmentRequest,
    AccountPolicyRewriteEnrollmentResponse,
    AccountRecordResponse,
    AccountSearchResultResponse,
    ChangeCustomerCodeRequest,
    ChangeCustomerCodeResponse,
    GeneratedCustomerCodeResponse,
    PendingTestAccountResetsResponse,
    TestAccountDeleteRequest,
    TestAccountMarkRequest,
    TestAccountMarkResponse,
    TestAccountResetResultResponse,
    TestAccountResetStateResponse,
)
from app.services import test_account_reset_service as reset_service
from app.services.crm import (
    CrmServiceError,
    change_account_customer_code,
    create_account,
    deactivate_account,
    execute_test_reset,
    generate_unique_customer_code,
    get_account_detail,
    get_account_financials,
    inspect_test_reset,
    list_accounts,
    list_pending_test_resets,
    mark_test_account,
    merge_or_preview_accounts,
    retry_test_reset_cleanup,
    search_accounts,
    update_account,
    update_policy_rewrite_enrollment,
)
from app.utils.core.optimistic_locking import VersionMismatchError
from app.validation import DomainValidationError

logger = get_logger(__name__)

router = create_router(prefix="/api", tags=["Accounts"])


def _crm_error_response(exc: CrmServiceError, *, default_error: str = "Account operation failed") -> JSONResponse:
    error_label = exc.error or ("Not found" if exc.status_code == 404 else default_error)
    content: dict[str, Any] = {"success": False, "error": error_label, "message": exc.message}
    if exc.details is not None:
        content["details"] = exc.details
    return JSONResponse(status_code=exc.status_code, content=content)


def _test_reset_error_response(message: str, status_code: int) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"success": False, "error": "Test reset refused", "message": message},
    )


# ---------------------------------------------------------------------------
# Accounts Collection & Static Subpaths (MUST precede /accounts/{customer_code})
# ---------------------------------------------------------------------------


@router.get(
    "/accounts",
    response_model=AccountListResponse,
    response_model_exclude_unset=True,
)
def list_accounts_route(
    request: Request,
    page: int | None = Query(default=None, ge=1),
    limit: int | None = Query(default=None, ge=1, le=500),
    per_page: int | None = Query(default=None, ge=1, le=500),
    sort: str = Query(default="name"),
    order: str = Query(default="asc"),
    include: str = Query(default=""),
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    return list_accounts(
        session,
        user=user,
        query_params=dict(request.query_params),
        page=page,
        limit=limit,
        per_page=per_page,
        sort=sort,
        order=order,
        include=include,
    )


@router.get("/accounts/search", response_model=list[AccountSearchResultResponse])
def search_accounts_route(
    q: str = Query(default=""),
    limit: int = Query(default=15, ge=1, le=100),
    include_inactive: bool = Query(default=False),
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    return search_accounts(
        session,
        user=user,
        query=q,
        limit=limit,
        include_inactive=include_inactive,
    )


@router.get("/accounts/generate-code", response_model=GeneratedCustomerCodeResponse)
def generate_account_code_route(
    _actor: models.User = Depends(require_permission("clients.write")),
    _session: Session = Depends(get_db),
) -> Any:
    return {"success": True, "data": {"customer_code": generate_unique_customer_code()}}


@router.post(
    "/accounts",
    response_model=AccountRecordResponse,
    response_model_exclude_unset=True,
    status_code=status.HTTP_201_CREATED,
)
def create_account_route(
    payload: dict[str, Any] = Body(...),
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return create_account(session, actor=actor, raw_payload=payload)
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)


# ---------------------------------------------------------------------------
# Single Account Operations (/api/accounts/{customer_code})
# ---------------------------------------------------------------------------


@router.get(
    "/accounts/{customer_code}",
    response_model=AccountRecordResponse,
    response_model_exclude_unset=True,
)
def get_account_route(
    customer_code: str,
    include: str = Query(default=""),
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return get_account_detail(
            session,
            user=user,
            customer_code=customer_code,
            include=include,
        )
    except CrmServiceError as exc:
        return _crm_error_response(exc)


@router.put(
    "/accounts/{customer_code}",
    response_model=AccountRecordResponse,
    response_model_exclude_unset=True,
)
def update_account_route(
    customer_code: str,
    payload: dict[str, Any] = Body(...),
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return update_account(
            session,
            actor=actor,
            customer_code=customer_code,
            request_data=payload,
        )
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)


@router.delete("/accounts/{customer_code}", status_code=status.HTTP_204_NO_CONTENT)
def delete_account_route(
    customer_code: str,
    payload: dict[str, Any] | None = Body(default=None),
    actor: models.User = Depends(require_permission("clients.delete")),
    session: Session = Depends(get_db),
) -> Response:
    try:
        deactivate_account(
            session,
            actor=actor,
            customer_code=customer_code,
            body=payload or {},
        )
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put(
    "/accounts/{customer_code}/policy-rewrite",
    response_model=AccountPolicyRewriteEnrollmentResponse,
)
def update_account_policy_rewrite_route(
    customer_code: str,
    payload: AccountPolicyRewriteEnrollmentRequest,
    actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        data = update_policy_rewrite_enrollment(
            session,
            actor=actor,
            customer_code=customer_code,
            enabled=payload.enabled,
            version=payload.version,
        )
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    return {"success": True, "data": data}


@router.post(
    "/accounts/{customer_code}/merge/{other_code}",
    response_model=AccountMergePreviewResponse | AccountMergeResultResponse,
)
def merge_accounts_route(
    customer_code: str,
    other_code: str,
    dry_run: bool = Query(default=False),
    payload: AccountMergeRequest | None = Body(default=None),
    actor: models.User = Depends(require_permission("clients.merge")),
    session: Session = Depends(get_db),
) -> Any:
    effective_dry_run = dry_run or (payload.dry_run if payload is not None else False)
    try:
        return merge_or_preview_accounts(
            session,
            actor=actor,
            customer_code=customer_code,
            other_code=other_code,
            dry_run=effective_dry_run,
            preview_token=payload.preview_token if payload is not None else None,
            target_version=payload.target_version if payload is not None else None,
            source_version=payload.source_version if payload is not None else None,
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
            "crm.account.merge_failed",
            target_code=customer_code,
            source_code=other_code,
        )
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": "Merge failed",
                "message": "The Account merge failed. No merge changes were saved.",
            },
        )


@router.post(
    "/accounts/{old_customer_code}/change-code",
    response_model=ChangeCustomerCodeResponse,
)
def change_account_code_route(
    old_customer_code: str,
    payload: ChangeCustomerCodeRequest,
    actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        return change_account_customer_code(
            session,
            actor=actor,
            old_customer_code=old_customer_code,
            new_customer_code=payload.new_customer_code,
            version=payload.version,
        )
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    except IntegrityError:
        session.rollback()
        return JSONResponse(
            status_code=409,
            content={"success": False, "error": "Conflict", "message": "Database integrity error"},
        )


@router.get(
    "/accounts/{customer_code}/financials",
    response_model=AccountFinancialsResponse,
)
def get_account_financials_route(
    customer_code: str,
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        data = get_account_financials(
            session,
            user=user,
            customer_code=customer_code,
        )
    except CrmServiceError as exc:
        return _crm_error_response(exc)
    return {"success": True, "data": data}


# ---------------------------------------------------------------------------
# Admin-Only Test Account Reset (/api/accounts/{code}/test-reset & /api/test-account-resets/*)
# ---------------------------------------------------------------------------


@router.get(
    "/accounts/{customer_code}/test-reset",
    response_model=TestAccountResetStateResponse,
    tags=["Test Account Reset"],
)
def inspect_test_account_reset_route(
    customer_code: str,
    actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        data = inspect_test_reset(session, actor=actor, customer_code=customer_code)
    except CrmServiceError as exc:
        return _crm_error_response(exc)
    except reset_service.TestResetError as exc:
        session.rollback()
        return _test_reset_error_response(str(exc), exc.status)
    except OSError:
        session.rollback()
        logger.exception("crm.account.test_reset_storage_inspect_failed", customer_code=customer_code)
        return _test_reset_error_response(
            "Cannot inspect document storage safely. No reset was committed. Check permissions and reload.",
            409,
        )
    except (DBAPIError, StaleDataError):
        session.rollback()
        logger.exception("crm.account.test_reset_inspect_db_failed", customer_code=customer_code)
        return _test_reset_error_response(
            "Reset could not acquire its locks or satisfy database constraints. No reset was committed. Reload and review.",
            409,
        )
    return {"success": True, "data": data}


@router.put(
    "/accounts/{customer_code}/test-reset",
    response_model=TestAccountMarkResponse,
    tags=["Test Account Reset"],
)
def mark_test_account_route(
    customer_code: str,
    payload: TestAccountMarkRequest,
    actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        data = mark_test_account(
            session,
            actor=actor,
            customer_code=customer_code,
            version=payload.version,
            confirmation_code=payload.confirmation_code,
            is_test_data=payload.is_test_data,
        )
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    except reset_service.TestResetError as exc:
        session.rollback()
        return _test_reset_error_response(str(exc), exc.status)
    except OSError:
        session.rollback()
        logger.exception("crm.account.test_reset_storage_error", customer_code=customer_code)
        return _test_reset_error_response(
            "Cannot inspect document storage safely. No reset was committed. Check permissions and reload.",
            409,
        )
    except (DBAPIError, StaleDataError):
        session.rollback()
        logger.exception("crm.account.test_reset_mark_db_error", customer_code=customer_code)
        return _test_reset_error_response(
            "Reset could not acquire its locks or satisfy database constraints. No reset was committed. Reload and review.",
            409,
        )
    return {"success": True, "data": data}


@router.delete(
    "/accounts/{customer_code}/test-reset",
    response_model=TestAccountResetResultResponse,
    tags=["Test Account Reset"],
)
def execute_test_account_reset_route(
    customer_code: str,
    payload: TestAccountDeleteRequest,
    actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        body, status_code = execute_test_reset(
            session,
            actor=actor,
            customer_code=customer_code,
            version=payload.version,
            confirmation_code=payload.confirmation_code,
            preview_token=payload.preview_token,
        )
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    except reset_service.TestResetError as exc:
        session.rollback()
        return _test_reset_error_response(str(exc), exc.status)
    except OSError:
        session.rollback()
        logger.exception("crm.account.test_reset_storage_error", customer_code=customer_code)
        return _test_reset_error_response(
            "Cannot inspect document storage safely. No reset was committed. Check permissions and reload.",
            409,
        )
    except (DBAPIError, StaleDataError):
        session.rollback()
        logger.exception("crm.account.test_reset_delete_db_error", customer_code=customer_code)
        return _test_reset_error_response(
            "Reset could not acquire its locks or satisfy database constraints. No reset was committed. Reload and review.",
            409,
        )
    return JSONResponse(status_code=status_code, content=body)


@router.get(
    "/test-account-resets/pending",
    response_model=PendingTestAccountResetsResponse,
    tags=["Test Account Reset"],
)
def list_pending_test_resets_route(
    _actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    return {"success": True, "data": list_pending_test_resets(session)}


@router.post(
    "/test-account-resets/{reset_id}/cleanup",
    response_model=TestAccountResetResultResponse,
    tags=["Test Account Reset"],
)
def retry_test_reset_cleanup_route(
    reset_id: str,
    _actor: models.User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> Any:
    try:
        body, status_code = retry_test_reset_cleanup(session, reset_id=reset_id)
    except CrmServiceError as exc:
        session.rollback()
        return _crm_error_response(exc)
    except reset_service.TestResetError as exc:
        session.rollback()
        return _test_reset_error_response(str(exc), exc.status)
    except DBAPIError:
        session.rollback()
        logger.exception("crm.account.test_reset_cleanup_lock_failed", reset_id=reset_id)
        return _test_reset_error_response(
            "Cleanup could not acquire its database locks. Retry later.",
            409,
        )
    return JSONResponse(status_code=status_code, content=body)
