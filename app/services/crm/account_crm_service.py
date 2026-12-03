"""Typed service layer for Accounts CRUD, Search, Merge, Customer Code Change & Enrollment.

Replaces the legacy Flask ``app/api/account.py`` handlers while fixing:
- Incomplete child FK re-pointing on ``POST /api/accounts/{old_code}/change-code``
  (now updates ALL tables in ``merge_service.ACCOUNT_REFERENCES`` + ``AccountMemberLink`` + ``GoogleContactClient``)
- Policy search in ``GET /api/accounts/search`` backed by ``PolicyRewriteQuote``
- ``filter[active_eq]=false`` bug where default ``active == True`` was still appended
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta
from math import ceil
from typing import Any, cast

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import models
from app.extensions import db
from app.observability import get_logger
from app.services.auth.rbac import account_in_scope, apply_account_visibility
from app.services.crm.additional_interest_service import CrmServiceError
from app.services.crm.query_filters import apply_query_filters
from app.utils.core.audit import create_audit_log
from app.utils.core.optimistic_locking import check_version, required_version
from app.utils.documents.document_service import DocumentService
from app.validation import DomainValidationError

logger = get_logger(__name__)

_AccountModel: Any = models.Account
_QuoteModel: Any = models.PolicyRewriteQuote

ACCOUNT_FILTER_FIELDS = (
    "name",
    "customer_code",
    "active",
    "province",
    "city",
    "customer_type",
    "created_at",
    "updated_at",
    "postal_code",
)

ACCOUNT_SORT_FIELDS = {
    "name",
    "customer_code",
    "created_at",
    "updated_at",
    "customer_type",
    "province",
    "city",
}


def _today_utc() -> date:
    from app.utils.core.settings_service import app_now

    return app_now().date()


def _account_fields_to_include(
    *,
    include_policies: bool = False,
    include_quotes: bool = False,
    include_edit_fields: bool = False,
) -> list[str]:
    fields = [
        "customer_code",
        "name",
        "customer_type",
        "contact",
        "primary_phone",
        "primary_email",
        "phones",
        "emails",
        "address1",
        "address2",
        "city",
        "province",
        "postal_code",
        "active",
        "is_prospect",
        "lifecycle_status",
        "source",
        "created_at",
        "updated_at",
        "version",
    ]
    if include_edit_fields:
        fields.extend(
            [
                "notes",
                "brokerage_id",
                "branch_id",
                "writing_user_id",
                "follow_up_date",
                "do_not_solicit",
                "estimated_annual_premium",
                "policy_rewrite_enabled",
                "policy_rewrite_available",
                "policy_rewrite_global_enabled",
                "is_test_data",
            ]
        )
    if include_policies:
        fields.extend(
            [
                "policies",
                "total_premium",
                "total_premium_formatted",
                "total_commission",
                "total_commission_formatted",
            ]
        )
    if include_quotes:
        fields.append("quotes")
    return fields


def _dump_accounts(
    accounts: Any,
    *,
    many: bool,
    include_policies: bool = False,
    include_quotes: bool = False,
    include_events: bool = False,
    include_edit_fields: bool = False,
) -> Any:
    from app.schemas.crm_internal import dump_account, dump_accounts

    fields = _account_fields_to_include(
        include_policies=include_policies,
        include_quotes=include_quotes,
        include_edit_fields=include_edit_fields,
    )
    if many:
        return dump_accounts(accounts, only=fields, include_events=include_events)
    return dump_account(accounts, only=fields, include_events=include_events)


def list_accounts(
    session: Session,
    *,
    user: models.User,
    query_params: Mapping[str, str],
    page: int | None = None,
    limit: int | None = None,
    per_page: int | None = None,
    sort: str = "name",
    order: str = "asc",
    include: str | None = None,
) -> dict[str, Any]:
    use_pagination = page is not None or limit is not None or per_page is not None
    include_set = {
        item.strip().lower() for item in (include or "").split(",") if item.strip()
    }
    include_policies = bool({"policies", "policy"} & include_set)
    include_events = bool({"events", "event"} & include_set)

    stmt: Any = apply_account_visibility(sa.select(models.Account), user)

    # Apply standard filter[field_op]=value query filters
    for key, value in query_params.items():
        if key == "filter[active]":
            # Legacy shorthand filter[active]=true/false
            lowered = value.strip().lower()
            if lowered in ("true", "1", "yes"):
                stmt = stmt.where(models.Account.active.is_(True))
            elif lowered in ("false", "0", "no"):
                stmt = stmt.where(models.Account.active.is_(False))
    # Apply typed query filters for all operator forms (e.g. filter[active_eq], filter[city_contains])
    non_shorthand = {k: v for k, v in query_params.items() if k != "filter[active]"}
    if non_shorthand:
        sub_stmt = apply_query_filters(
            sa.select(models.Account.customer_code),
            models.Account,
            non_shorthand,
            ACCOUNT_FILTER_FIELDS,
        )
        if sub_stmt._where_criteria:  # type: ignore[attr-defined]
            stmt = stmt.where(models.Account.customer_code.in_(sub_stmt))

    # Default active-only unless caller explicitly filtered on active (either filter[active] or filter[active_*])
    has_active_filter = any(
        k == "filter[active]" or k.startswith("filter[active_") for k in query_params
    )
    if not has_active_filter:
        stmt = stmt.where(models.Account.active.is_(True))

    # Custom filter: renewal_window (rewrite policies expiring in next N days)
    today = _today_utc()
    renewal_window = query_params.get("filter[renewal_window]")
    if renewal_window:
        try:
            days = int(renewal_window)
            cutoff = today + timedelta(days=days)
            expiring_rewrite = sa.select(_QuoteModel.client_customer_code).where(
                _QuoteModel.status == "issued",
                _QuoteModel.expiry_date.is_not(None),
                _QuoteModel.expiry_date >= today,
                _QuoteModel.expiry_date <= cutoff,
            )
            stmt = stmt.where(models.Account.customer_code.in_(expiring_rewrite))
        except (ValueError, TypeError):
            pass

    # Custom filter: total_premium_gte
    total_premium_gte = query_params.get("filter[total_premium_gte]")
    if total_premium_gte:
        try:
            min_premium = float(total_premium_gte)
            prem_subq = (
                sa.select(
                    _QuoteModel.client_customer_code.label("code"),
                    sa.func.sum(sa.func.coalesce(_QuoteModel.premium, 0)).label("total_premium"),
                )
                .where(_QuoteModel.status == "issued")
                .group_by(_QuoteModel.client_customer_code)
                .subquery()
            )
            stmt = stmt.join(
                prem_subq, models.Account.customer_code == prem_subq.c.code
            ).where(prem_subq.c.total_premium >= min_premium)
        except (ValueError, TypeError):
            pass

    # Custom filter: missing_auto_or_home
    if query_params.get("filter[missing_auto_or_home]") == "true":
        auto_lob_ids = sa.select(models.LineOfBusiness.id).where(
            sa.func.lower(models.LineOfBusiness.name).in_(
                ["auto", "automobile", "personal auto"]
            )
        )
        home_lob_ids = sa.select(models.LineOfBusiness.id).where(
            sa.func.lower(models.LineOfBusiness.name).in_(
                ["home", "homeowners", "tenant", "condo"]
            )
        )
        has_auto = sa.select(_QuoteModel.client_customer_code).where(
            _QuoteModel.status == "issued",
            _QuoteModel.line_of_business_id.in_(auto_lob_ids),
        )
        has_home = sa.select(_QuoteModel.client_customer_code).where(
            _QuoteModel.status == "issued",
            _QuoteModel.line_of_business_id.in_(home_lob_ids),
        )
        stmt = stmt.where(
            sa.or_(
                sa.and_(
                    models.Account.customer_code.in_(has_auto),
                    ~models.Account.customer_code.in_(has_home),
                ),
                sa.and_(
                    models.Account.customer_code.in_(has_home),
                    ~models.Account.customer_code.in_(has_auto),
                ),
            )
        )

    sort_field = sort if sort in ACCOUNT_SORT_FIELDS else "name"
    sort_col = getattr(models.Account, sort_field)
    ordered = stmt.order_by(sort_col.desc() if order.lower() == "desc" else sort_col.asc())

    if use_pagination:
        safe_page = max(1, page or 1)
        raw_limit = limit if limit is not None else (per_page if per_page is not None else 50)
        safe_limit = max(1, min(raw_limit, 500))
        total = int(
            session.execute(sa.select(sa.func.count()).select_from(stmt.subquery())).scalar_one()
        )
        items = list(
            session.execute(ordered.offset((safe_page - 1) * safe_limit).limit(safe_limit))
            .scalars()
            .all()
        )
        serialized = _dump_accounts(
            items,
            many=True,
            include_policies=include_policies,
            include_events=include_events,
        )
        pages = ceil(total / safe_limit) if safe_limit > 0 else 0
        return {
            "data": serialized,
            "total": total,
            "page": safe_page,
            "per_page": safe_limit,
            "pagination": {
                "total": total,
                "page": safe_page,
                "limit": safe_limit,
                "pages": pages,
            },
        }

    items = list(session.execute(ordered.limit(1000)).scalars().all())
    serialized = _dump_accounts(
        items,
        many=True,
        include_policies=include_policies,
        include_events=include_events,
    )
    return {"data": serialized, "total": len(serialized)}


def search_accounts(
    session: Session,
    *,
    user: models.User,
    query: str,
    limit: int = 10,
    include_inactive: bool = False,
) -> list[dict[str, Any]]:
    cleaned = query.strip()
    if len(cleaned) < 2:
        return []

    safe_limit = max(1, min(limit, 50))
    escaped = cleaned.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    search_term = f"%{escaped}%"
    digits_only = re.sub(r"\D", "", cleaned)

    normalized_phone = sa.func.replace(
        sa.func.replace(
            sa.func.replace(
                sa.func.replace(sa.cast(models.Account.phones, sa.Text), "-", ""),
                " ",
                "",
            ),
            "(",
            "",
        ),
        ")",
        "",
    )

    direct_predicates: list[Any] = [
        models.Account.name.ilike(search_term, escape="\\"),
        models.Account.customer_code.ilike(search_term, escape="\\"),
        sa.cast(models.Account.phones, sa.Text).ilike(search_term, escape="\\"),
        sa.cast(models.Account.emails, sa.Text).ilike(search_term, escape="\\"),
    ]
    if len(digits_only) >= 4:
        direct_predicates.append(normalized_phone.ilike(f"%{digits_only}%", escape="\\"))

    rewrite_policy_codes = sa.select(_QuoteModel.client_customer_code).where(
        _QuoteModel.policy_number.is_not(None),
        _QuoteModel.policy_number.ilike(search_term, escape="\\"),
    )

    stmt = apply_account_visibility(sa.select(models.Account), user).where(
        sa.or_(
            *direct_predicates,
            models.Account.customer_code.in_(rewrite_policy_codes),
        )
    )
    if not include_inactive:
        stmt = stmt.where(models.Account.active.is_(True))

    accounts = (
        session.execute(stmt.order_by(models.Account.name.asc()).limit(safe_limit))
        .scalars()
        .all()
    )
    if not accounts:
        return []

    codes = [acct.customer_code for acct in accounts]
    # Batch-fetch matching rewrite policy numbers to avoid N+1
    matching_by_code: dict[str, str] = {}
    rewrite_hits = session.execute(
        sa.select(_QuoteModel.client_customer_code, _QuoteModel.policy_number).where(
            _QuoteModel.client_customer_code.in_(codes),
            _QuoteModel.policy_number.is_not(None),
            _QuoteModel.policy_number.ilike(search_term),
        )
    ).all()
    for code, pnum in rewrite_hits:
        if code not in matching_by_code and pnum:
            matching_by_code[code] = str(pnum)

    return [
        {
            "customer_code": acct.customer_code,
            "customer_type": acct.customer_type,
            "name": acct.name,
            "email": acct.primary_email,
            "phone": acct.primary_phone,
            "city": acct.city,
            "province": acct.province,
            "matching_policy": matching_by_code.get(acct.customer_code),
        }
        for acct in accounts
    ]


def get_account_detail(
    session: Session,
    *,
    user: models.User,
    customer_code: str,
    include: str | None = None,
) -> dict[str, Any]:
    include_set = {
        item.strip().lower() for item in (include or "").split(",") if item.strip()
    }
    include_policies = bool({"policies", "policy"} & include_set)
    include_events = bool({"events", "event"} & include_set)
    include_quotes = bool({"quotes", "quote"} & include_set)

    client = session.get(models.Account, customer_code)
    if client is None or not account_in_scope(user, client):
        raise CrmServiceError("Client not found.", status_code=404)

    return cast(
        dict[str, Any],
        _dump_accounts(
            client,
            many=False,
            include_policies=include_policies,
            include_quotes=include_quotes,
            include_events=include_events,
            include_edit_fields=True,
        ),
    )


def generate_unique_customer_code() -> str:
    return str(models.Account.generate_customer_code())


def create_account(
    session: Session,
    *,
    actor: models.User,
    raw_payload: dict[str, Any],
) -> dict[str, Any]:
    from app.schemas.crm_internal import dump_account, validate_account_create
    from app.services import member_service
    from app.services.account_service import assign_creation_ownership

    data = validate_account_create(raw_payload)

    member_commands = data.pop("members", [])
    customer_code = data.get("customer_code")
    if session.get(models.Account, customer_code) is not None:
        raise CrmServiceError(
            "Account already exists. Choose a different customer code.",
            status_code=409,
        )

    client = _AccountModel(**data)
    try:
        assign_creation_ownership(client, actor)
    except DomainValidationError:
        session.rollback()
        raise

    try:
        session.add(client)
        session.flush()
        create_audit_log(
            db,
            operation="create",
            entity_type="account",
            entity_id=client.customer_code,
            changes={
                "ownership": {
                    "branch_id": client.branch_id,
                    "brokerage_id": client.brokerage_id,
                    "writing_user_id": client.writing_user_id,
                }
            },
        )
        from app.services.crm.member_crm_service import _member_accessible

        for index, member_command in enumerate(member_commands):
            raw_mid = member_command.get("member_id") if isinstance(member_command, dict) else None
            if isinstance(raw_mid, int) and not isinstance(raw_mid, bool):
                existing_member = session.get(models.AccountMember, raw_mid)
                if existing_member is None or not _member_accessible(actor, existing_member, session=session):
                    session.rollback()
                    raise CrmServiceError(
                        "The Account and its initial Members were not saved.",
                        status_code=404,
                        error="Not found",
                        details={"members": {index: ["Member not found."]}},
                    )
            _member, link = member_service.create_link(
                client.customer_code, member_command, client.version
            )
            if link is None:
                session.rollback()
                raise CrmServiceError(
                    "The Account and its initial Members were not saved.",
                    status_code=422,
                    error="Validation failed",
                    details={"members": {index: ["This Member is already linked to the new Account."]}},
                )
            session.flush()
        session.commit()
    except DomainValidationError as exc:
        session.rollback()
        raise CrmServiceError(
            "The Account and its initial Members were not saved.",
            status_code=422,
            error="Validation failed",
            details=exc.details,
        ) from exc
    except IntegrityError as exc:
        session.rollback()
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        if constraint == "account_pkey":
            raise CrmServiceError(
                "Account already exists. Choose a different customer code.",
                status_code=409,
            ) from exc
        raise

    DocumentService.ensure_account_directories(client.customer_code, client.name)
    logger.info("crm.account.created", customer_code=client.customer_code, actor_id=actor.id)
    return dump_account(client)


def update_account(
    session: Session,
    *,
    actor: models.User,
    customer_code: str,
    request_data: dict[str, Any],
) -> dict[str, Any]:
    from app.schemas.crm_internal import dump_account, validate_account_update
    from app.services.account_service import validated_ownership_update
    from app.services.member_service import (
        account_source_member,
        lock_context,
        sync_account,
        validate_account_edit,
    )

    existing_client = session.get(models.Account, customer_code)
    if existing_client is None or not account_in_scope(actor, existing_client):
        raise CrmServiceError("Client not found.", status_code=404)

    if not request_data:
        raise CrmServiceError("No data provided", status_code=400)

    from app.services.auth.permissions import user_has_permission

    try:
        expected_version = required_version(request_data)
        data = validate_account_update(
            {key: value for key, value in request_data.items() if key != "version"}
        )
        lock_context(account_codes=[customer_code])
        check_version(existing_client, expected_version)
        if (
            "active" in data
            and data["active"] is not None
            and data["active"] != existing_client.active
            and not user_has_permission(actor, "clients.delete")
        ):
            raise CrmServiceError(
                "Permission 'clients.delete' required to change account active status.",
                status_code=403,
                error="Forbidden",
            )
        validate_account_edit(existing_client, data)
        ownership = validated_ownership_update(existing_client, data, actor)
        data.update(ownership)
        ownership_changes = {
            key: {"old": getattr(existing_client, key), "new": value}
            for key, value in ownership.items()
            if getattr(existing_client, key) != value
        }
    except DomainValidationError:
        session.rollback()
        raise

    old_name = existing_client.name
    changes: dict[str, Any] = {}
    for field in (
        "customer_type",
        "name",
        "contact",
        "phones",
        "emails",
        "address1",
        "address2",
        "city",
        "province",
        "postal_code",
        "notes",
        "active",
        "lifecycle_status",
        "source",
        "do_not_solicit",
        "follow_up_date",
        "estimated_annual_premium",
    ):
        if field in data:
            old_value = getattr(existing_client, field)
            new_value = data[field]
            if field in ("phones", "emails") or old_value != new_value:
                changes[field] = {"old": old_value, "new": new_value}

    if ownership_changes:
        create_audit_log(
            db,
            operation="update",
            entity_type="account",
            entity_id=customer_code,
            changes=ownership_changes,
            note="Account ownership assignment.",
        )

    try:
        with session.no_autoflush:
            had_address_source = (
                account_source_member(existing_client) is not None
                if "customer_type" in data
                else False
            )
            for field, value in data.items():
                setattr(existing_client, field, value)
            if "customer_type" in data:
                sync_account(existing_client, clear_missing_address=had_address_source)
        if changes:
            create_audit_log(
                db,
                operation="update",
                entity_type="client",
                entity_id=customer_code,
                changes=changes,
                note=f"Updated {len(changes)} field(s)",
            )
        session.commit()
    except DomainValidationError:
        session.rollback()
        raise

    # Rename/merge client document directory on disk if name changed and sync DB paths
    new_name = existing_client.name
    if "name" in changes and old_name != new_name:
        updated_docs = DocumentService.rename_client_directory(
            customer_code,
            customer_code,
            old_client_name=old_name,
            new_client_name=new_name,
            session=session,
        )
        DocumentService.ensure_account_directories(customer_code, new_name)
        if updated_docs:
            session.commit()

    logger.info("crm.account.updated", customer_code=customer_code, actor_id=actor.id)
    return dump_account(existing_client)


def deactivate_account(
    session: Session,
    *,
    actor: models.User,
    customer_code: str,
    body: dict[str, Any],
) -> None:
    from app.services.member_service import lock_context

    client = session.get(models.Account, customer_code)
    if client is None or not account_in_scope(actor, client):
        raise CrmServiceError("Client not found.", status_code=404)

    expected_version = required_version(body)

    lock_context(account_codes=[customer_code])
    check_version(client, expected_version)

    create_audit_log(
        db,
        operation="deactivate",
        entity_type="client",
        entity_id=customer_code,
        note=f"Deactivated client: {client.name}",
    )
    client.active = False
    session.commit()
    logger.info("crm.account.deactivated", customer_code=customer_code, actor_id=actor.id)


def update_policy_rewrite_enrollment(
    session: Session,
    *,
    actor: models.User,
    customer_code: str,
    enabled: bool,
    version: int,
) -> dict[str, Any]:
    from app.services.policy.rewrite_rollout import (
        is_policy_rewrite_available,
        is_policy_rewrite_globally_enabled,
    )

    account = session.execute(
        sa.select(models.Account)
        .where(models.Account.customer_code == customer_code)
        .with_for_update()
    ).scalar_one_or_none()
    if account is None:
        raise CrmServiceError("Client not found.", status_code=404)

    check_version(account, version)
    old_value = account.policy_rewrite_enabled
    if enabled and not old_value and not is_policy_rewrite_globally_enabled(lock=True):
        session.rollback()
        raise CrmServiceError(
            "The global pilot switch must be enabled before enrolling accounts.",
            status_code=409,
            error="Policy rewrite pilot is disabled",
        )

    if old_value != enabled:
        account.policy_rewrite_enabled = enabled
        create_audit_log(
            db,
            operation="update",
            entity_type="account",
            entity_id=account.customer_code,
            changes={"policy_rewrite_enabled": {"old": old_value, "new": enabled}},
            note="Policy rewrite pilot enrollment changed.",
        )
        session.commit()
    else:
        session.rollback()

    logger.info(
        "crm.account.policy_rewrite_enrollment_updated",
        customer_code=customer_code,
        enabled=enabled,
        actor_id=actor.id,
    )
    return {
        "policy_rewrite_enabled": bool(account.policy_rewrite_enabled),
        "policy_rewrite_available": bool(is_policy_rewrite_available(account)),
        "policy_rewrite_global_enabled": bool(is_policy_rewrite_globally_enabled()),
        "version": int(account.version),
    }


def merge_or_preview_accounts(
    session: Session,
    *,
    actor: models.User,
    customer_code: str,
    other_code: str,
    dry_run: bool,
    preview_token: str | None,
    target_version: int | None,
    source_version: int | None,
) -> dict[str, Any]:
    from app.services.merge_service import (
        MergePreviewChanged,
        account_merge_plan,
        merge_accounts,
    )

    if customer_code == other_code:
        raise CrmServiceError("Cannot merge an Account with itself.", status_code=400)

    accounts = (
        session.execute(
            sa.select(models.Account)
            .where(models.Account.customer_code.in_([customer_code, other_code]))
            .order_by(models.Account.customer_code)
            .execution_options(populate_existing=True)
            .with_for_update()
        )
        .scalars()
        .all()
    )
    by_code = {row.customer_code: row for row in accounts}
    if len(by_code) != 2 or not all(account_in_scope(actor, row) for row in accounts):
        session.rollback()
        raise CrmServiceError("Client not found.", status_code=404)

    target, source = by_code[customer_code], by_code[other_code]
    if target.brokerage_id != source.brokerage_id:
        session.rollback()
        raise CrmServiceError(
            "Cannot merge accounts from different brokerages.",
            status_code=400,
        )
    if bool(target.is_test_data) != bool(source.is_test_data):
        session.rollback()
        raise CrmServiceError(
            "Cannot merge a test account with a production account.",
            status_code=400,
        )
    plan = account_merge_plan(target, source, lock=True)
    if dry_run:
        return {"dry_run": True, "preview": plan[0]}

    if target_version is None:
        raise DomainValidationError(
            {"target_version": ["target_version is required to execute merge."]}
        )
    if source_version is None:
        raise DomainValidationError(
            {"source_version": ["source_version is required to execute merge."]}
        )

    check_version(target, target_version)
    check_version(source, source_version)

    try:
        preview = merge_accounts(target, source, plan, preview_token)
    except MergePreviewChanged as exc:
        session.rollback()
        raise CrmServiceError(
            str(exc), status_code=400, error="Merge preview changed"
        ) from exc
    except DomainValidationError:
        session.rollback()
        raise

    session.commit()
    logger.info(
        "crm.account.merged",
        target_code=customer_code,
        source_code=other_code,
        actor_id=actor.id,
    )
    return {
        "status": "merged",
        "message": f"Merged client {other_code} into {customer_code}",
        "details": preview,
    }


def change_account_customer_code(
    session: Session,
    *,
    actor: models.User,
    old_customer_code: str,
    new_customer_code: str,
    version: int,
) -> dict[str, Any]:
    """Atomically change an Account's 6-digit primary key and re-point ALL child FK tables."""
    from app.services.merge_service import ACCOUNT_REFERENCES

    if old_customer_code == new_customer_code:
        raise CrmServiceError(
            "New customer code must be different from the old one", status_code=400
        )

    client = session.execute(
        sa.select(models.Account)
        .where(models.Account.customer_code == old_customer_code)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if client is None:
        raise CrmServiceError("Client not found.", status_code=404)

    check_version(client, version)

    if session.get(models.Account, new_customer_code) is not None:
        raise CrmServiceError(
            f"Customer code {new_customer_code} already exists", status_code=409
        )

    # Copy all column attributes directly (safer & cleaner than Marshmallow dump/load)
    col_values: dict[str, Any] = {}
    account_mapper = sa.inspect(models.Account)
    assert account_mapper is not None
    for attr in account_mapper.column_attrs:
        col_values[attr.key] = getattr(client, attr.key)
    col_values["customer_code"] = new_customer_code
    col_values["updated_at"] = _today_utc()
    col_values["_version"] = int(client._version or 1) + 1
    if col_values.get("phones") is None:
        col_values["phones"] = []
    if col_values.get("emails") is None:
        col_values["emails"] = []

    client_name = client.name
    new_client = _AccountModel(**col_values)
    session.add(new_client)
    session.flush()

    # Re-point ALL child tables referencing account.customer_code (including rewrite quotes & referrals!)
    affected_records: dict[str, int] = {
        "policies": 0,
        "documents": 0,
        "client_documents": 0,
        "policy_events": 0,
        "activities": 0,
        "rewrite_quotes": 0,
    }
    label_map = {
        "policies": "policies",
        "documents": "documents",
        "legacy_documents": "client_documents",
        "events": "policy_events",
        "activities": "activities",
        "rewrite_quotes": "rewrite_quotes",
    }

    for model_cls, col_name, label in ACCOUNT_REFERENCES:
        col = getattr(model_cls, col_name)
        res = session.execute(
            sa.update(model_cls).where(col == old_customer_code).values({col_name: new_customer_code})
        )
        updated_count = int(getattr(res, "rowcount", 0) or 0)
        key = label_map.get(label, label)
        affected_records[key] = affected_records.get(key, 0) + updated_count

    for link_model, link_col, key in (
        (models.AccountMemberLink, "customer_code", "member_links"),
        (models.GoogleContactClient, "customer_code", "google_links"),
    ):
        col = getattr(link_model, link_col)
        res = session.execute(
            sa.update(link_model)
            .where(col == old_customer_code)
            .values({link_col: new_customer_code})
        )
        affected_records[key] = int(getattr(res, "rowcount", 0) or 0)

    session.flush()
    session.expunge(client)
    session.execute(
        sa.delete(models.Account).where(models.Account.customer_code == old_customer_code)
    )

    create_audit_log(
        db,
        operation="customer_code_change",
        entity_type="client",
        entity_id=new_customer_code,
        changes={
            "old_customer_code": old_customer_code,
            "new_customer_code": new_customer_code,
            "affected_records": affected_records,
        },
        note=f"Changed customer code from {old_customer_code} to {new_customer_code}",
    )
    session.commit()

    # Perform filesystem rename only after DB commit succeeds so rollback cannot orphan disk paths.
    dirs_renamed = DocumentService.rename_client_directory(
        old_customer_code, new_customer_code, client_name=client_name, session=session
    )
    affected_records["directories_renamed"] = int(dirs_renamed or 0)
    if dirs_renamed:
        session.commit()
    DocumentService.ensure_account_directories(new_customer_code, client_name)

    logger.info(
        "crm.account.customer_code_changed",
        old_code=old_customer_code,
        new_code=new_customer_code,
        actor_id=actor.id,
    )
    return {
        "message": "Customer code changed successfully",
        "old_code": old_customer_code,
        "new_code": new_customer_code,
        "affected_records": affected_records,
    }
