"""Merge planning and mutation; callers own the transaction boundary."""

import hashlib
import json
from copy import deepcopy
from datetime import date

import sqlalchemy as sa

import models
from app.extensions import db
from app.utils.core.audit import create_audit_log, log_merge
from app.validation import DomainValidationError as ValidationError


class MergePreviewChanged(ValueError):
    pass


# Include denormalized references without FKs as well as every Account FK.
ACCOUNT_REFERENCES = (
    (models.Policy, "client_customer_code", "policy_identities"),
    (models.PolicyTerm, "client_customer_code", "policies"),
    (models.PolicyTransaction, "client_customer_code", "events"),
    (models.ClientActivity, "client_customer_code", "activities"),
    (models.ClientDocument, "client_customer_code", "legacy_documents"),
    (models.Document, "client_customer_code", "documents"),
    (models.Referral, "referrer_customer_code", "referrals_given"),
    (models.Referral, "converted_customer_code", "referrals_converted"),
    (models.AutoPolicy, "client_customer_code", "auto_policies"),
    (models.HomePolicy, "client_customer_code", "home_policies"),
    (models.CommercialPolicyCoverage, "client_customer_code", "commercial_coverages"),
    (models.DocumentGenerationLog, "client_customer_code", "document_generation_logs"),
    (models.PolicyRewriteQuote, "client_customer_code", "rewrite_quotes"),
    (models.GoogleContact, "matched_client_id", "google_matches"),
    (models.GoogleContact, "best_candidate_id", "google_candidates"),
)
CONTACT_FIELDS = ("phones", "emails", "addresses")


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
    if provided is not None and provided != expected:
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
        preview[f"{label}_count"] = len(moved[label])
        preview[f"{singular}_ids_sample"] = moved[label][:sample_limit]
    return preview, originals, references, links, google_links, moved


def merge_accounts(target, source, plan, preview_token=None):
    preview, originals, references, links, google_links, moved = plan
    _check_token(preview_token, preview["preview_token"])
    for row in links:
        if row.customer_code != source.customer_code:
            continue
        if row.id in preview["member_links_ended_ids"]:
            row.end_date = date.today()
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
    if not sync_account(target):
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
    references = {
        "account_links": _rows(models.AccountMemberLink, "member_id", ids, lock),
        "policy_insureds": _rows(models.PolicyInsured, "member_id", ids, lock),
        "drivers": _rows(models.AutoDriver, "member_id", ids, lock),
        "google_contacts": db.session.execute(google_stmt).scalars().all(),
    }
    originals = {
        "survivor": snapshot(survivor), "duplicate": snapshot(duplicate),
        **{label: [snapshot(row) for row in rows] for label, rows in references.items()},
    }
    return {
        "contact_merge": contact_merge_plan(survivor, duplicate),
        "preview_token": _token(originals),
    }, originals, references


def merge_members(survivor, duplicate, plan, overrides, primary_choices, preview_token=None):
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
    active_codes = {
        row.customer_code for row in links if row.member_id == survivor.id and row.end_date is None
    }
    affected_codes = set()
    for row in links:
        if row.member_id != duplicate.id:
            continue
        if row.end_date is None and row.customer_code in active_codes:
            row.end_date = date.today()
        row.member = survivor
        if row.end_date is None:
            affected_codes.add(row.customer_code)
    # Profile changes can also affect accounts linked only to the survivor.
    affected_codes.update(row.customer_code for row in links if row.end_date is None)
    roles = references["policy_insureds"]
    survivor_policy_ids = {row.policy_id for row in roles if row.member_id == survivor.id}
    for row in roles:
        if row.member_id != duplicate.id:
            continue
        if row.policy_id in survivor_policy_ids:
            db.session.delete(row)
        else:
            row.member = survivor
    for row in references["drivers"]:
        if row.member_id == duplicate.id:
            row.member = survivor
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
        sync_account(account)
    db.session.delete(duplicate)
    create_audit_log(
        db, "merge", "member", survivor.id,
        changes=_json_value({
            **originals, "after": snapshot(survivor), "primary_choices": primary_choices,
            "affected_account_codes": sorted(affected_codes),
        }),
        note="Member merge; distinct contacts retained; original identities and link/role metadata recorded.",
    )
    db.session.flush()
