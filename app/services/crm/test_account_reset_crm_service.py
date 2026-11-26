"""Typed service layer for Admin-only Test Account Reset (/api/accounts/{code}/test-reset)."""

from __future__ import annotations

from typing import Any

import sqlalchemy as sa
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

import models
from app.extensions import db
from app.observability import get_logger
from app.services import test_account_reset_service as reset_service
from app.services.auth.rbac import account_in_scope
from app.services.crm.additional_interest_service import CrmServiceError
from app.utils.core.audit import create_audit_log
from app.utils.core.optimistic_locking import check_version

logger = get_logger(__name__)


def _load_account(
    session: Session,
    *,
    actor: models.User,
    customer_code: str,
    lock: bool = True,
) -> Any:
    stmt = (
        sa.select(models.Account)
        .where(models.Account.customer_code == customer_code)
        .execution_options(populate_existing=True)
    )
    if lock:
        stmt = stmt.with_for_update()
    account = session.execute(stmt).scalar_one_or_none()
    if account is None or not account_in_scope(actor, account):
        raise CrmServiceError("Account not found.", status_code=404)
    return account


def inspect_test_reset(
    session: Session,
    *,
    actor: models.User,
    customer_code: str,
) -> dict[str, Any]:
    account = _load_account(session, actor=actor, customer_code=customer_code, lock=False)
    available = bool(reset_service.enabled())
    result: dict[str, Any] = {
        "enabled": available,
        "is_test_data": bool(account.is_test_data),
        "version": int(account.version),
        "preview": None,
    }
    if available and account.is_test_data:
        result["preview"] = reset_service.preview(account)[0]
    return result


def mark_test_account(
    session: Session,
    *,
    actor: models.User,
    customer_code: str,
    version: int,
    confirmation_code: str,
    is_test_data: bool,
) -> dict[str, Any]:
    reset_service.require_enabled(lock=True)
    reset_service.lock_reset_tables()
    account = _load_account(session, actor=actor, customer_code=customer_code, lock=True)
    check_version(account, version)
    if confirmation_code != customer_code:
        raise reset_service.TestResetError("Type the exact Account code to confirm.", 422)

    old = account.is_test_data
    account.is_test_data = is_test_data
    create_audit_log(
        db,
        operation="update",
        entity_type="account",
        entity_id=customer_code,
        changes={"is_test_data": {"old": old, "new": account.is_test_data}},
        note="Administrator explicitly changed fake-test-data designation.",
    )
    session.commit()

    logger.info(
        "crm.account.test_data_marked",
        customer_code=customer_code,
        is_test_data=is_test_data,
        actor_id=actor.id,
    )
    return {
        "is_test_data": bool(account.is_test_data),
        "version": int(account.version),
    }


def _run_cleanup_receipt(session: Session, receipt: Any) -> tuple[dict[str, Any], int]:
    identity = receipt.id
    try:
        reset_service.cleanup_files(receipt)
    except (OSError, reset_service.TestResetError, DBAPIError):
        session.rollback()
        logger.exception("crm.account.test_reset_cleanup_pending", reset_id=identity)
        return (
            {
                "success": True,
                "data": {"reset_id": identity, "cleanup_pending": True},
                "message": (
                    "Database records were deleted, but file cleanup is pending. "
                    "Retry cleanup; do not repeat the reset."
                ),
            },
            202,
        )
    return ({"success": True, "data": {"reset_id": identity, "cleanup_pending": False}}, 200)


def execute_test_reset(
    session: Session,
    *,
    actor: models.User,
    customer_code: str,
    version: int,
    confirmation_code: str,
    preview_token: str,
) -> tuple[dict[str, Any], int]:
    reset_service.require_enabled(lock=True)
    reset_service.lock_reset_tables()
    account = _load_account(session, actor=actor, customer_code=customer_code, lock=True)
    check_version(account, version)
    if confirmation_code != customer_code:
        raise reset_service.TestResetError("Type the exact Account code to confirm.", 422)

    receipt = reset_service.delete_rows(account, preview_token)
    logger.info(
        "crm.account.test_reset_executed",
        customer_code=customer_code,
        reset_id=receipt.id,
        actor_id=actor.id,
    )
    return _run_cleanup_receipt(session, receipt)


def list_pending_test_resets(session: Session) -> list[dict[str, Any]]:
    rows = (
        session.execute(
            sa.select(models.TestAccountReset)
            .where(models.TestAccountReset.completed_at.is_(None))
            .order_by(models.TestAccountReset.created_at.asc())
        )
        .scalars()
        .all()
    )
    return [
        {
            "reset_id": row.id,
            "customer_code": row.customer_code,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]


def retry_test_reset_cleanup(session: Session, *, reset_id: str) -> tuple[dict[str, Any], int]:
    reset_service.require_enabled(lock=True)
    receipt = session.execute(
        sa.select(models.TestAccountReset)
        .where(models.TestAccountReset.id == reset_id)
        .with_for_update()
    ).scalar_one_or_none()
    if receipt is None:
        raise CrmServiceError("Test reset receipt not found.", status_code=404)
    return _run_cleanup_receipt(session, receipt)
