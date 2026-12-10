"""Member profile, Account projection and relationship interval commands."""

import json
import logging
from copy import deepcopy
from datetime import date

import sqlalchemy as sa

import models
from app.extensions import db
from app.utils.core.audit import create_audit_log
from app.utils.core.optimistic_locking import VersionMismatchError
from app.validation import DomainValidationError as ValidationError

PROFILE_FIELDS = ("company_name", "first_name", "last_name", "dob", "phones", "emails", "addresses", "notes")
LINK_FIELDS = ("member_type", "relationship", "is_primary")
ADDRESS_FIELDS = ("address1", "address2", "city", "province", "postal_code")
logger = logging.getLogger(__name__)


class AccountDirectorySyncError(RuntimeError):
    """An account change was saved, but its storage directory was not synchronized."""


class MemberLinkNotFoundError(LookupError):
    """Raised when an active account-member link does not exist."""


def lock_context(member_ids=(), account_codes=()):
    """Account merges lock Accounts before Members; use the same ordering."""
    associated = sa.select(models.AccountMemberLink.customer_code).where(
        models.AccountMemberLink.member_id.in_(member_ids),
    )
    accounts = db.session.execute(
        sa.select(models.Account)
        .where(
            sa.or_(
                models.Account.customer_code.in_(associated),
                models.Account.customer_code.in_(account_codes),
            )
        )
        .order_by(models.Account.customer_code)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalars().all()
    members = db.session.execute(
        sa.select(models.AccountMember)
        .where(models.AccountMember.id.in_(member_ids))
        .order_by(models.AccountMember.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalars().all()
    codes = {account.customer_code for account in accounts}
    observed = set(db.session.execute(associated).scalars())
    if not observed.issubset(codes):
        raise ValidationError({"member_id": ["Member links changed. Reload and retry."]})
    return accounts, members


def defining_links(account):
    return db.session.execute(
        sa.select(models.AccountMemberLink)
        .where(
            models.AccountMemberLink.customer_code == account.customer_code,
            models.AccountMemberLink.end_date.is_(None),
            models.AccountMemberLink.member_type
            == ("entity" if account.customer_type == "commercial" else "insured"),
        )
        .order_by(models.AccountMemberLink.is_primary.desc(), models.AccountMemberLink.id)
        .execution_options(populate_existing=True)
    ).scalars().all()


def address_source_link(account, links):
    return ((links[0] if links else None) if account.customer_type == "commercial" else next(
        (link for link in links if link.is_primary), None,
    ))


def account_source_member(account):
    link = address_source_link(account, defining_links(account))
    return db.session.get(models.AccountMember, link.member_id) if link is not None else None


def projection(account):
    links = defining_links(account)
    name_links = links[:1] if account.customer_type == "commercial" else links
    parts = []
    for link in name_links:
        member = db.session.get(models.AccountMember, link.member_id)
        name = ((member.company_name or "").strip() if account.customer_type == "commercial"
                else f"{member.first_name or ''} {member.last_name or ''}".strip())
        if name:
            parts.append(name)
    if name_links and not parts:
        raise ValidationError({"name": ["The Account's defining Member must have a usable name."]})
    name = " & ".join(parts) if parts else account.name
    if len(name) > 128:
        raise ValidationError({"name": ["Combined Member names exceed the Account's 128-character limit."]})
    address_link = address_source_link(account, links)
    address = None
    if address_link is not None:
        source = db.session.get(models.AccountMember, address_link.member_id)
        addresses = source.addresses if source.addresses is not None else []
        if not isinstance(addresses, list) or any(not isinstance(entry, dict) for entry in addresses):
            raise ValidationError({"addresses": ["Stored Member addresses must be a list of objects."]})
        address = next((entry for entry in addresses if entry.get("is_primary")), addresses[0] if addresses else None)
    values = {"name": name}
    for field in ADDRESS_FIELDS:
        value = address.get(field) if address is not None else None
        if value is not None and not isinstance(value, str):
            raise ValidationError({"addresses": [f"{field} must be a string or null."]})
        values[field] = value or None
    return values, bool(name_links), address_link is not None


def audit_changes(operation, kind, identity, changes):
    create_audit_log(db, operation, kind, identity, changes=json.loads(json.dumps(changes, default=str)))


def sync_account(account, clear_missing_address=False, *, folder_changes=None):
    values, _, has_address_source = projection(account)
    if not has_address_source and not clear_missing_address:
        values = {"name": values["name"]}
    changes = {field: {"old": getattr(account, field), "new": value}
               for field, value in values.items() if getattr(account, field) != value}
    if changes:
        if folder_changes is not None and "name" in changes:
            old_name = folder_changes.get(account.customer_code, (changes["name"]["old"], None))[0]
            folder_changes[account.customer_code] = (old_name, changes["name"]["new"])
        for field in changes:
            setattr(account, field, values[field])
        audit_changes("update", "account_projection", account.customer_code, changes)
    return changes


def sync_account_directories(session, folder_changes):
    """Apply committed account-name changes to their storage and document paths."""
    from app.utils.documents.document_service import DocumentService

    for customer_code, (old_name, new_name) in folder_changes.items():
        if old_name == new_name:
            continue
        try:
            account = session.execute(
                sa.select(models.Account)
                .where(models.Account.customer_code == customer_code)
                .with_for_update()
                .execution_options(populate_existing=True)
            ).scalar_one_or_none()
            if account is None or account.name != new_name:
                raise ValueError("Account name changed before folder synchronization.")
            DocumentService.rename_client_directory(
                customer_code, customer_code,
                old_client_name=old_name, new_client_name=new_name, session=session,
            )
            DocumentService.ensure_directory(
                DocumentService.build_client_directory_path(customer_code, new_name),
            )
            session.commit()
        except Exception as exc:
            session.rollback()
            logger.exception("Account folder synchronization failed for customer_code=%s", customer_code)
            raise AccountDirectorySyncError(
                f"The account change was saved, but folder synchronization failed for "
                f"{customer_code}. Contact an administrator before retrying."
            ) from exc


def touch_account(account):
    account._version = (account._version or 1) + 1


def touch_policy_term(policy):
    policy._version = (policy._version or 1) + 1


def validate_profile(payload, partial=True):
    from app.schemas.crm_internal import validate_member_profile
    return validate_member_profile(payload, partial=partial)


def update_profile(
    member_id, payload, customer_code=None, link_payload=None,
    member_version=None, account_version=None, *, folder_changes=None,
):
    from app.schemas.crm_internal import validate_member_link_update
    profile_data = validate_profile(payload)
    link_data = validate_member_link_update(link_payload or {}, partial=True)
    accounts, members = lock_context([member_id], [customer_code] if customer_code else [])
    if not members:
        raise ValidationError({"member_id": ["Member no longer exists."]})
    member = members[0]
    if profile_data and member.version != member_version:
        raise VersionMismatchError(member.version, member_version)
    if link_data and account_version is not None:
        account = next((row for row in accounts if row.customer_code == customer_code), None)
        if account is None:
            raise ValidationError({"customer_code": ["Account no longer exists."]})
        if account.version != account_version:
            raise VersionMismatchError(account.version, account_version)
    changes = {field: {"old": deepcopy(getattr(member, field)), "new": value}
               for field, value in profile_data.items() if field in PROFILE_FIELDS and getattr(member, field) != value}
    for field in changes:
        setattr(member, field, profile_data[field])
    source_before = {
        account.customer_code: address_source_link(account, defining_links(account)) is not None
        for account in accounts
    }
    link_changed = False
    if customer_code is not None:
        link = db.session.execute(
            sa.select(models.AccountMemberLink)
            .where(
                models.AccountMemberLink.customer_code == customer_code,
                models.AccountMemberLink.member_id == member_id,
                models.AccountMemberLink.end_date.is_(None),
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        ).scalars().first()
        if link is None:
            raise MemberLinkNotFoundError("Member link not found.")
        before = {field: getattr(link, field) for field in LINK_FIELDS}
        for field, value in link_data.items():
            setattr(link, field, value)
        _demote_other_primaries(link)
        link_changed = before != {field: getattr(link, field) for field in LINK_FIELDS}
        if link_changed:
            audit_changes("update", "account_member_link", link.id, {"before": before, "new": link_data})
    active_codes = set(db.session.execute(sa.select(models.AccountMemberLink.customer_code).where(
        models.AccountMemberLink.member_id == member_id, models.AccountMemberLink.end_date.is_(None),
    )).scalars())
    db.session.flush()
    for account in accounts:
        if account.customer_code in active_codes:
            projection_changes = sync_account(
                account, clear_missing_address=source_before[account.customer_code],
                folder_changes=folder_changes,
            )
            if account.customer_code == customer_code and link_changed and not projection_changes:
                touch_account(account)
    if changes:
        audit_changes("update", "member", member.id, changes)
    return member


def _demote_other_primaries(link):
    if not link.is_primary:
        return
    db.session.flush()
    others = db.session.execute(
        sa.select(models.AccountMemberLink).where(
            models.AccountMemberLink.customer_code == link.customer_code,
            models.AccountMemberLink.member_type == link.member_type,
            models.AccountMemberLink.end_date.is_(None),
            models.AccountMemberLink.id != link.id,
            models.AccountMemberLink.is_primary.is_(True),
        )
    ).scalars().all()
    for other in others:
        other.is_primary = False
        audit_changes("update", "account_member_link", other.id, {"is_primary": {"old": True, "new": False}})


def create_link(customer_code, body, account_version, *, folder_changes=None):
    from app.schemas.crm_internal import validate_member_link_creation
    link_data = validate_member_link_creation({
        field: body[field] for field in (*LINK_FIELDS, "member_id") if field in body
    })
    member_id = link_data.pop("member_id", None)
    profile = {field: body[field] for field in PROFILE_FIELDS if field in body}
    if member_id is not None and profile:
        raise ValidationError({"member_id": ["Choose an existing Member or a new profile, not both."]})
    profile_data = validate_profile(profile, partial=False) if member_id is None else {}
    accounts, members = lock_context([member_id] if member_id is not None else [], [customer_code])
    account = next((row for row in accounts if row.customer_code == customer_code), None)
    if account is None:
        raise ValidationError({"customer_code": ["Account no longer exists."]})
    if account.version != account_version:
        raise VersionMismatchError(account.version, account_version)
    if member_id is not None:
        if not members:
            raise ValidationError({"member_id": ["Member not found."]})
        member = members[0]
        if db.session.execute(
            sa.select(models.AccountMemberLink).where(
                models.AccountMemberLink.customer_code == customer_code,
                models.AccountMemberLink.member_id == member_id,
                models.AccountMemberLink.end_date.is_(None),
            )
        ).scalars().first():
            return member, None
    else:
        member = models.AccountMember(**profile_data)
        db.session.add(member)
        db.session.flush()
    link = models.AccountMemberLink(customer_code=customer_code, member_id=member.id, **link_data)
    db.session.add(link)
    db.session.flush()
    _demote_other_primaries(link)
    projection_changes = sync_account(account, folder_changes=folder_changes)
    if not projection_changes:
        touch_account(account)
    audit_changes("create", "account_member_link", link.id, {
        "member_id": member.id, "customer_code": customer_code, **link_data,
    })
    return member, link


def end_link(customer_code, member_id, account_version, *, folder_changes=None):
    accounts, _ = lock_context([member_id], [customer_code])
    account = next(account for account in accounts if account.customer_code == customer_code)
    if account.version != account_version:
        raise VersionMismatchError(account.version, account_version)
    had_address_source = address_source_link(account, defining_links(account)) is not None
    link = db.session.execute(
        sa.select(models.AccountMemberLink)
        .where(
            models.AccountMemberLink.customer_code == customer_code,
            models.AccountMemberLink.member_id == member_id,
            models.AccountMemberLink.end_date.is_(None),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalars().first()
    if link is None:
        raise MemberLinkNotFoundError("Member link not found.")
    from app.utils.core.settings_service import app_now

    link.end_date = app_now().date()
    link.is_primary = False
    db.session.flush()
    projection_changes = sync_account(
        account, clear_missing_address=had_address_source, folder_changes=folder_changes,
    )
    if not projection_changes:
        touch_account(account)
    audit_changes("update", "account_member_link", link.id, {"end_date": {"old": None, "new": link.end_date}})


def validate_account_edit(account, payload):
    _, has_name_source, has_address_source = projection(account)
    derived = ({"name"} if has_name_source else set()) | (set(ADDRESS_FIELDS) if has_address_source else set())
    errors = {field: ["This field is Member-derived. Edit the source Member instead."]
              for field in derived if field in payload and payload[field] != getattr(account, field)}
    if errors:
        raise ValidationError(errors)
