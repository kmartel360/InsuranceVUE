"""Typed service layer for Client Activities (CRUD, bulk actions, stats, iCal export, Google Calendar sync)."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, date, datetime
from math import ceil
from typing import Any, cast

import sqlalchemy as sa
from sqlalchemy.orm import Session, joinedload

import models
from app.extensions import db
from app.observability import get_logger
from app.services.auth.rbac import (
    account_in_scope,
    activity_in_scope,
    apply_activity_visibility,
)
from app.services.crm.additional_interest_service import CrmServiceError
from app.services.crm.query_filters import apply_query_filters
from app.services.google import calendar_service
from app.utils.core.audit import create_audit_log

logger = get_logger(__name__)

_ActivityModel: Any = models.ClientActivity
_DocumentModel: Any = models.Document

ACTIVITY_LIST_FILTER_FIELDS = (
    "client_customer_code",
    "status",
    "activity_type",
    "priority",
    "source",
    "title",
    "related_policy_id",
    "related_document_id",
    "created_by_user_id",
    "assigned_to_user_id",
    "follow_up_date",
    "created_at",
    "closed_at",
)

ACTIVITY_SORT_FIELDS = {
    "created_at",
    "follow_up_date",
    "priority",
    "status",
    "activity_type",
    "updated_at",
}


def _now_utc_naive() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _activity_load_options(
    *,
    include_client: bool = True,
    include_policy: bool = True,
    include_document: bool = True,
    include_created_by: bool = True,
    include_closed_by: bool = True,
) -> list[Any]:
    opts: list[Any] = []
    if include_client:
        opts.append(joinedload(cast(Any, _ActivityModel.client)))
    if include_policy:
        opts.append(joinedload(cast(Any, _ActivityModel.policy)))
    if include_document:
        opts.append(
            joinedload(cast(Any, _ActivityModel.document)).joinedload(
                cast(Any, _DocumentModel.category)
            )
        )
    if include_created_by:
        opts.append(joinedload(cast(Any, _ActivityModel.created_by)))
    if include_closed_by:
        opts.append(joinedload(cast(Any, _ActivityModel.closed_by)))
    return opts


def serialize_activity(row: Any) -> dict[str, Any]:
    doc = row.document
    doc_cat = doc.category.name if doc is not None and doc.category is not None else None
    return {
        "id": row.id,
        "activity_type": row.activity_type,
        "source": row.source or "manual",
        "title": row.title,
        "description": row.description,
        "notes": row.notes,
        "status": row.status,
        "priority": row.priority,
        "client_customer_code": row.client_customer_code,
        "google_event_id": row.google_event_id,
        "related_policy_id": row.related_policy_id,
        "related_document_id": row.related_document_id,
        "created_by_user_id": row.created_by_user_id,
        "assigned_to_user_id": row.assigned_to_user_id,
        "closed_by_user_id": row.closed_by_user_id,
        "closed_at": row.closed_at.isoformat() if row.closed_at else None,
        "follow_up_date": row.follow_up_date.isoformat() if row.follow_up_date else None,
        "reminder_sent": bool(row.reminder_sent),
        "created_at": row.created_at.isoformat() if row.created_at else "",
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
        "client_name": row.client.name if row.client is not None else None,
        "related_policy_number": row.policy.policy_number if row.policy is not None else None,
        "related_document_name": doc.filename if doc is not None else None,
        "related_document_category": doc_cat,
        "created_by_username": row.created_by.username if row.created_by is not None else None,
        "closed_by_username": row.closed_by.username if row.closed_by is not None else None,
    }


def _validate_client_and_links(
    session: Session,
    *,
    user: models.User,
    client_customer_code: str | None,
    assigned_to_user_id: int | None,
    related_policy_id: int | None,
    related_document_id: int | None,
) -> tuple[str | None, int | None, int | None]:
    from app.services.auth.rbac import user_is_admin

    clean_code = (
        client_customer_code.strip()
        if isinstance(client_customer_code, str) and client_customer_code.strip()
        else None
    )
    resolved_policy_id = related_policy_id
    resolved_document_id = related_document_id
    if clean_code is not None:
        acct = session.get(models.Account, clean_code)
        if acct is None or not account_in_scope(user, acct):
            raise CrmServiceError("Client not found.", status_code=404)
    else:
        resolved_policy_id = None

    if assigned_to_user_id is not None:
        assignee = session.get(models.User, assigned_to_user_id)
        if assignee is None or not assignee.active:
            raise CrmServiceError(f"Assigned user {assigned_to_user_id} not found.", status_code=404)
        if not user_is_admin(user) and assignee.id != user.id:
            if not user.brokerage_id or assignee.brokerage_id != user.brokerage_id:
                raise CrmServiceError(
                    f"Assigned user {assigned_to_user_id} not found.",
                    status_code=404,
                )

    if resolved_policy_id is not None:
        policy = session.get(models.PolicyRewriteQuote, resolved_policy_id)
        if policy is None or policy.client_customer_code != clean_code:
            raise CrmServiceError(f"Related policy {resolved_policy_id} not found.", status_code=404)

    if resolved_document_id is not None:
        doc = session.get(models.Document, resolved_document_id)
        if doc is None:
            raise CrmServiceError(
                f"Related document {resolved_document_id} not found.",
                status_code=404,
            )
        if clean_code is not None:
            if doc.client_customer_code != clean_code:
                raise CrmServiceError(
                    f"Related document {resolved_document_id} not found.",
                    status_code=404,
                )
        else:
            if doc.client_customer_code is not None or (
                not user_is_admin(user) and doc.user_id != user.id
            ):
                raise CrmServiceError(
                    f"Related document {resolved_document_id} not found.",
                    status_code=404,
                )

    return clean_code, resolved_policy_id, resolved_document_id


def list_activities(
    session: Session,
    *,
    user: models.User,
    query_params: Mapping[str, str],
    page: int | None = None,
    limit: int | None = None,
    per_page: int | None = None,
    sort: str = "created_at",
    order: str = "desc",
    include: str | None = None,
) -> dict[str, Any] | list[dict[str, Any]]:
    use_pagination = page is not None or limit is not None or per_page is not None

    stmt = apply_activity_visibility(sa.select(models.ClientActivity), user)
    stmt = stmt.options(*_activity_load_options())
    stmt = apply_query_filters(stmt, models.ClientActivity, query_params, ACTIVITY_LIST_FILTER_FIELDS)

    sort_field = sort if sort in ACTIVITY_SORT_FIELDS else "created_at"
    sort_col = getattr(models.ClientActivity, sort_field)
    is_desc = order.lower() != "asc"

    if sort_field == "follow_up_date":
        order_expr = sort_col.desc().nullslast() if is_desc else sort_col.asc().nullslast()
    else:
        order_expr = sort_col.desc() if is_desc else sort_col.asc()
    stmt = stmt.order_by(order_expr, models.ClientActivity.id.desc())

    if use_pagination:
        safe_page = max(1, page or 1)
        raw_limit = limit if limit is not None else (per_page if per_page is not None else 50)
        safe_limit = max(1, min(raw_limit, 1000))

        total = int(
            session.execute(sa.select(sa.func.count()).select_from(stmt.subquery())).scalar_one()
        )
        rows = (
            session.execute(stmt.offset((safe_page - 1) * safe_limit).limit(safe_limit))
            .scalars()
            .all()
        )
        pages = ceil(total / safe_limit) if safe_limit > 0 else 0
        return {
            "data": [serialize_activity(row) for row in rows],
            "total": total,
            "page": safe_page,
            "per_page": safe_limit,
            "pages": pages,
            "pagination": {
                "total": total,
                "page": safe_page,
                "limit": safe_limit,
                "pages": pages,
            },
        }

    rows = session.execute(stmt).scalars().all()
    return [serialize_activity(row) for row in rows]


def get_activity(session: Session, *, user: models.User, activity_id: int) -> dict[str, Any]:
    stmt = (
        sa.select(models.ClientActivity)
        .options(*_activity_load_options())
        .where(models.ClientActivity.id == activity_id)
    )
    row = session.execute(stmt).scalar_one_or_none()
    if row is None or not activity_in_scope(user, row):
        raise CrmServiceError("Activity not found.", status_code=404)
    return serialize_activity(row)


def create_activity(
    session: Session,
    *,
    actor: models.User,
    activity_type: str,
    title: str,
    source: str = "manual",
    description: str | None = None,
    notes: str | None = None,
    status: str = "open",
    priority: str = "medium",
    client_customer_code: str | None = None,
    related_policy_id: int | None = None,
    related_document_id: int | None = None,
    assigned_to_user_id: int | None = None,
    follow_up_date: date | None = None,
    reminder_sent: bool = False,
    sync_to_google: bool | None = None,
) -> dict[str, Any]:
    from app.services.auth.rbac import user_is_admin

    clean_title = title.strip()
    if not clean_title:
        raise CrmServiceError("Title is required.", status_code=422)

    clean_code, resolved_policy_id, resolved_document_id = _validate_client_and_links(
        session,
        user=actor,
        client_customer_code=client_customer_code,
        assigned_to_user_id=assigned_to_user_id,
        related_policy_id=related_policy_id,
        related_document_id=related_document_id,
    )

    effective_source = source if user_is_admin(actor) else "manual"
    closed_at = _now_utc_naive() if status == "closed" else None
    closed_by = actor.id if status == "closed" else None

    row = _ActivityModel(
        activity_type=activity_type,
        source=effective_source,
        title=clean_title,
        description=description,
        notes=notes,
        status=status,
        priority=priority,
        client_customer_code=clean_code,
        related_policy_id=resolved_policy_id,
        related_document_id=resolved_document_id,
        created_by_user_id=actor.id,
        assigned_to_user_id=assigned_to_user_id,
        closed_at=closed_at,
        closed_by_user_id=closed_by,
        follow_up_date=follow_up_date,
        reminder_sent=reminder_sent,
    )
    session.add(row)
    session.flush()

    if sync_to_google is True:
        calendar_service.sync_activity_to_google(actor, row, sync_enabled=True)

    create_audit_log(
        db,
        operation="create",
        entity_type="client_activity",
        entity_id=row.id,
        changes={
            "title": clean_title,
            "activity_type": activity_type,
            "status": status,
            "priority": priority,
            "client_customer_code": clean_code,
        },
        note=f"Created activity '{clean_title}'.",
    )
    session.commit()

    reloaded = session.execute(
        sa.select(models.ClientActivity)
        .options(*_activity_load_options())
        .where(models.ClientActivity.id == row.id)
    ).scalar_one()

    logger.info(
        "crm.activity.created",
        activity_id=row.id,
        client_customer_code=clean_code,
        actor_id=actor.id,
    )
    return serialize_activity(reloaded)


def update_activity(
    session: Session,
    *,
    actor: models.User,
    activity_id: int,
    updates: dict[str, Any],
    sync_to_google: bool | None = None,
) -> dict[str, Any]:
    stmt = (
        sa.select(models.ClientActivity)
        .options(*_activity_load_options())
        .where(models.ClientActivity.id == activity_id)
    )
    row = session.execute(stmt).scalar_one_or_none()
    if row is None or not activity_in_scope(actor, row):
        raise CrmServiceError("Activity not found.", status_code=404)

    from app.services.auth.rbac import user_is_admin

    before_status = row.status
    before_title = row.title
    is_admin = user_is_admin(actor)

    if row.source == "system" and not is_admin:
        _protected_fields = (
            "title",
            "activity_type",
            "source",
            "description",
            "client_customer_code",
            "related_policy_id",
            "related_document_id",
        )
        for pfield in _protected_fields:
            if pfield in updates and updates[pfield] != getattr(row, pfield):
                raise CrmServiceError(
                    "System-generated activity details cannot be modified by non-administrators.",
                    status_code=403,
                )

    next_code = updates.get("client_customer_code", row.client_customer_code)
    next_assigned = updates.get("assigned_to_user_id", row.assigned_to_user_id)
    next_policy = updates.get("related_policy_id", row.related_policy_id)
    next_doc = updates.get("related_document_id", row.related_document_id)

    clean_code, resolved_policy_id, resolved_document_id = _validate_client_and_links(
        session,
        user=actor,
        client_customer_code=next_code,
        assigned_to_user_id=next_assigned,
        related_policy_id=next_policy,
        related_document_id=next_doc,
    )

    if "title" in updates and updates["title"] is not None:
        clean_title = str(updates["title"]).strip()
        if not clean_title:
            raise CrmServiceError("Title cannot be empty.", status_code=422)
        row.title = clean_title
    if "activity_type" in updates and updates["activity_type"] is not None:
        row.activity_type = updates["activity_type"]
    if "source" in updates and updates["source"] is not None and is_admin:
        row.source = updates["source"]
    if "description" in updates:
        row.description = updates["description"]
    if "notes" in updates:
        row.notes = updates["notes"]
    if "priority" in updates and updates["priority"] is not None:
        row.priority = updates["priority"]
    if "follow_up_date" in updates:
        row.follow_up_date = updates["follow_up_date"]
    if "reminder_sent" in updates and updates["reminder_sent"] is not None:
        row.reminder_sent = bool(updates["reminder_sent"])
    if "assigned_to_user_id" in updates:
        row.assigned_to_user_id = next_assigned
    if "related_document_id" in updates or clean_code is None:
        row.related_document_id = resolved_document_id

    row.client_customer_code = clean_code
    row.related_policy_id = resolved_policy_id

    if "status" in updates and updates["status"] is not None:
        row.status = updates["status"]

    if before_status != "closed" and row.status == "closed":
        row.closed_at = _now_utc_naive()
        row.closed_by_user_id = actor.id
    elif before_status == "closed" and row.status == "open":
        row.closed_at = None
        row.closed_by_user_id = None

    row.updated_at = _now_utc_naive()
    session.flush()

    calendar_service.sync_activity_to_google(
        actor,
        row,
        sync_enabled=sync_to_google if isinstance(sync_to_google, bool) else None,
    )

    create_audit_log(
        db,
        operation="update",
        entity_type="client_activity",
        entity_id=row.id,
        changes={
            "before": {"title": before_title, "status": before_status},
            "after": {"title": row.title, "status": row.status},
        },
        note=f"Updated activity #{row.id}.",
    )
    session.commit()

    reloaded = session.execute(
        sa.select(models.ClientActivity)
        .options(*_activity_load_options())
        .where(models.ClientActivity.id == row.id)
    ).scalar_one()

    logger.info("crm.activity.updated", activity_id=row.id, status=row.status, actor_id=actor.id)
    return serialize_activity(reloaded)


def delete_activity(session: Session, *, actor: models.User, activity_id: int) -> None:
    from app.services.auth.rbac import user_is_admin

    row = session.get(models.ClientActivity, activity_id)
    if row is None or not activity_in_scope(actor, row):
        raise CrmServiceError("Activity not found.", status_code=404)
    if row.source == "system" and not user_is_admin(actor):
        raise CrmServiceError(
            "System-generated activities can only be deleted by an administrator.",
            status_code=403,
        )

    snapshot = {"id": row.id, "title": row.title, "client_customer_code": row.client_customer_code}
    calendar_service.delete_activity_google_event(actor, row)
    session.delete(row)
    create_audit_log(
        db,
        operation="delete",
        entity_type="client_activity",
        entity_id=activity_id,
        changes={"deleted": snapshot},
        note=f"Deleted activity #{activity_id}.",
    )
    session.commit()

    logger.info("crm.activity.deleted", activity_id=activity_id, actor_id=actor.id)

