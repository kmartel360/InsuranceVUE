"""Typed service layer for Accounts CRUD, Search, Merge, Customer Code Change, Enrollment & Financials.

Replaces the legacy Flask ``app/api/account.py`` handlers while fixing:
- Missing ``account_in_scope`` check on ``GET /api/accounts/{customer_code}/financials``
- Incomplete child FK re-pointing on ``POST /api/accounts/{old_code}/change-code``
  (now updates ALL tables in ``merge_service.ACCOUNT_REFERENCES`` + ``AccountMemberLink`` + ``GoogleContactClient``)
- Legacy-only policy search in ``GET /api/accounts/search`` (now matches ``PolicyRewriteQuote`` AND legacy ``PolicyTerm``)
- ``filter[active_eq]=false`` bug where default ``active == True`` was still appended
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta
from math import ceil
from typing import Any, cast

import sqlalchemy as sa
from marshmallow import ValidationError as MarshmallowValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

import models
from app.extensions import db
from app.observability import get_logger
from app.services.auth.rbac import account_in_scope, apply_account_visibility
from app.services.crm.additional_interest_service import CrmServiceError
from app.services.crm.query_filters import apply_query_filters
from app.utils.core.audit import create_audit_log
from app.utils.core.optimistic_locking import check_version, required_version
from app.utils.document_service import DocumentService
from app.utils.query_optimization import load_commercial_coverage_flags, optimize_client_query
from app.validation import DomainValidationError

logger = get_logger(__name__)

_AccountModel: Any = models.Account
_QuoteModel: Any = models.PolicyRewriteQuote
_PolicyTxModel: Any = models.PolicyTransaction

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
    return datetime.now(UTC).date()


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
        "prospect_stage",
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
                "converted_from_prospect_id",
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
    from app.api.schemas import AccountSchema

    fields = _account_fields_to_include(
        include_policies=include_policies,
        include_quotes=include_quotes,
        include_edit_fields=include_edit_fields,
    )
    schema = AccountSchema(many=many, only=fields, include_events=include_events)
    return schema.dump(accounts)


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

    query: Any = apply_account_visibility(models.Account.query, user)
    if include_policies:
        query = optimize_client_query(
            query, include_policies=True, include_events=include_events
        )

    # Apply standard filter[field_op]=value query filters
    for key, value in query_params.items():
        if key == "filter[active]":
            # Legacy shorthand filter[active]=true/false
            lowered = value.strip().lower()
            if lowered in ("true", "1", "yes"):
                query = query.filter(models.Account.active.is_(True))
            elif lowered in ("false", "0", "no"):
                query = query.filter(models.Account.active.is_(False))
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
            query = query.filter(models.Account.customer_code.in_(sub_stmt))

    # Default active-only unless caller explicitly filtered on active (either filter[active] or filter[active_*])
    has_active_filter = any(
        k == "filter[active]" or k.startswith("filter[active_") for k in query_params
    )
    if not has_active_filter:
        query = query.filter(models.Account.active.is_(True))

    # Custom filter: renewal_window (policies expiring in next N days)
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
            expiring_legacy = sa.select(models.PolicyTerm.client_customer_code).where(
                models.PolicyTerm.expiry_date.is_not(None),
                models.PolicyTerm.expiry_date >= today,
                models.PolicyTerm.expiry_date <= cutoff,
            )
            query = query.filter(
                sa.or_(
                    models.Account.customer_code.in_(expiring_rewrite),
                    models.Account.customer_code.in_(expiring_legacy),
                )
            )
        except (ValueError, TypeError):
            pass

    # Custom filter: total_premium_gte
    total_premium_gte = query_params.get("filter[total_premium_gte]")
    if total_premium_gte:
        try:
            min_premium = float(total_premium_gte)
            prem_subq = (
                sa.select(
                    models.PolicyTerm.client_customer_code.label("code"),
                    sa.func.sum(
                        sa.case(
                            (
                                models.PolicyTerm.latest_premium.is_not(None),
                                models.PolicyTerm.latest_premium,
                            ),
                            else_=sa.func.coalesce(models.PolicyTerm.premium, 0),
                        )
                    ).label("total_premium"),
                )
                .group_by(models.PolicyTerm.client_customer_code)
                .subquery()
            )
            query = query.join(
                prem_subq, models.Account.customer_code == prem_subq.c.code
            ).filter(prem_subq.c.total_premium >= min_premium)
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
        has_auto = sa.select(models.PolicyTerm.client_customer_code).where(
            models.PolicyTerm.line_of_business_id.in_(auto_lob_ids)
        )
        has_home = sa.select(models.PolicyTerm.client_customer_code).where(
            models.PolicyTerm.line_of_business_id.in_(home_lob_ids)
        )
        query = query.filter(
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
    query = query.order_by(sort_col.desc() if order.lower() == "desc" else sort_col.asc())

    if use_pagination:
        safe_page = max(1, page or 1)
        raw_limit = limit if limit is not None else (per_page if per_page is not None else 50)
        safe_limit = max(1, min(raw_limit, 500))
        total = int(query.count())
        items = query.offset((safe_page - 1) * safe_limit).limit(safe_limit).all()
        if include_policies:
            load_commercial_coverage_flags(
                [term for client in items for term in client.policy_terms]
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

    items = query.all()
    if include_policies:
        load_commercial_coverage_flags(
            [term for client in items for term in client.policy_terms]
        )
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
    search_term = f"%{cleaned}%"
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
        models.Account.name.ilike(search_term),
        models.Account.customer_code.ilike(search_term),
        sa.cast(models.Account.phones, sa.Text).ilike(search_term),
        sa.cast(models.Account.emails, sa.Text).ilike(search_term),
    ]
    if len(digits_only) >= 4:
        direct_predicates.append(normalized_phone.ilike(f"%{digits_only}%"))

    rewrite_policy_codes = sa.select(_QuoteModel.client_customer_code).where(
        _QuoteModel.policy_number.is_not(None),
        _QuoteModel.policy_number.ilike(search_term),
    )
    legacy_policy_codes = sa.select(models.PolicyTerm.client_customer_code).where(
        models.PolicyTerm.policy_number.is_not(None),
        models.PolicyTerm.policy_number.ilike(search_term),
    )

    stmt = apply_account_visibility(sa.select(models.Account), user).where(
        sa.or_(
            *direct_predicates,
            models.Account.customer_code.in_(rewrite_policy_codes),
            models.Account.customer_code.in_(legacy_policy_codes),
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
    # Batch-fetch matching rewrite & legacy policy numbers to avoid N+1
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

    legacy_hits = session.execute(
        sa.select(models.PolicyTerm.client_customer_code, models.PolicyTerm.policy_number).where(
            models.PolicyTerm.client_customer_code.in_(codes),
            models.PolicyTerm.policy_number.is_not(None),
            models.PolicyTerm.policy_number.ilike(search_term),
        )
    ).all()
    for code, pnum in legacy_hits:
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

    query: Any = optimize_client_query(
        models.Account.query,
        include_policies=include_policies,
        include_events=include_events,
    )
    client = query.filter_by(customer_code=customer_code).first()
    if client is None or not account_in_scope(user, client):
        raise CrmServiceError("Client not found.", status_code=404)

    if include_policies:
        load_commercial_coverage_flags(client.policy_terms)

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
    from app.api.schemas import AccountCreateSchema, AccountSchema
    from app.services import member_service
    from app.services.account_service import assign_creation_ownership

    try:
        data = cast(dict[str, Any], AccountCreateSchema().load(raw_payload))
    except MarshmallowValidationError as exc:
        raise DomainValidationError(exc.messages) from exc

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
    except MarshmallowValidationError as exc:
        session.rollback()
        raise DomainValidationError(exc.messages) from exc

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
        for index, member_command in enumerate(member_commands):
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
    except MarshmallowValidationError as exc:
        session.rollback()
        details = exc.messages if isinstance(exc.messages, dict) else {"_schema": [str(exc)]}
        raise CrmServiceError(
            "The Account and its initial Members were not saved.",
            status_code=422,
            error="Validation failed",
            details=details,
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

    logger.info("crm.account.created", customer_code=client.customer_code, actor_id=actor.id)
    return cast(dict[str, Any], AccountSchema(session=db.session).dump(client))


def update_account(
    session: Session,
    *,
    actor: models.User,
    customer_code: str,
    request_data: dict[str, Any],
) -> dict[str, Any]:
    from app.api.schemas import AccountSchema, AccountUpdateInputSchema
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

    try:
        expected_version = required_version(request_data)
        data = cast(
            dict[str, Any],
            AccountUpdateInputSchema().load(
                {key: value for key, value in request_data.items() if key != "version"},
                partial=True,
                session=session,
            ),
        )
        lock_context(account_codes=[customer_code])
        check_version(existing_client, expected_version)
        validate_account_edit(existing_client, data)
        ownership = validated_ownership_update(existing_client, data, actor)
        data.update(ownership)
        ownership_changes = {
            key: {"old": getattr(existing_client, key), "new": value}
            for key, value in ownership.items()
            if getattr(existing_client, key) != value
        }
    except MarshmallowValidationError as exc:
        session.rollback()
        raise DomainValidationError(exc.messages) from exc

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
        "active",
    ):
        if field in request_data:
            old_value = getattr(existing_client, field)
            new_value = request_data[field]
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
        session.commit()
    except MarshmallowValidationError as exc:
        session.rollback()
        raise DomainValidationError(exc.messages) from exc

    # Rename client document directory on disk if name changed
    new_name = existing_client.name
    if "name" in changes and old_name != new_name:
        client_docs_base = DocumentService._get_upload_dir()
        if client_docs_base.exists():
            old_sanitized = DocumentService.sanitize_client_name(old_name)
            new_sanitized = DocumentService.sanitize_client_name(new_name)
            old_dir_name = f"{old_sanitized}_{customer_code}"
            new_dir_name = f"{new_sanitized}_{customer_code}"
            old_dir = client_docs_base / old_dir_name
            new_dir = client_docs_base / new_dir_name
            if old_dir.exists() and not new_dir.exists():
                old_dir.rename(new_dir)
                docs = (
                    session.execute(
                        sa.select(models.Document).where(
                            models.Document.client_customer_code == customer_code
                        )
                    )
                    .scalars()
                    .all()
                )
                for doc in docs:
                    normalized = doc.file_path.replace("\\", "/")
                    if f"/{old_dir_name}/" in normalized:
                        doc.file_path = normalized.replace(
                            f"/{old_dir_name}/", f"/{new_dir_name}/", 1
                        )
                session.commit()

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

    logger.info("crm.account.updated", customer_code=customer_code, actor_id=actor.id)
    return cast(dict[str, Any], AccountSchema(session=db.session).dump(existing_client))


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

    try:
        expected_version = required_version(body)
    except MarshmallowValidationError as exc:
        raise DomainValidationError(exc.messages) from exc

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
    except MarshmallowValidationError as exc:
        session.rollback()
        raise DomainValidationError(exc.messages) from exc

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

    dirs_renamed = DocumentService.rename_client_directory(
        old_customer_code, new_customer_code, client_name=client_name
    )
    affected_records["directories_renamed"] = int(dirs_renamed or 0)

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


def get_account_financials(
    session: Session,
    *,
    user: models.User,
    customer_code: str,
) -> dict[str, Any]:
    from app.services.policy.confirmation_service import NONFINANCIAL_TYPES

    account = session.get(models.Account, customer_code)
    if account is None or not account_in_scope(user, account):
        raise CrmServiceError("Client not found.", status_code=404)

    events = (
        session.execute(
            sa.select(models.PolicyTransaction)
            .join(models.PolicyTerm, models.PolicyTransaction.policy_id == models.PolicyTerm.id)
            .where(
                models.PolicyTransaction.client_customer_code == customer_code,
                models.PolicyTransaction.deleted_at.is_(None),
                models.PolicyTerm.issued_at.is_not(None),
                models.PolicyTransaction.status.in_(("confirmed", "paid")),
                models.PolicyTransaction.transaction_type.notin_(NONFINANCIAL_TYPES),
            )
            .options(
                joinedload(cast(Any, _PolicyTxModel.line_of_business_rel)),
                joinedload(cast(Any, _PolicyTxModel.insurance_company_rel)),
                joinedload(cast(Any, _PolicyTxModel.policy)),
            )
            .order_by(models.PolicyTransaction.transaction_date.desc().nullslast())
        )
        .scalars()
        .all()
    )

    incomplete = [
        ev.id for ev in events if ev.actual_commission is None or ev.premium is None
    ]
    if incomplete:
        logging.getLogger(__name__).error(
            "Incomplete financial history for account %s: missing actual_commission or premium on transactions %s",
            customer_code,
            incomplete,
        )
        logger.error(
            "crm.account.financials_incomplete",
            customer_code=customer_code,
            transaction_ids=incomplete,
        )
        raise CrmServiceError(
            "Recorded agent commission or premium is missing for confirmed financial "
            f"transactions: {', '.join(map(str, incomplete))}. "
            "Correct the transaction history before viewing financial totals; "
            "insurer gross commission is not substituted.",
            status_code=422,
            error="Incomplete financial history",
        )

    yearly: dict[int, dict[str, Any]] = {}
    for ev in events:
        ref_date = ev.transaction_date or ev.start_date
        if ref_date is None:
            continue
        yr = ref_date.year
        if yr not in yearly:
            yearly[yr] = {
                "year": yr,
                "new_biz_commission": 0.0,
                "renewal_commission": 0.0,
                "total_commission": 0.0,
                "total_premium": 0.0,
            }
        comm = float(ev.actual_commission)
        prem = float(ev.premium)
        yearly[yr]["total_commission"] += comm
        yearly[yr]["total_premium"] += prem
        tt = (ev.transaction_type or "").upper()
        if tt == "RWL":
            yearly[yr]["renewal_commission"] += comm
        elif tt == "NBS":
            yearly[yr]["new_biz_commission"] += comm
        else:
            policy = ev.policy
            origin = (policy.term_type if policy else None) or (
                "RWL" if policy and policy.is_renewal else "NBS"
            )
            if origin == "RWL":
                yearly[yr]["renewal_commission"] += comm
            else:
                yearly[yr]["new_biz_commission"] += comm

    for yr_entry in yearly.values():
        for k in ("new_biz_commission", "renewal_commission", "total_commission", "total_premium"):
            yr_entry[k] = round(yr_entry[k], 2)

    yearly_list = sorted(yearly.values(), key=lambda x: x["year"], reverse=True)

    policy_map: dict[str, dict[str, Any]] = {}
    for ev in events:
        pnum = ev.policy_number or ""
        if pnum not in policy_map:
            policy_map[pnum] = {
                "policy_number": pnum,
                "line_of_business": (
                    ev.line_of_business_rel.name if ev.line_of_business_rel else None
                ),
                "insurance_company": (
                    ev.insurance_company_rel.name if ev.insurance_company_rel else None
                ),
                "total_premium": 0.0,
                "total_commission": 0.0,
                "first_date": None,
                "last_date": None,
            }
        entry = policy_map[pnum]
        entry["total_premium"] += float(ev.premium)
        entry["total_commission"] += float(ev.actual_commission)
        ref_str = str(ev.transaction_date or ev.start_date or "")
        if ref_str:
            if entry["first_date"] is None or ref_str < entry["first_date"]:
                entry["first_date"] = ref_str
            if entry["last_date"] is None or ref_str > entry["last_date"]:
                entry["last_date"] = ref_str

    for p_entry in policy_map.values():
        p_entry["total_premium"] = round(p_entry["total_premium"], 2)
        p_entry["total_commission"] = round(p_entry["total_commission"], 2)

    policy_list = sorted(policy_map.values(), key=lambda x: x["total_commission"], reverse=True)

    transactions = [
        {
            "id": ev.id,
            "date": str(ev.transaction_date or ev.start_date or ""),
            "policy_number": ev.policy_number,
            "type": ev.transaction_type,
            "lob": ev.line_of_business_rel.name if ev.line_of_business_rel else None,
            "insurer": ev.insurance_company_rel.name if ev.insurance_company_rel else None,
            "premium": round(float(ev.premium), 2),
            "commission": round(float(ev.actual_commission), 2),
            "statement_month": ev.statement_month,
        }
        for ev in events
    ]

    return {
        "yearly_summary": yearly_list,
        "policy_summary": policy_list,
        "transactions": transactions,
        "lifetime_commission": round(sum(t["commission"] for t in transactions), 2),
        "lifetime_premium": round(sum(t["premium"] for t in transactions), 2),
    }
