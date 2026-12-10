"""Merge planning and mutation; callers own the transaction boundary."""

import hashlib
import json
from copy import deepcopy

import sqlalchemy as sa
from sqlalchemy.orm.attributes import flag_modified

import models
from app.extensions import db
from app.utils.core.audit import create_audit_log, log_merge
from app.utils.core.settings_service import app_now
from app.validation import DomainValidationError as ValidationError


class MergePreviewChanged(ValueError):
    pass


# Include denormalized references without FKs as well as every Account FK.
ACCOUNT_REFERENCES = (
    (models.ClientActivity, "client_customer_code", "activities"),
    (models.Document, "client_customer_code", "documents"),
    (models.EmailLog, "customer_code", "email_logs"),
    (models.Referral, "referrer_customer_code", "referrals_given"),
    (models.Referral, "converted_customer_code", "referrals_converted"),
    (models.PolicyRewriteQuote, "client_customer_code", "rewrite_quotes"),
    (models.PolicyRewriteCertificate, "client_customer_code", "certificates"),
    (models.GoogleContact, "matched_client_id", "google_matches"),
    (models.GoogleContact, "best_candidate_id", "google_candidates"),
)
CONTACT_FIELDS = ("phones", "emails", "addresses")
_MEMBER_TYPE_RANK = {"contact": 0, "insured": 1, "entity": 2}


def _is_member_id(value, target_id: int) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value == target_id


def _quote_member_roles(quote, member_id: int) -> tuple[bool, bool]:
    raw_named = quote.named_insureds if isinstance(quote.named_insureds, list) else []
    is_insured = any(
        _is_member_id(entry, member_id)
        or (isinstance(entry, dict) and _is_member_id(entry.get("member_id"), member_id))
        for entry in raw_named
    )
    contract = quote.contract_data if isinstance(quote.contract_data, dict) else {}
    drivers = contract.get("drivers") if isinstance(contract.get("drivers"), list) else []
    is_driver = any(
        isinstance(drv, dict) and _is_member_id(drv.get("member_id"), member_id)
        for drv in drivers
    )
    return is_insured, is_driver


def _rewrite_quotes_referencing_members(member_ids: list[int], *, lock: bool = False):
    if not member_ids:
        return []
    predicates = []
    for mid in member_ids:
        token = str(mid)
        predicates.append(sa.cast(models.PolicyRewriteQuote.named_insureds, sa.Text).contains(token))
        predicates.append(sa.cast(models.PolicyRewriteQuote.contract_data, sa.Text).contains(token))
    stmt = (
        sa.select(models.PolicyRewriteQuote)
        .where(sa.or_(*predicates))
        .order_by(models.PolicyRewriteQuote.id)
    )
    if lock:
        stmt = stmt.with_for_update().execution_options(populate_existing=True)
    candidates = db.session.execute(stmt).scalars().all()
    matched = []
    for quote in candidates:
        if any(any(_quote_member_roles(quote, mid)) for mid in member_ids):
            matched.append(quote)
    return matched


def snapshot(row):
    return {
        attr.key: deepcopy(getattr(row, attr.key))
        for attr in sa.inspect(type(row)).column_attrs
    }


def _json_value(value):
    # Dates, datetimes and Decimal values are represented losslessly in the audit.
    return json.loads(json.dumps(value, default=str))


def _token(value):
    raw = json.dumps(_json_value(value), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _check_token(provided, expected):
    if not provided:
        raise MergePreviewChanged("Preview token is required. Load the merge preview before executing.")
    if provided != expected:
        raise MergePreviewChanged("Merge data changed. Reload the preview and review it again.")


def _rows(model, column, values, lock=False):
    stmt = sa.select(model).where(getattr(model, column).in_(values)).order_by(model.id)
    if lock:
        stmt = stmt.with_for_update().execution_options(populate_existing=True)
    return db.session.execute(stmt).scalars().all()


def account_merge_plan(target, source, lock=False):
    codes = [target.customer_code, source.customer_code]
    references = {
        label: _rows(model, column, codes, lock)
        for model, column, label in ACCOUNT_REFERENCES
    }
    links = _rows(models.AccountMemberLink, "customer_code", codes, lock)
    google_links = _rows(models.GoogleContactClient, "customer_code", codes, lock)
    originals = {
        "target": snapshot(target), "source": snapshot(source),
        "references": {label: [snapshot(row) for row in rows] for label, rows in references.items()},
        "member_links": [snapshot(row) for row in links],
        "google_links": [snapshot(row) for row in google_links],
    }
    source_links = [row for row in links if row.customer_code == source.customer_code]
    target_active = {
        row.member_id for row in links
        if row.customer_code == target.customer_code and row.end_date is None
    }
    primary_types = {
        row.member_type for row in links
        if row.customer_code == target.customer_code and row.end_date is None and row.is_primary
    }
    end_ids, demote_ids = [], []
    for row in source_links:
        if row.end_date is not None:
            continue
        if row.member_id in target_active:
            end_ids.append(row.id)
        elif row.is_primary:
            if row.member_type in primary_types:
                demote_ids.append(row.id)
            else:
                primary_types.add(row.member_type)
    target_google = {
        row.google_contact_id for row in google_links if row.customer_code == target.customer_code
    }
    coalesce_ids = [
        row.id for row in google_links
        if row.customer_code == source.customer_code and row.google_contact_id in target_google
    ]
    moved = {
        label: [row.id for row in references[label] if getattr(row, column) == source.customer_code]
        for _, column, label in ACCOUNT_REFERENCES
    }
    preview = {
        "target_customer_code": target.customer_code, "target_name": target.name,
        "other_customer_code": source.customer_code, "other_name": source.name,
        "target_version": target.version, "source_version": source.version,
        "preview_token": _token(originals),
        "records": [
            {"kind": label, "count": len(ids), "ids_sample": ids[:20]}
            for label, ids in moved.items()
        ],
        "member_links_count": len(source_links),
        "member_links_moved_count": len(source_links) - len(end_ids),
        "member_links_duplicate_count": len(end_ids),
        "member_links_ended_ids": end_ids,
        "member_links_demoted_ids": demote_ids,
        "google_links_count": sum(row.customer_code == source.customer_code for row in google_links),
        "google_links_coalesced_ids": coalesce_ids,
    }
    for label, singular, sample_limit in (
        ("policies", "policy", 20), ("events", "event", 50), ("activities", "activity", 20),
    ):
        ids_list = moved.get(label, [])
        preview[f"{label}_count"] = len(ids_list)
        preview[f"{singular}_ids_sample"] = ids_list[:sample_limit]
    return preview, originals, references, links, google_links, moved


def merge_accounts(target, source, plan, preview_token=None, *, folder_changes=None):
    preview, originals, references, links, google_links, moved = plan
    _check_token(preview_token, preview["preview_token"])
    for row in links:
        if row.customer_code != source.customer_code:
            continue
        if row.id in preview["member_links_ended_ids"]:
            row.end_date = app_now().date()
        if row.id in preview["member_links_demoted_ids"]:
            row.is_primary = False
        row.client = target
    for row in google_links:
        if row.customer_code != source.customer_code:
            continue
        if row.id in preview["google_links_coalesced_ids"]:
            db.session.delete(row)
        else:
            row.customer_code = target.customer_code
    # Flush relationship changes before bulk transfers and source deletion.
    db.session.flush()
    for model, column, label in ACCOUNT_REFERENCES:
        if moved[label]:
            db.session.execute(
                sa.update(model).where(model.id.in_(moved[label])).values({column: target.customer_code}),
            )
    db.session.flush()
    # Expire source backrefs so ORM deletion cannot null children already moved in SQL.
    db.session.expire(source)
    db.session.delete(source)
    from app.services.member_service import sync_account
    if not sync_account(target, folder_changes=folder_changes):
        target._version = (target._version or 1) + 1
    log_merge(
        db, target.customer_code, originals["source"]["customer_code"],
        affected_records=_json_value({
            **moved, "before": originals, "preview": preview,
        }),
        note="Account merge; independent survivor fields and policy assignments retained; Member projections refreshed; document paths unchanged.",
    )
    db.session.flush()
    return preview


def contact_merge_plan(survivor, duplicate):
    from app.schemas.crm_internal import validate_member_contact_field

    result = []
    for field in CONTACT_FIELDS:
        entries = []
        for member in (survivor, duplicate):
            values = getattr(member, field)
            if values is None:
                values = []
            try:
                values = validate_member_contact_field(field, values)
            except ValidationError as error:
                raise ValidationError(
                    f"Member {member.id} has invalid {field}; correct its contact data before merging.",
                    field_name=field,
                ) from error
            for value in values:
                if "is_primary" in value and not isinstance(value["is_primary"], bool):
                    raise ValidationError(
                        f"Member {member.id} has a non-boolean primary marker in {field}.",
                        field_name=field,
                    )
                if value not in entries:
                    entries.append(deepcopy(value))
        primary_indices = [
            index for index, value in enumerate(entries)
            if value.get("is_primary", value.get("type") == "primary") is True
        ]
        result.append({
            "field": field, "entries": entries, "primary_indices": primary_indices,
            "requires_primary_choice": len(primary_indices) > 1,
        })
    return result


def lock_member_merge_accounts(member_ids):
    # Account merges take Account locks first; use the same order to avoid a
    # cycle between Account deletion and Member link reassignment.
    codes = sa.select(models.AccountMemberLink.customer_code).where(
        models.AccountMemberLink.member_id.in_(member_ids),
    )
    accounts = db.session.execute(
        sa.select(models.Account)
        .where(models.Account.customer_code.in_(codes))
        .order_by(models.Account.customer_code)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalars().all()
    return {account.customer_code for account in accounts}


def member_merge_plan(survivor, duplicate, lock=False):
    ids = [survivor.id, duplicate.id]
    preferred_contact_ids = [
        value for value in (survivor.google_contact_id, duplicate.google_contact_id) if value is not None
    ]
    google_stmt = sa.select(models.GoogleContact).where(
        sa.or_(
            models.GoogleContact.matched_member_id.in_(ids),
            models.GoogleContact.id.in_(preferred_contact_ids),
        )
    ).order_by(models.GoogleContact.id)
    if lock:
        google_stmt = google_stmt.with_for_update().execution_options(populate_existing=True)
    rewrite_quotes = _rewrite_quotes_referencing_members(ids, lock=lock)
    dup_insured_count = 0
    dup_driver_count = 0
    role_collisions = []
    for quote in rewrite_quotes:
        dup_ins, dup_drv = _quote_member_roles(quote, duplicate.id)
        surv_ins, surv_drv = _quote_member_roles(quote, survivor.id)
        if dup_ins:
            dup_insured_count += 1
        if dup_drv:
            dup_driver_count += 1
        if (dup_ins and surv_ins) or (dup_drv and surv_drv):
            role_collisions.append(
                {
                    "policy_id": quote.id,
                    "policy_number": quote.policy_number,
                    "customer_code": quote.client_customer_code,
                    "both_insured": bool(dup_ins and surv_ins),
                    "both_driver": bool(dup_drv and surv_drv),
                }
            )
    references = {
        "account_links": _rows(models.AccountMemberLink, "member_id", ids, lock),
        "google_contacts": db.session.execute(google_stmt).scalars().all(),
        "rewrite_quotes": rewrite_quotes,
    }
    originals = {
        "survivor": snapshot(survivor), "duplicate": snapshot(duplicate),
        **{label: [snapshot(row) for row in rows] for label, rows in references.items()},
    }
    return {
        "contact_merge": contact_merge_plan(survivor, duplicate),
        "preview_token": _token(originals),
        "duplicate_policy_insured_count": dup_insured_count,
        "duplicate_policy_driver_count": dup_driver_count,
        "role_collisions": role_collisions,
    }, originals, references


def _repoint_quote_member_id(quote, duplicate_id: int, survivor_id: int) -> bool:
    """Re-point duplicate_id -> survivor_id in named_insureds and contract_data['drivers']."""
    changed = False
    raw_named = quote.named_insureds
    if isinstance(raw_named, list):
        new_named = []
        seen_ids: set[int] = set()
        for entry in raw_named:
            if _is_member_id(entry, duplicate_id):
                changed = True
                if survivor_id not in seen_ids:
                    new_named.append(survivor_id)
                    seen_ids.add(survivor_id)
            elif isinstance(entry, dict) and _is_member_id(entry.get("member_id"), duplicate_id):
                changed = True
                if survivor_id not in seen_ids:
                    updated_entry = deepcopy(entry)
                    updated_entry["member_id"] = survivor_id
                    new_named.append(updated_entry)
                    seen_ids.add(survivor_id)
            else:
                eid = (
                    entry
                    if isinstance(entry, int) and not isinstance(entry, bool)
                    else (
                        entry.get("member_id")
                        if isinstance(entry, dict)
                        and isinstance(entry.get("member_id"), int)
                        and not isinstance(entry.get("member_id"), bool)
                        else None
                    )
                )
                if eid is not None:
                    if eid in seen_ids:
                        changed = True
                        continue
                    seen_ids.add(eid)
                new_named.append(entry)
        if changed:
            quote.named_insureds = new_named
            flag_modified(quote, "named_insureds")

    contract = quote.contract_data
    if isinstance(contract, dict) and isinstance(contract.get("drivers"), list):
        drivers_changed = False
        new_drivers = []
        survivor_present = any(
            isinstance(d, dict) and _is_member_id(d.get("member_id"), survivor_id)
            for d in contract["drivers"]
        )
        for drv in contract["drivers"]:
            if isinstance(drv, dict) and _is_member_id(drv.get("member_id"), duplicate_id):
                drivers_changed = True
                if survivor_present:
                    # Survivor already listed as driver on this policy; drop duplicate entry.
                    continue
                updated_drv = deepcopy(drv)
                updated_drv["member_id"] = survivor_id
                new_drivers.append(updated_drv)
                survivor_present = True
            else:
                new_drivers.append(drv)
        if drivers_changed:
            updated_contract = deepcopy(contract)
            updated_contract["drivers"] = new_drivers
            quote.contract_data = updated_contract
            flag_modified(quote, "contract_data")
            changed = True
    return changed


def merge_members(
    survivor, duplicate, plan, overrides, primary_choices, preview_token=None, *, folder_changes=None,
):
    preview, originals, references = plan
    _check_token(preview_token, preview["preview_token"])
    for row in references["google_contacts"]:
        if row.matched_member_id not in (None, survivor.id, duplicate.id):
            raise ValidationError(
                f"Google Contact {row.id} is matched to another Member. Resolve that link before merging.",
                field_name="google_contact_id",
            )
    if primary_choices and preview_token is None:
        raise ValidationError("Reload the preview before selecting primary contacts.", field_name="preview_token")
    contacts = {}
    for group in preview["contact_merge"]:
        field, entries = group["field"], deepcopy(group["entries"])
        choice = primary_choices.get(field)
        if group["requires_primary_choice"] and choice is None:
            raise ValidationError("Select the primary contact before merging.", field_name=field)
        if choice is not None:
            if choice >= len(entries):
                raise ValidationError("Selected primary entry is not in this preview.", field_name=field)
            for index, entry in enumerate(entries):
                entry["is_primary"] = index == choice
                if index != choice and entry.get("type") == "primary":
                    entry["type"] = "other"
        selected = choice if choice is not None else next(iter(group["primary_indices"]), None)
        if field != "addresses" and selected is not None:
            # Existing Member list consumers display the first phone/email.
            entries.insert(0, entries.pop(selected))
        contacts[field] = entries
    for field, value in {**overrides, **contacts}.items():
        setattr(survivor, field, value)
    links = references["account_links"]
    survivor_active_by_code = {
        row.customer_code: row
        for row in links
        if row.member_id == survivor.id and row.end_date is None
    }
    affected_codes = set()
    today_local = app_now().date()
    for row in links:
        if row.member_id != duplicate.id:
            continue
        if row.end_date is None and row.customer_code in survivor_active_by_code:
            surv_link = survivor_active_by_code[row.customer_code]
            dup_rank = _MEMBER_TYPE_RANK.get(row.member_type or "contact", 0)
            surv_rank = _MEMBER_TYPE_RANK.get(surv_link.member_type or "contact", 0)
            if dup_rank > surv_rank:
                surv_link.member_type = row.member_type
            if row.is_primary and not surv_link.is_primary:
                surv_link.is_primary = True
            if not surv_link.relationship and row.relationship:
                surv_link.relationship = row.relationship
            row.is_primary = False
            row.end_date = today_local
            affected_codes.add(row.customer_code)
        row.member = survivor
        if row.end_date is None:
            affected_codes.add(row.customer_code)
    # Profile changes can also affect accounts linked only to the survivor.
    affected_codes.update(row.customer_code for row in links if row.end_date is None)
    repointed_quote_ids = []
    for quote in references.get("rewrite_quotes", ()):
        if _repoint_quote_member_id(quote, duplicate.id, survivor.id):
            repointed_quote_ids.append(quote.id)
    for row in references["google_contacts"]:
        if row.matched_member_id != survivor.id:
            row.matched_member = survivor
    if survivor.google_contact_id is None:
        survivor.google_contact_id = duplicate.google_contact_id
    duplicate.google_contact_id = None
    db.session.flush()
    from app.services.member_service import sync_account

    for account in db.session.execute(
        sa.select(models.Account)
        .where(models.Account.customer_code.in_(affected_codes))
        .order_by(models.Account.customer_code)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalars().all():
        sync_account(account, folder_changes=folder_changes)
    db.session.delete(duplicate)
    create_audit_log(
        db, "merge", "member", survivor.id,
        changes=_json_value({
            **originals, "after": snapshot(survivor), "primary_choices": primary_choices,
            "affected_account_codes": sorted(affected_codes),
            "repointed_quote_ids": repointed_quote_ids,
        }),
        note="Member merge; distinct contacts retained; policy references repointed; original identities and link/role metadata recorded.",
    )
    db.session.flush()
