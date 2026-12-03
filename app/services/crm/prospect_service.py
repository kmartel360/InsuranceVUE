"""Typed service layer for Prospects and Rewrite X-Dates (/api/prospects/*).

Replaces the legacy Flask ``app/api/prospects.py`` handlers while preserving:
- Strict ``Account`` ownership contract (``assign_creation_ownership`` / ``validated_ownership_update``)
- Rewrite-only open quotes & X-dates via ``app.services.policy.rewrite_prospect_service``
- Optimistic locking (``version``) on conversion, email logging, X-date actions, and optional update checks
- Atomic rollback and structured ``AuditLog`` + ``structlog`` across all mutations
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from math import ceil
from typing import Any, cast

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

import models
from app.extensions import db
from app.observability import get_logger
from app.services.account_service import (
    OWNERSHIP_FIELDS,
    assign_creation_ownership,
    validated_ownership_update,
)
from app.services.auth.rbac import account_in_scope, apply_account_visibility
from app.services.crm.additional_interest_service import CrmServiceError
from app.utils.core.audit import create_audit_log
from app.utils.core.optimistic_locking import check_version
from app.validation import DomainValidationError

logger = get_logger(__name__)

_AccountModel: Any = models.Account


def _rewrite_prospect_service() -> Any:
    """Lazy import to avoid circular initialization through ``app.api.__init__``."""
    from app.services.policy import rewrite_prospect_service

    return rewrite_prospect_service


def _today_utc() -> date:
    from app.utils.core.settings_service import app_now

    return app_now().date()


def _assigned_user_name(client: Any) -> str | None:
    user = getattr(client, "writing_user_rel", None)
    if not user:
        return None
    return str(user.username or user.email)


def _lines_of_business_interest(quotes: list[dict[str, Any]]) -> list[str]:
    return sorted({str(q["line_of_business_name"]) for q in quotes if q.get("line_of_business_name")})


def serialize_prospect(
    client: Any,
    quotes: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    resolved_quotes: list[dict[str, Any]] = (
        cast(list[dict[str, Any]], _rewrite_prospect_service().quotes_for_accounts([client])[client.customer_code])
        if quotes is None
        else quotes
    )
    return {
        "id": client.customer_code,
        "version": int(client.version),
        "customer_code": client.customer_code,
        "customer_type": client.customer_type or "personal",
        "first_name": None,
        "last_name": None,
        "company_name": client.name if client.customer_type == "commercial" else None,
        "display_name": client.name or "(No name)",
        "phones": client.phones or [],
        "emails": client.emails or [],
        "address": client.address1,
        "city": client.city,
        "province": client.province,
        "postal_code": client.postal_code,
        "source": client.source,
        "status": client.lifecycle_status or ("new" if client.is_prospect else "client"),
        "lifecycle_status": client.lifecycle_status or ("prospect" if client.is_prospect else "client"),
        "is_prospect": bool(client.is_prospect),
        "do_not_solicit": bool(client.do_not_solicit),
        "notes": client.notes,
        "follow_up_date": client.follow_up_date.isoformat() if client.follow_up_date else None,
        "estimated_annual_premium": (
            float(client.estimated_annual_premium)
            if client.estimated_annual_premium is not None
            else None
        ),
        "lines_of_business_interest": _lines_of_business_interest(resolved_quotes),
        "brokerage_id": client.brokerage_id,
        "branch_id": client.branch_id,
        "assigned_user_id": client.writing_user_id,
        "assigned_user_name": _assigned_user_name(client),
        "created_at": client.created_at.isoformat() if client.created_at else None,
        "updated_at": client.updated_at.isoformat() if client.updated_at else None,
        "quotes": resolved_quotes,
    }


def _get_scoped_prospect(
    session: Session,
    user: models.User,
    identifier: str,
    *,
    lock: bool = False,
) -> Any:
    code = str(identifier).strip()
    stmt = sa.select(models.Account).where(models.Account.customer_code == code)
    if lock:
        stmt = stmt.with_for_update().execution_options(populate_existing=True)
    else:
        stmt = stmt.options(joinedload(cast(Any, _AccountModel.writing_user_rel)))
    client = session.execute(stmt).scalar_one_or_none()
    if client is None or not client.is_prospect or not account_in_scope(user, client):
        raise CrmServiceError("Client not found", status_code=404)
    return client


def _resolve_ownership_payload(raw_fields: dict[str, Any]) -> dict[str, Any]:
    provided = {key: raw_fields[key] for key in OWNERSHIP_FIELDS if key in raw_fields}
    if "assigned_user_id" in raw_fields:
        alias = raw_fields["assigned_user_id"]
        if (
            alias is not None
            and provided.get("writing_user_id") is not None
            and alias != provided["writing_user_id"]
        ):
            raise DomainValidationError(
                {"assigned_user_id": ["Conflicting writing user assignments."]}
            )
        if alias is not None or "writing_user_id" not in provided:
            provided["writing_user_id"] = alias
    return provided


def list_prospects(
    session: Session,
    *,
    user: models.User,
    status_filter: str | None = None,
    source_filter: str | None = None,
    assigned_user_id: int | None = None,
    brokerage_id: int | None = None,
    branch_id: int | None = None,
    search: str | None = None,
    page: int | None = None,
    per_page: int = 50,
) -> dict[str, Any]:
    safe_per_page = max(1, min(per_page, 500))

    stmt = apply_account_visibility(
        sa.select(models.Account)
        .options(joinedload(cast(Any, _AccountModel.writing_user_rel)))
        .where(models.Account.is_prospect.is_(True)),
        user,
    )

    if status_filter and status_filter.strip():
        stmt = stmt.where(models.Account.lifecycle_status == status_filter.strip())
    if source_filter and source_filter.strip():
        stmt = stmt.where(models.Account.source == source_filter.strip())
    if assigned_user_id is not None:
        stmt = stmt.where(models.Account.writing_user_id == assigned_user_id)
    if brokerage_id is not None:
        stmt = stmt.where(models.Account.brokerage_id == brokerage_id)
    if branch_id is not None:
        stmt = stmt.where(models.Account.branch_id == branch_id)
    if search and search.strip():
        escaped = search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        like = f"%{escaped}%"
        stmt = stmt.where(
            sa.or_(
                models.Account.name.ilike(like, escape="\\"),
                models.Account.contact.ilike(like, escape="\\"),
                models.Account.address1.ilike(like, escape="\\"),
            )
        )

    ordered = stmt.order_by(models.Account.created_at.desc(), models.Account.customer_code.desc())

    if page is not None:
        safe_page = max(1, page)
        total = int(
            session.execute(sa.select(sa.func.count()).select_from(stmt.subquery())).scalar_one()
        )
        items = (
            session.execute(ordered.offset((safe_page - 1) * safe_per_page).limit(safe_per_page))
            .scalars()
            .all()
        )
        quotes_by_code = _rewrite_prospect_service().quotes_for_accounts(items)
        pages = ceil(total / safe_per_page) if safe_per_page > 0 else 0
        return {
            "success": True,
            "data": [
                serialize_prospect(item, quotes_by_code[item.customer_code]) for item in items
            ],
            "meta": {
                "page": safe_page,
                "per_page": safe_per_page,
                "total": total,
                "pages": pages,
            },
        }

    items = session.execute(ordered.limit(safe_per_page)).scalars().all()
    quotes_by_code = _rewrite_prospect_service().quotes_for_accounts(items)
    return {
        "success": True,
        "data": [serialize_prospect(item, quotes_by_code[item.customer_code]) for item in items],
    }


def get_prospect(session: Session, *, user: models.User, prospect_id: str) -> dict[str, Any]:
    client = _get_scoped_prospect(session, user, prospect_id)
    return serialize_prospect(client)


def create_prospect(
    session: Session,
    *,
    actor: models.User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    ownership = _resolve_ownership_payload(payload)

    customer_type = (
        payload.get("customer_type")
        if payload.get("customer_type") in ("personal", "commercial")
        else "personal"
    )
    display_name = (
        (payload.get("name") or "").strip()
        or (payload.get("company_name") or "").strip()
        or " ".join(
            part.strip()
            for part in (payload.get("first_name") or "", payload.get("last_name") or "")
            if part and part.strip()
        ).strip()
    )
    if not display_name:
        raise DomainValidationError(
            {"name": ["At least one of name, company_name or first_name/last_name is required."]}
        )

    lifecycle = (
        str(payload.get("lifecycle_status") or payload.get("status") or "new").strip() or "new"
    )
    est_premium = payload.get("estimated_annual_premium")
    est_val = float(est_premium) if isinstance(est_premium, Decimal) else est_premium

    client: Any = None
    for attempt in range(5):
        client = _AccountModel(
            customer_code=models.Account.generate_customer_code(),
            customer_type=customer_type,
            name=display_name[:128],
            contact=payload.get("contact"),
            phones=payload.get("phones") or [],
            emails=payload.get("emails") or [],
            address1=payload.get("address"),
            city=payload.get("city"),
            province=payload.get("province"),
            postal_code=payload.get("postal_code"),
            notes=payload.get("notes"),
            active=bool(payload.get("active", True)),
            is_prospect=True,
            lifecycle_status=lifecycle,
            source=payload.get("source"),
            do_not_solicit=bool(payload.get("do_not_solicit", False)),
            follow_up_date=payload.get("follow_up_date"),
            estimated_annual_premium=est_val,
            **ownership,
        )
        assign_creation_ownership(client, actor)
        try:
            with session.begin_nested():
                session.add(client)
                session.flush()
            break
        except IntegrityError as exc:
            constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
            if constraint == "account_pkey" and attempt < 4:
                continue
            raise
    assert client is not None
    create_audit_log(
        db,
        operation="create",
        entity_type="account",
        entity_id=client.customer_code,
        changes={"ownership": {key: getattr(client, key) for key in OWNERSHIP_FIELDS}},
        note="Created through prospect workflow.",
    )
    session.commit()

    logger.info(
        "crm.prospect.created",
        customer_code=client.customer_code,
        actor_id=actor.id,
    )
    return serialize_prospect(client)


def update_prospect(
    session: Session,
    *,
    actor: models.User,
    prospect_id: str,
    updates: dict[str, Any],
) -> dict[str, Any]:
    from app.services.auth.permissions import user_has_permission
    from app.services.member_service import validate_account_edit

    client = _get_scoped_prospect(session, actor, prospect_id, lock=True)

    if "version" not in updates or updates["version"] is None:
        raise DomainValidationError({"version": ["version is required to update a prospect."]})
    check_version(client, int(updates["version"]))

    if (
        "active" in updates
        and updates["active"] is not None
        and bool(updates["active"]) != bool(client.active)
        and not user_has_permission(actor, "clients.delete")
    ):
        raise CrmServiceError(
            "Permission 'clients.delete' required to change prospect active status.",
            status_code=403,
        )

    # Enforce Member-derived field protection (name, address1..postal_code)
    derived_check: dict[str, Any] = {}
    if "name" in updates and updates["name"] is not None:
        derived_check["name"] = str(updates["name"]).strip()
    if "address" in updates:
        derived_check["address1"] = updates["address"]
    for addr_key in ("city", "province", "postal_code"):
        if addr_key in updates:
            derived_check[addr_key] = updates[addr_key]
    if derived_check:
        validate_account_edit(client, derived_check)

    ownership_changes: dict[str, Any] = {}
    if any(key in updates for key in (*OWNERSHIP_FIELDS, "assigned_user_id")):
        ownership_input = _resolve_ownership_payload(updates)
        ownership = validated_ownership_update(client, ownership_input, actor)
        ownership_changes = {
            key: {"old": getattr(client, key), "new": value}
            for key, value in ownership.items()
            if getattr(client, key) != value
        }
        for key in ownership_changes:
            setattr(client, key, ownership[key])

    field_changes: dict[str, Any] = {}

    def _set_audited(attr: str, new_val: Any) -> None:
        old_val = getattr(client, attr)
        if old_val != new_val:
            field_changes[attr] = {"old": old_val, "new": new_val}
            setattr(client, attr, new_val)

    if "name" in updates and updates["name"] is not None:
        cleaned = str(updates["name"]).strip()
        if cleaned:
            _set_audited("name", cleaned)
    if "contact" in updates:
        _set_audited("contact", updates["contact"])
    if "phones" in updates:
        _set_audited("phones", updates["phones"] or [])
    if "emails" in updates:
        _set_audited("emails", updates["emails"] or [])
    if "address" in updates:
        _set_audited("address1", updates["address"])
    if "city" in updates:
        _set_audited("city", updates["city"])
    if "province" in updates:
        _set_audited("province", updates["province"])
    if "postal_code" in updates:
        _set_audited("postal_code", updates["postal_code"])
    if "notes" in updates:
        _set_audited("notes", updates["notes"])
    if "active" in updates and updates["active"] is not None:
        _set_audited("active", bool(updates["active"]))
    if "status" in updates and updates["status"] is not None:
        cleaned_status = str(updates["status"]).strip()
        if cleaned_status:
            _set_audited("lifecycle_status", cleaned_status)
    if "lifecycle_status" in updates and updates["lifecycle_status"] is not None:
        cleaned_lc = str(updates["lifecycle_status"]).strip()
        if cleaned_lc:
            _set_audited("lifecycle_status", cleaned_lc)
    if "source" in updates:
        _set_audited("source", updates["source"])
    if "customer_type" in updates and updates["customer_type"] in ("personal", "commercial"):
        _set_audited("customer_type", updates["customer_type"])
    if "do_not_solicit" in updates and updates["do_not_solicit"] is not None:
        _set_audited("do_not_solicit", bool(updates["do_not_solicit"]))
    if "follow_up_date" in updates:
        _set_audited("follow_up_date", updates["follow_up_date"])
    if "estimated_annual_premium" in updates:
        est_val = updates["estimated_annual_premium"]
        _set_audited(
            "estimated_annual_premium",
            float(est_val) if isinstance(est_val, Decimal) else est_val,
        )

    client.updated_at = _today_utc()
    if ownership_changes:
        create_audit_log(
            db,
            operation="update",
            entity_type="account",
            entity_id=client.customer_code,
            changes=ownership_changes,
            note="Prospect ownership assignment.",
        )
    if field_changes:
        create_audit_log(
            db,
            operation="update",
            entity_type="account",
            entity_id=client.customer_code,
            changes=field_changes,
            note=f"Updated {len(field_changes)} prospect field(s).",
        )

    session.commit()
    logger.info(
        "crm.prospect.updated",
        customer_code=client.customer_code,
        actor_id=actor.id,
    )
    return serialize_prospect(client)


def delete_prospect(
    session: Session,
    *,
    actor: models.User,
    prospect_id: str,
) -> None:
    client = _get_scoped_prospect(session, actor, prospect_id, lock=True)
    has_rewrite = session.execute(
        sa.select(models.PolicyRewriteQuote.id)
        .where(models.PolicyRewriteQuote.client_customer_code == client.customer_code)
        .limit(1)
    ).scalar_one_or_none()
    if has_rewrite is not None:
        raise CrmServiceError(
            "This prospect has rewrite quotes or policies. Deactivate the Account instead; its history must be retained.",
            status_code=409,
        )

    code = client.customer_code
    name = client.name
    try:
        session.delete(client)
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise CrmServiceError(
            "This prospect is referenced by related records and cannot be deleted. Deactivate the Account instead.",
            status_code=409,
        ) from exc

    create_audit_log(
        db,
        operation="delete",
        entity_type="account",
        entity_id=code,
        changes={"deleted_prospect": {"customer_code": code, "name": name}},
        note="Deleted prospect account.",
    )
    session.commit()
    logger.info("crm.prospect.deleted", customer_code=code, actor_id=actor.id)


def convert_prospect(
    session: Session,
    *,
    actor: models.User,
    prospect_id: str,
    version: int,
) -> dict[str, Any]:
    from app.utils.documents.document_service import DocumentService

    client = _get_scoped_prospect(session, actor, prospect_id, lock=True)
    check_version(client, version)
    if not client.active:
        raise CrmServiceError(
            "Inactive prospects cannot be converted. Reactivate the prospect first.",
            status_code=409,
        )
    if (client.lifecycle_status or "").lower() == "lost":
        raise CrmServiceError(
            "Lost prospects cannot be converted directly. Reopen the prospect stage first.",
            status_code=409,
        )

    client.is_prospect = False
    client.lifecycle_status = "client"
    client.updated_at = _today_utc()
    session.flush()

    create_audit_log(
        db,
        operation="update",
        entity_type="account",
        entity_id=client.customer_code,
        changes={
            "action": "prospect_convert",
            "is_prospect": {"old": True, "new": False},
            "lifecycle_status": "client",
        },
        note="Converted prospect to active client.",
    )
    session.commit()
    DocumentService.ensure_account_directories(client.customer_code, client.name)

    logger.info(
        "crm.prospect.converted",
        customer_code=client.customer_code,
        actor_id=actor.id,
    )
    return {
        "success": True,
        "message": "Prospect successfully converted to client.",
        "customer_code": client.customer_code,
        "version": int(client.version),
        "data": serialize_prospect(client),
    }


def log_prospect_email(
    session: Session,
    *,
    actor: models.User,
    prospect_id: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    client = _get_scoped_prospect(session, actor, prospect_id, lock=True)
    if client.do_not_solicit:
        raise CrmServiceError(
            "This prospect is marked Do Not Solicit (CASL). Outreach emails are blocked.",
            status_code=403,
        )
    _rewrite_prospect_service().log_email(client, data)
    session.commit()
    logger.info(
        "crm.prospect.email_logged",
        customer_code=client.customer_code,
        quote_id=data.get("quote_id"),
        actor_id=actor.id,
    )
    return {
        "success": True,
        "notes": client.notes,
        "version": int(client.version),
        "follow_up_date": client.follow_up_date.isoformat() if client.follow_up_date else None,
    }


def list_upcoming_x_dates(
    *,
    user: models.User,
    days: int = 90,
    lob: str | None = None,
    status_filter: str | None = None,
) -> list[dict[str, Any]]:
    options: dict[str, Any] = {"days": days}
    if lob:
        options["lob"] = lob
    if status_filter:
        options["status"] = status_filter
    return cast(list[dict[str, Any]], _rewrite_prospect_service().upcoming_x_dates(options, user))


def apply_prospect_x_date_action(
    session: Session,
    *,
    actor: models.User,
    quote_id: int,
    action: str,
    version: int,
) -> dict[str, Any]:
    result = _rewrite_prospect_service().apply_x_date_action(
        quote_id,
        {"action": action, "version": version},
        actor,
    )
    session.commit()
    logger.info(
        "crm.prospect.x_date_action",
        quote_id=quote_id,
        action=action,
        actor_id=actor.id,
    )
    return cast(dict[str, Any], result)
