"""DEPRECATED(modernization): Superseded by FastAPI router ``app/routers/members.py``
and ``app/services/crm/member_crm_service.py`` (Track A Slice A4b).

Unregistered from ``app/api/__init__.py``; kept temporarily for reference until final Flask removal.
"""

"""
Account Members API — CRUD for account-scoped Member links.

A Member (AccountMember) is a GLOBAL identity — the same person/entity can be
linked to multiple accounts (e.g. a son who is a driver on his parents'
policy but also has his own account) via AccountMemberLink, and can
independently be an AutoDriver/PolicyInsured on any policy regardless of
which account(s) they're linked to.

An active AccountMemberLink (end_date IS NULL) is what makes a member show up
in an account's "Contacts" list — there is no separate is_contact flag.
member_type ('insured' | 'contact' | 'entity') and relationship/is_primary are
scoped PER LINK (per account), not on the global Member — the same person can
be 'insured' on their own account while being a 'contact'/dependent on a
different account.

Removing a member from an account's contacts soft-deletes the link (sets
end_date) — it never touches the global Member record or that member's
policy driver/insured roles, so history is preserved and the member can be
re-linked later (e.g. a son who moves back in, or an employee who returns).

Routes (registered under api_bp):
  GET    /members/search                     — global member search (cross-account)
  GET    /members/audit                      — admin audit: flexible link-status + missing-field filters (combinable)
  GET    /accounts/<code>/members            — list members linked (active) to this account
  POST   /accounts/<code>/members            — link an existing member (member_id) or create+link a new one
  PUT    /accounts/<code>/members/<id>       — update member profile fields and/or this account's link fields
  DELETE /accounts/<code>/members/<id>       — soft-delete the link (remove from this account's contacts)
  GET    /members/<id>                       — global member profile (standalone Members page)
  PUT    /members/<id>                       — update global Member profile fields only (no account context)
  GET    /members/<survivor_id>/merge-preview/<duplicate_id> — diff two members before merging
  POST   /members/<survivor_id>/merge        — merge a duplicate member into the survivor
  DELETE /members/<id>                       — permanently delete a global Member record

  GET    /member-relationship-types          — list all active types
  POST   /member-relationship-types          — create (admin)
  PUT    /member-relationship-types/<id>     — update (admin)
  DELETE /member-relationship-types/<id>     — delete (admin)
"""

from datetime import date
import logging
from flask import Blueprint, jsonify, request
from marshmallow import ValidationError
from werkzeug.exceptions import HTTPException
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, JSONPATH
from sqlalchemy.orm.exc import StaleDataError
from app.utils.core.optimistic_locking import (
    database_version_conflict, required_version, check_version,
    version_conflict_response, VersionMismatchError,
)
from app.extensions import db
from app.utils.document_service import DocumentService
import models
from .schemas import AccountMemberSchema, MemberMergeSchema, MemberRelationshipTypeSchema
from app.services.merge_service import (
    lock_member_merge_accounts, member_merge_plan, merge_members, MergePreviewChanged,
)
from app.services import member_service

member_bp = Blueprint('account_members', __name__)
logger = logging.getLogger(__name__)

_member_schema  = AccountMemberSchema()
_members_schema = AccountMemberSchema(many=True)
_mrt_schema     = MemberRelationshipTypeSchema()
_mrts_schema    = MemberRelationshipTypeSchema(many=True)

# Which incoming payload keys belong to the global Member profile vs. this
# account's link (role/relationship/primary status).
_PROFILE_FIELDS = ('company_name', 'first_name', 'last_name', 'dob', 'phones', 'emails', 'addresses', 'notes')
_LINK_FIELDS    = ('member_type', 'relationship', 'is_primary')


def _assert_account_in_scope(client):
    """Abort(404) if the current user may not see `client` (RBAC branch/brokerage scoping)."""
    from flask import abort
    from app.auth import get_current_user
    from .utils import account_in_scope
    if not account_in_scope(get_current_user(), client):
        abort(404)

# Scalar profile fields eligible for the merge-preview diff / override
# mechanism. Contact arrays use a lossless union and separate primary selection.
_MERGE_SCALAR_FIELDS = ('company_name', 'first_name', 'last_name', 'dob', 'notes')


# ── Helpers ──────────────────────────────────────────────────────────────────

def _active_links_with_members(customer_code: str):
    """Active links for this account joined to their Member, ordered for display."""
    return (
        db.session.query(models.AccountMemberLink, models.AccountMember)
        .join(models.AccountMember, models.AccountMemberLink.member_id == models.AccountMember.id)
        .filter(models.AccountMemberLink.customer_code == customer_code)
        .filter(models.AccountMemberLink.end_date.is_(None))
        .order_by(models.AccountMemberLink.is_primary.desc(), models.AccountMemberLink.created_at)
        .all()
    )


def _json_text_path_exists(column, path):
    return sa.func.coalesce(
        sa.func.jsonb_path_exists(
            sa.cast(column, JSONB),
            sa.cast(sa.literal(path), JSONPATH),
        ),
        sa.false(),
    )


def _google_json_text_exists(field, path):
    return sa.exists(
        sa.select(1).where(
            models.GoogleContact.id == models.AccountMember.google_contact_id,
            _json_text_path_exists(getattr(models.GoogleContact, field), path),
        )
    )


def _serialize_member(member: models.AccountMember, link: models.AccountMemberLink) -> dict:
    """Merge global Member profile fields with this account's link-scoped role
    fields. `id` stays the Member id (used by the frontend for edit/delete
    URLs); `link_id` is exposed alongside for callers that need it."""
    data = _member_schema.dump(member)
    data['customer_code']  = link.customer_code
    data['member_type']    = link.member_type
    data['relationship']   = link.relationship
    data['is_primary']     = link.is_primary
    data['link_id']        = link.id
    data['account_version'] = link.client.version
    data['account_count']  = sum(1 for l in member.account_links if l.end_date is None)
    return data


def _auto_name(client: models.Account) -> str:
    """Generate display name from members that *define* this account's identity.

    Personal / farm accounts
    ------------------------
    Name = all active links with member_type='insured' joined with ' & ', primary first.
    member_type='contact' links are dependents (kids, other household members) and do
    NOT contribute to the account name — they have their own accounts if needed.

    Commercial accounts
    -------------------
    Name = entity member's company_name (the incorporated/registered name).
    """
    return member_service.projection(client)[0]["name"]


def _sync_client_name(client: models.Account) -> str | None:
    """Recompute and persist Client.name from members.

    Returns the old name if it changed, otherwise None.
    """
    old_name = client.name
    member_service.sync_account(client)
    return old_name if client.name != old_name else None


def _rename_client_dir_if_changed(customer_code: str, old_name: str | None, new_name: str | None) -> None:
    """Rename the client document directory on disk after a name change (best-effort).

    Also updates Document.file_path records in the DB to reflect the new directory name
    so that existing documents remain accessible after a rename.
    """
    import logging
    if not old_name or not new_name or old_name == new_name:
        return
    try:
        # Use the runtime-configured upload directory (reads from SettingsService),
        # NOT the class-level BASE_UPLOAD_DIR constant which may resolve to an
        # incorrect path depending on where file_storage.py lives in the tree.
        base = DocumentService._get_upload_dir()
        if not base.exists():
            return
        old_sanitized = DocumentService.sanitize_client_name(old_name)
        new_sanitized = DocumentService.sanitize_client_name(new_name)
        old_dir_name = f"{old_sanitized}_{customer_code}"
        new_dir_name = f"{new_sanitized}_{customer_code}"
        old_dir = base / old_dir_name
        new_dir = base / new_dir_name
        if old_dir.exists() and not new_dir.exists():
            old_dir.rename(new_dir)
            logging.getLogger(__name__).info(
                '_rename_client_dir_if_changed: %s → %s', old_dir, new_dir
            )
            # Update Document.file_path records so existing documents remain
            # accessible — file_path stores the path as a string that includes
            # the client directory name component.
            affected = models.Document.query.filter_by(
                client_customer_code=customer_code
            ).all()
            updated = 0
            for doc in affected:
                normalized = doc.file_path.replace('\\', '/')
                if f'/{old_dir_name}/' in normalized:
                    doc.file_path = normalized.replace(
                        f'/{old_dir_name}/', f'/{new_dir_name}/', 1
                    )
                    updated += 1
            if updated:
                db.session.commit()
                logging.getLogger(__name__).info(
                    '_rename_client_dir_if_changed: updated %d Document.file_path record(s)', updated
                )
    except Exception:
        logging.getLogger(__name__).exception(
            '_rename_client_dir_if_changed: failed for %s (non-fatal)', customer_code
        )


def _sync_client_address(client: models.Account) -> None:
    """Mirror the primary member's primary address back to Client flat address fields."""
    member_service.sync_account(client)


# ── Member search (global) ────────────────────────────────────────────────────

@member_bp.route('/members/search', methods=['GET'])
def search_members():
    """Global member search across all accounts (cross-account) — used to find
    an existing person/entity to link to a new account or policy instead of
    creating a duplicate Member record.

    Query params:
      q     — search string (min 2 chars); matched against first_name, last_name,
              company_name, phones JSON text, emails JSON text
      type  — optional filter: only return members with an ACTIVE link of this
              member_type on at least one account ('insured' | 'contact' | 'entity')
      limit — max results (default 20, max 50)

    Response items include an `accounts` list — every active account this
    member is currently linked to (a member can now be linked to more than one).
    """
    import sqlalchemy as sa
    from sqlalchemy.orm import selectinload

    q = (request.args.get('q') or '').strip()
    member_type_filter = request.args.get('type')
    limit = min(int(request.args.get('limit', 20)), 50)

    if len(q) < 2:
        return jsonify({'success': True, 'data': []})

    term = f'%{q}%'

    query = models.AccountMember.query.filter(
        sa.or_(
            models.AccountMember.first_name.ilike(term),
            models.AccountMember.last_name.ilike(term),
            models.AccountMember.company_name.ilike(term),
            sa.cast(models.AccountMember.phones, sa.Text).ilike(term),
            sa.cast(models.AccountMember.emails, sa.Text).ilike(term),
            # Combined first+last name search
            sa.func.concat(
                sa.func.coalesce(models.AccountMember.first_name, ''),
                ' ',
                sa.func.coalesce(models.AccountMember.last_name, '')
            ).ilike(term),
        )
    )

    if member_type_filter in ('insured', 'contact', 'entity'):
        query = query.filter(
            models.AccountMember.account_links.any(
                sa.and_(
                    models.AccountMemberLink.member_type == member_type_filter,
                    models.AccountMemberLink.end_date.is_(None),
                )
            )
        )

    members = (
        query.order_by(models.AccountMember.last_name, models.AccountMember.first_name)
        .options(selectinload(models.AccountMember.account_links).selectinload(models.AccountMemberLink.client))
        .limit(limit)
        .all()
    )

    results = []
    for m in members:
        d = _member_schema.dump(m)
        accounts = []
        for l in m.account_links:
            if l.end_date is not None:
                continue
            c = l.client
            if not c:
                continue
            accounts.append({
                'customer_code': c.customer_code,
                'name': c.name,
                'customer_type': c.customer_type,
                'active': c.active,
                'member_type': l.member_type,
                'relationship': l.relationship,
                'is_primary': l.is_primary,
            })
        d['accounts'] = accounts
        results.append(d)

    return jsonify({'success': True, 'data': results})


@member_bp.route('/members/audit', methods=['GET'])
def audit_members():
    """
    Admin audit dashboard — flexible Member data-quality filter. All filters
    are optional and combine with AND (e.g. link_status=linked +
    missing_address=true + missing_dob=true → Google-linked members missing both).

    Query params:
      link_status         — 'any' (default) | 'linked' | 'unlinked'  (Google contact link status)
      missing_phone       — 'true' to require no phone on file (own profile AND linked Google contact)
      missing_email       — 'true' to require no email on file (own profile AND linked Google contact)
      missing_address     — 'true' to require no mailing address on file (own profile AND linked Google contact)
      missing_dob         — 'true' to require no date of birth on file
      missing_account     — 'true' to require no active account link
      include_driver_only — 'true' to include members who exist only as a policy
                            driver (no account link, no other role) in missing_account
                            results — excluded by default since there can be thousands
      page     — 1-based page number  (default 1)
      per_page — page size            (default 50, max 200)
    """
    from .utils import require_admin
    err = require_admin()
    if err:
        return err

    def _flag(name):
        return request.args.get(name, '').lower() in ('1', 'true', 'yes')

    link_status = request.args.get('link_status', 'any')
    if link_status not in ('any', 'linked', 'unlinked'):
        return jsonify({'error': "link_status must be 'any', 'linked', or 'unlinked'"}), 422

    missing_phone = _flag('missing_phone')
    missing_email = _flag('missing_email')
    missing_address = _flag('missing_address')
    missing_dob = _flag('missing_dob')
    missing_account = _flag('missing_account')
    include_driver_only = _flag('include_driver_only')

    page = max(1, int(request.args.get('page', 1)))
    per_page = min(200, max(1, int(request.args.get('per_page', 50))))

    query = models.AccountMember.query

    active_link_exists = (
        db.session.query(models.AccountMemberLink.id)
        .filter(
            models.AccountMemberLink.member_id == models.AccountMember.id,
            models.AccountMemberLink.end_date.is_(None),
        )
        .exists()
    )
    driver_role_exists = (
        db.session.query(models.AutoDriver.id)
        .filter(models.AutoDriver.member_id == models.AccountMember.id)
        .exists()
    )

    if link_status == 'linked':
        query = query.filter(models.AccountMember.google_contact_id.isnot(None))
    elif link_status == 'unlinked':
        query = query.filter(models.AccountMember.google_contact_id.is_(None))

    nonblank_text = ' like_regex ".*[^[:space:]].*"'
    if missing_phone:
        has_member_phone = _json_text_path_exists(
            models.AccountMember.phones, f'$[*] ? (@.number{nonblank_text})'
        )
        has_google_phone = _google_json_text_exists(
            'phone_numbers', f'$[*] ? (@.value{nonblank_text})'
        )
        query = query.filter(~sa.or_(has_member_phone, has_google_phone))

    if missing_email:
        has_member_email = _json_text_path_exists(
            models.AccountMember.emails, f'$[*] ? (@.email{nonblank_text})'
        )
        has_google_email = _google_json_text_exists(
            'emails', f'$[*] ? (@.value{nonblank_text})'
        )
        query = query.filter(~sa.or_(has_member_email, has_google_email))

    if missing_address:
        address_fields = ('address1', 'address2', 'city', 'province', 'postal_code')
        has_member_address = sa.or_(*(
            _json_text_path_exists(
                models.AccountMember.addresses,
                f'$[*].{field} ? (@{nonblank_text})',
            )
            for field in address_fields
        ))
        google_address_fields = (
            models.GoogleContact.google_address1,
            models.GoogleContact.google_city,
            models.GoogleContact.google_province,
            models.GoogleContact.google_postal_code,
        )
        has_google_address = sa.exists(
            sa.select(1).where(
                models.GoogleContact.id == models.AccountMember.google_contact_id,
                sa.or_(*(
                    sa.func.btrim(sa.func.coalesce(field, '')) != ''
                    for field in google_address_fields
                )),
            )
        )
        query = query.filter(~sa.or_(has_member_address, has_google_address))

    if missing_dob:
        query = query.filter(models.AccountMember.dob.is_(None))
    if missing_account:
        query = query.filter(~active_link_exists)
        # Members who exist only to be named as a driver on someone else's
        # policy have no account of their own by design — there can be
        # thousands of these, so hide them by default rather than drowning
        # out members who are missing an account link as a real data issue.
        if not include_driver_only:
            query = query.filter(~driver_role_exists)

    query = query.order_by(
        models.AccountMember.last_name, models.AccountMember.first_name, models.AccountMember.company_name
    )

    total = query.count()
    members = query.offset((page - 1) * per_page).limit(per_page).all()

    # Bulk-load linked Google contacts once so phone/email/address checks can
    # fall back to Google's copy of the data when the member's own profile
    # fields are blank (e.g. a contact synced from Google but never manually
    # filled in on the Member record itself).
    member_ids = [member.id for member in members]
    gc_ids = {member.google_contact_id for member in members if member.google_contact_id}
    gc_map = (
        {gc.id: gc for gc in models.GoogleContact.query.filter(models.GoogleContact.id.in_(gc_ids)).all()}
        if gc_ids else {}
    )
    account_counts = dict(
        db.session.query(
            models.AccountMemberLink.member_id,
            sa.func.count(models.AccountMemberLink.id),
        )
        .filter(
            models.AccountMemberLink.member_id.in_(member_ids),
            models.AccountMemberLink.end_date.is_(None),
        )
        .group_by(models.AccountMemberLink.member_id)
        .all()
    ) if member_ids else {}
    driver_member_ids = {
        row[0] for row in db.session.query(models.AutoDriver.member_id)
        .filter(models.AutoDriver.member_id.in_(member_ids))
        .distinct()
        .all()
    } if member_ids else set()

    def _gc(m):
        return gc_map.get(m.google_contact_id) if m.google_contact_id else None

    def has_phone(m):
        if any((p.get('number') or '').strip() for p in (m.phones or [])):
            return True
        gc = _gc(m)
        return bool(gc and any((p.get('value') or '').strip() for p in (gc.phone_numbers or [])))

    def has_email(m):
        if any((e.get('email') or '').strip() for e in (m.emails or [])):
            return True
        gc = _gc(m)
        return bool(gc and any((e.get('value') or '').strip() for e in (gc.emails or [])))

    def has_address(m):
        if any(
            any((v or '').strip() for k, v in (a or {}).items() if k not in ('type', 'is_primary'))
            for a in (m.addresses or [])
        ):
            return True
        gc = _gc(m)
        return bool(gc and any(
            (getattr(gc, f) or '').strip()
            for f in ('google_address1', 'google_city', 'google_province', 'google_postal_code')
        ))

    results = []
    for m in members:
        label = m.company_name or f"{m.first_name or ''} {m.last_name or ''}".strip() or "(unnamed)"
        results.append({
            'id': m.id,
            'name': label,
            'is_entity': bool(m.company_name),
            'phones': m.phones or [],
            'emails': m.emails or [],
            'addresses': m.addresses or [],
            'created_at': m.created_at.isoformat() if m.created_at else None,
            'account_count': account_counts.get(m.id, 0),
            'has_google_contact': m.google_contact_id is not None,
            'has_phone': has_phone(m),
            'has_email': has_email(m),
            'has_address': has_address(m),
            'has_dob': m.dob is not None,
            'is_driver_only': m.id in driver_member_ids and account_counts.get(m.id, 0) == 0,
        })

    return jsonify({
        'success': True,
        'data': {
            'members': results,
            'total': total,
            'page': page,
            'per_page': per_page,
        },
    })


@member_bp.route('/members/<int:member_id>', methods=['GET'])
def get_member_detail(member_id: int):
    """Global Member profile — used by the standalone Members page.

    Returns the member's profile fields plus:
      - `accounts`      — every account this member has ever been linked to
                          (active AND ended links, most recent first), so the
                          full history is visible, not just current contacts.
      - `policy_roles`  — every policy this member is a named insured on
                          and/or a driver on, regardless of which account(s)
                          they're linked to.
    """
    member = models.AccountMember.query.get_or_404(member_id)
    data = _member_schema.dump(member)

    accounts = []
    for link in sorted(member.account_links, key=lambda l: l.created_at, reverse=True):
        c = link.client
        if not c:
            continue
        accounts.append({
            'link_id': link.id,
            'customer_code': c.customer_code,
            'name': c.name,
            'customer_type': c.customer_type,
            'active': c.active,
            'member_type': link.member_type,
            'relationship': link.relationship,
            'is_primary': link.is_primary,
            'end_date': link.end_date.isoformat() if link.end_date else None,
        })
    data['accounts'] = accounts

    policy_roles = []
    for pi in member.policy_insureds:
        p = pi.policy
        if not p:
            continue
        policy_roles.append({
            'policy_id': p.id,
            'policy_kind': 'policy_term',
            'auto_policy_id': None,
            'removed_date': None,
            'policy_number': p.policy_number,
            'customer_code': p.client_customer_code,
            'client_name': p.account_rel.name if p.account_rel else None,
            'line_of_business': p.line_of_business_rel.name if p.line_of_business_rel else None,
            'role_type': 'insured',
            'role': pi.role,
            'is_active': p.is_active,
        })
    for pd_row in member.policy_drivers:
        shell = pd_row.policy
        if not shell:
            continue
        term = (
            db.session.get(models.PolicyTerm, shell.linked_policy_id)
            if shell.linked_policy_id is not None else shell.issued_policy
        )
        customer_code = term.client_customer_code if term else shell.client_customer_code
        account = term.account_rel if term else (
            db.session.get(models.Account, customer_code) if customer_code else None
        )
        policy_roles.append({
            'policy_id': term.id if term else None,
            'policy_kind': 'policy_term' if term else 'auto_policy',
            'auto_policy_id': shell.id,
            'policy_number': term.policy_number if term else shell.policy_number,
            'customer_code': customer_code,
            'client_name': account.name if account else None,
            'line_of_business': (
                term.line_of_business_rel.name
                if term and term.line_of_business_rel else 'Auto'
            ),
            'role_type': 'driver',
            'role': pd_row.role or 'driver',
            'is_active': bool(
                pd_row.removed_date is None
                and (term.is_active if term else shell.policy_status == 'active')
            ),
            'removed_date': pd_row.removed_date.isoformat() if pd_row.removed_date else None,
        })
    data['policy_roles'] = policy_roles

    return jsonify({'success': True, 'data': data})


@member_bp.route('/members/<int:member_id>', methods=['PUT'])
def update_member_global(member_id: int):
    """Update a global Member's profile fields (company_name/first_name/
    last_name/dob/phones/emails/addresses/notes) — used by the standalone
    Members page, which is not scoped to any single account. Unlike
    PUT /clients/<code>/members/<id>, this never touches per-account link
    fields (member_type/relationship/is_primary), since those are scoped to
    a specific account and this route has none.

    Re-syncs Client.name/address for every account this member is currently
    (actively) linked to, since a name/address change here may affect the
    derived name/address on account(s) where this member is primary/entity.
    """
    member = models.AccountMember.query.get_or_404(member_id)
    body = request.get_json() or {}
    profile_payload = {k: body[k] for k in _PROFILE_FIELDS if k in body}

    try:
        expected_version = required_version(body)
        member = member_service.update_profile(
            member_id, profile_payload, member_version=expected_version,
        )
        db.session.commit()
    except ValidationError as err:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except StaleDataError:
        return database_version_conflict()
    except Exception:
        db.session.rollback()
        logger.exception("Member profile update failed")
        return jsonify({'success': False, 'error': 'Member update failed', 'message': 'No changes were saved.'}), 500

    return jsonify({'success': True, 'data': _member_schema.dump(member)})


# ── Merge duplicate members ──────────────────────────────────────────────────

def _active_accounts_for(member: models.AccountMember) -> list[dict]:
    out = []
    for l in member.account_links:
        if l.end_date is not None:
            continue
        c = l.client
        if not c:
            continue
        out.append({
            'customer_code': c.customer_code,
            'name': c.name,
            'member_type': l.member_type,
        })
    return out


@member_bp.route('/members/<int:survivor_id>/merge-preview/<int:duplicate_id>', methods=['GET'])
def merge_preview(survivor_id: int, duplicate_id: int):
    """Preview what a merge would do — used to render a confirmation/diff
    dialog before the destructive POST /merge is called. Never writes."""
    if survivor_id == duplicate_id:
        return jsonify({
            'success': False, 'error': 'Invalid merge',
            'message': 'Cannot merge a member with itself.',
        }), 400

    survivor  = models.AccountMember.query.get_or_404(survivor_id)
    duplicate = models.AccountMember.query.get_or_404(duplicate_id)
    try:
        contact_preview = member_merge_plan(survivor, duplicate)[0]
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    field_diffs = []
    for f in _MERGE_SCALAR_FIELDS:
        sv, dv = getattr(survivor, f), getattr(duplicate, f)
        sv_s = sv.isoformat() if hasattr(sv, 'isoformat') else sv
        dv_s = dv.isoformat() if hasattr(dv, 'isoformat') else dv
        if sv_s != dv_s and (sv_s or dv_s):
            field_diffs.append({'field': f, 'survivor_value': sv_s, 'duplicate_value': dv_s})

    survivor_accounts  = _active_accounts_for(survivor)
    duplicate_accounts = _active_accounts_for(duplicate)
    overlapping = sorted(
        {a['customer_code'] for a in survivor_accounts} & {a['customer_code'] for a in duplicate_accounts}
    )

    # Policies where the duplicate holds a DIFFERENT PolicyInsured role than
    # the survivor (uq_policy_insured is (policy_id, member_id) — role isn't
    # part of the key, so the duplicate's row is dropped on merge, not kept
    # alongside the survivor's). Surface these explicitly so the merge
    # confirmation dialog can warn about the specific role being lost,
    # instead of only showing an aggregate count.
    survivor_roles_by_policy = {pi.policy_id: pi.role for pi in survivor.policy_insureds}
    role_collisions = []
    for pi in duplicate.policy_insureds:
        survivor_role = survivor_roles_by_policy.get(pi.policy_id)
        if survivor_role is not None and survivor_role != pi.role:
            policy = pi.policy
            role_collisions.append({
                'policy_id': pi.policy_id,
                'policy_number': policy.policy_number if policy else None,
                'duplicate_role': pi.role,
                'survivor_role': survivor_role,
            })

    return jsonify({'success': True, 'data': {
        **contact_preview,
        'survivor':  _member_schema.dump(survivor),
        'duplicate': _member_schema.dump(duplicate),
        'field_diffs': field_diffs,
        'duplicate_accounts': duplicate_accounts,
        'overlapping_account_codes': overlapping,
        'duplicate_policy_insured_count': len(duplicate.policy_insureds),
        'duplicate_policy_driver_count': len(duplicate.policy_drivers),
        'role_collisions': role_collisions,
        'duplicate_has_google_contact': duplicate.google_contact_id is not None,
        'survivor_has_google_contact': survivor.google_contact_id is not None,
    }})


@member_bp.route('/members/<int:survivor_id>/merge', methods=['POST'])
def merge_member(survivor_id: int):
    """Merge profiles, contacts and identity references in one audited transaction."""
    from flask import abort

    try:
        data = MemberMergeSchema().load(request.get_json())
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422
    duplicate_id = data['duplicate_id']
    if duplicate_id == survivor_id:
        return jsonify({
            'success': False, 'error': 'Invalid merge',
            'message': 'Cannot merge a member with itself.',
        }), 400
    try:
        locked_codes = lock_member_merge_accounts([survivor_id, duplicate_id])
        members = models.AccountMember.query.filter(
            models.AccountMember.id.in_([survivor_id, duplicate_id]),
        ).order_by(models.AccountMember.id).populate_existing().with_for_update().all()
        by_id = {row.id: row for row in members}
        if len(by_id) != 2:
            db.session.rollback()
            abort(404)
        survivor, duplicate = by_id[survivor_id], by_id[duplicate_id]
        check_version(survivor, data['survivor_version'])
        check_version(duplicate, data['duplicate_version'])
        plan = member_merge_plan(survivor, duplicate, lock=True)
        if any(link.customer_code not in locked_codes for link in plan[2]['account_links']):
            raise MergePreviewChanged('Member Account links changed. Reload the preview and review it again.')
        merge_members(
            survivor, duplicate, plan, data['overrides'], data['primary_choices'], data.get('preview_token'),
        )
        db.session.commit()
    except ValidationError as err:
        db.session.rollback()
        return jsonify({
            'success': False, 'error': 'Validation failed',
            'message': 'Review the merge contact selections.', 'details': err.messages,
        }), 422
    except MergePreviewChanged as err:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Merge preview changed', 'message': str(err)}), 400
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except HTTPException:
        db.session.rollback()
        raise
    except StaleDataError:
        return database_version_conflict()
    except Exception:
        db.session.rollback()
        logger.exception('Failed to merge Members')
        return jsonify({
            'success': False, 'error': 'Merge failed',
            'message': 'The Member merge failed. No merge changes were saved.',
        }), 500
    return jsonify({'success': True, 'data': _member_schema.dump(survivor)})


@member_bp.route('/members/<int:member_id>', methods=['DELETE'])
def delete_member_global(member_id: int):
    """Permanently delete a global Member record — removes every account
    link and policy insured role (cascade via ondelete='CASCADE'/
    delete-orphan), and clears the `matched_member_id` on any linked Google
    Contact (ondelete='SET NULL'). This is destructive and irreversible; the
    frontend must confirm with the user before calling it (unlike
    DELETE /clients/<code>/members/<id>, which only soft-deletes the
    per-account link).

    Blocked (400) if the member has ANY account link, policy-insured role,
    or driver record — active or historical/ended. (Not 409 — that status is
    reserved app-wide for optimistic-locking version conflicts, see the
    frontend Axios interceptor.) AutoChangeLog's before_state/after_state
    JSON snapshots survive independently of the live AutoDriver row, but the
    row itself carries the created_in_change_log_id/removed_in_change_log_id
    provenance stamps that undo_change_log() depends on — so there is no
    safe case for hard-deleting a member who was ever a real driver,
    insured, or account contact. See
    design_docs/members/MEMBER_DRIVER_UNIFICATION_PLAN.md."""
    member = models.AccountMember.query.get_or_404(member_id)
    body = request.get_json(silent=True) or {}
    try:
        expected_version = required_version(body)
        member = models.AccountMember.query.filter_by(id=member_id).populate_existing().with_for_update().first_or_404()
        check_version(member, expected_version)
    except ValidationError as err:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)

    account_link_count = len(member.account_links)
    policy_insured_count = len(member.policy_insureds)
    driver_count = len(member.policy_drivers)
    if account_link_count or policy_insured_count or driver_count:
        return jsonify({
            'success': False,
            'error': 'Cannot delete',
            'message': 'This member has account, policy, or driver history and cannot be permanently deleted.',
            'account_link_count': account_link_count,
            'policy_insured_count': policy_insured_count,
            'driver_count': driver_count,
        }), 400

    affected_codes = {l.customer_code for l in member.account_links if l.end_date is None}

    db.session.delete(member)
    try:
        db.session.flush()
        db.session.commit()
    except StaleDataError:
        return database_version_conflict()
    except Exception:
        db.session.rollback()
        logger.exception("Global Member deletion failed")
        return jsonify({'success': False, 'error': 'Member deletion failed'}), 500

    touched_clients = []
    for code in affected_codes:
        client = models.Account.query.get(code)
        if client:
            old_name = _sync_client_name(client)
            _sync_client_address(client)
            touched_clients.append((client, old_name))

    for client, old_name in touched_clients:
        _rename_client_dir_if_changed(client.customer_code, old_name, client.name)

    return '', 204


# ── Member CRUD ───────────────────────────────────────────────────────────────

@member_bp.route('/accounts/<string:customer_code>/members', methods=['GET'])
def list_members(customer_code: str):
    client = models.Account.query.get_or_404(customer_code)
    _assert_account_in_scope(client)
    rows = _active_links_with_members(customer_code)
    return jsonify({'success': True, 'data': [_serialize_member(m, l) for l, m in rows]})


@member_bp.route('/accounts/<string:customer_code>/members', methods=['POST'])
def create_member(customer_code: str):
    """Link or create a Member, preserving every previously ended interval."""
    client = models.Account.query.get_or_404(customer_code)
    _assert_account_in_scope(client)
    body = request.get_json() or {}

    try:
        account_version = required_version(body, 'account_version')
        member, link = member_service.create_link(customer_code, body, account_version)
        if link is None:
            db.session.rollback()
            return jsonify({
                'success': False, 'error': 'Already linked',
                'message': 'This member is already linked to this account.',
            }), 409
        db.session.commit()
    except ValidationError as err:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except HTTPException:
        db.session.rollback()
        raise
    except StaleDataError:
        return database_version_conflict()
    except Exception:
        db.session.rollback()
        logger.exception("Member link creation failed")
        return jsonify({'success': False, 'error': 'Link failed', 'message': 'No changes were saved.'}), 500
    return jsonify({'success': True, 'data': _serialize_member(member, link)}), 201


@member_bp.route('/accounts/<string:customer_code>/members/<int:member_id>', methods=['PUT'])
def update_member(customer_code: str, member_id: int):
    """Updates global Member profile fields and/or this account's link fields
    (member_type/relationship/is_primary), depending on which keys are present
    in the request body."""
    client = models.Account.query.get_or_404(customer_code)
    _assert_account_in_scope(client)
    link = (
        models.AccountMemberLink.query
        .filter_by(customer_code=customer_code, member_id=member_id)
        .filter(models.AccountMemberLink.end_date.is_(None))
        .first_or_404()
    )
    member = models.AccountMember.query.get_or_404(member_id)

    body = request.get_json() or {}
    profile_payload = {k: body[k] for k in _PROFILE_FIELDS if k in body}
    link_payload    = {k: body[k] for k in _LINK_FIELDS if k in body}

    try:
        member_version = required_version(body, 'member_version') if profile_payload else None
        account_version = required_version(body, 'account_version') if link_payload else None
        if not profile_payload and not link_payload:
            raise ValidationError({"_schema": ["No Member or relationship changes were provided."]})
        member = member_service.update_profile(
            member_id, profile_payload, customer_code, link_payload,
            member_version=member_version, account_version=account_version,
        )
        db.session.commit()
    except ValidationError as err:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422
    except HTTPException:
        db.session.rollback()
        raise
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except StaleDataError:
        return database_version_conflict()
    except Exception:
        db.session.rollback()
        logger.exception("Account Member update failed")
        return jsonify({'success': False, 'error': 'Member update failed', 'message': 'No changes were saved.'}), 500
    return jsonify({'success': True, 'data': _serialize_member(member, link)})


@member_bp.route('/accounts/<string:customer_code>/members/<int:member_id>', methods=['DELETE'])
def delete_member(customer_code: str, member_id: int):
    """Removes a member from this account's Contacts list — soft-deletes the
    AccountMemberLink (sets end_date). Never touches the global Member record
    or any of their AutoDriver/PolicyInsured roles (which are independent of
    account links), so the member can be re-linked to this or any other
    account later without losing history."""
    client = models.Account.query.get_or_404(customer_code)
    _assert_account_in_scope(client)
    link = (
        models.AccountMemberLink.query
        .filter_by(customer_code=customer_code, member_id=member_id)
        .filter(models.AccountMemberLink.end_date.is_(None))
        .first_or_404()
    )

    try:
        body = request.get_json(silent=True) or {}
        account_version = required_version(body, 'account_version')
        member_service.end_link(customer_code, member_id, account_version)
        db.session.commit()
    except ValidationError as err:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422
    except HTTPException:
        db.session.rollback()
        raise
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except StaleDataError:
        return database_version_conflict()
    except Exception:
        db.session.rollback()
        logger.exception("Member unlink failed")
        return jsonify({'success': False, 'error': 'Unlink failed', 'message': 'No changes were saved.'}), 500
    return '', 204


# ── MemberRelationshipType CRUD ───────────────────────────────────────────────

@member_bp.route('/member-relationship-types', methods=['GET'])
def list_relationship_types():
    active_only = request.args.get('active', 'true').lower() != 'false'
    q = models.MemberRelationshipType.query
    if active_only:
        q = q.filter_by(is_active=True)
    types = q.order_by(
        models.MemberRelationshipType.sort_order,
        models.MemberRelationshipType.label,
    ).all()
    return jsonify({'success': True, 'data': _mrts_schema.dump(types)})


@member_bp.route('/member-relationship-types', methods=['POST'])
def create_relationship_type():
    from .utils import require_admin
    err = require_admin()
    if err:
        return err

    try:
        rtype = _mrt_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    db.session.add(rtype)
    db.session.commit()
    return jsonify({'success': True, 'data': _mrt_schema.dump(rtype)}), 201


@member_bp.route('/member-relationship-types/<int:type_id>', methods=['PUT'])
def update_relationship_type(type_id: int):
    from .utils import require_admin
    err = require_admin()
    if err:
        return err

    rtype = models.MemberRelationshipType.query.get_or_404(type_id)
    try:
        updated = _mrt_schema.load(request.get_json() or {}, instance=rtype, partial=True)
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    db.session.commit()
    return jsonify({'success': True, 'data': _mrt_schema.dump(updated)})


@member_bp.route('/member-relationship-types/<int:type_id>', methods=['DELETE'])
def delete_relationship_type(type_id: int):
    from .utils import require_admin
    err = require_admin()
    if err:
        return err

    rtype = models.MemberRelationshipType.query.get_or_404(type_id)
    db.session.delete(rtype)
    db.session.commit()
    return '', 204
