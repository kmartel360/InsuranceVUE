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
from flask import Blueprint, jsonify, request
from marshmallow import ValidationError
from app.extensions import db
from app.utils.document_service import DocumentService
import models
from .schemas import AccountMemberSchema, AccountMemberLinkSchema, MemberRelationshipTypeSchema

member_bp = Blueprint('account_members', __name__)

_member_schema  = AccountMemberSchema()
_members_schema = AccountMemberSchema(many=True)
_link_schema    = AccountMemberLinkSchema()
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
# mechanism. Array fields (phones/emails/addresses) are intentionally
# excluded — on merge the survivor's arrays are always kept as-is.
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


def _is_driver_only(m: models.AccountMember) -> bool:
    """True if this member exists purely to back an AutoDriver link (e.g. an
    employee/occasional driver picked up from a quote PDF import) — has at
    least one driver record but no currently-active account link. Computed,
    not stored (the old is_driver_only column was dropped — see
    design_docs/members/MEMBER_DRIVER_UNIFICATION_PLAN.md)."""
    return bool(m.policy_drivers) and not any(l.end_date is None for l in m.account_links)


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
    if client.customer_type == 'commercial':
        entity_link = (
            models.AccountMemberLink.query
            .filter_by(customer_code=client.customer_code, member_type='entity')
            .filter(models.AccountMemberLink.end_date.is_(None))
            .order_by(models.AccountMemberLink.is_primary.desc(), models.AccountMemberLink.id)
            .first()
        )
        entity = models.AccountMember.query.get(entity_link.member_id) if entity_link else None
        if entity and entity.company_name:
            return entity.company_name.strip()
        return (client.name or '').strip()

    # Personal / farm: insured links only (contacts are dependents, not account identifiers)
    links = (
        models.AccountMemberLink.query
        .filter_by(customer_code=client.customer_code, member_type='insured')
        .filter(models.AccountMemberLink.end_date.is_(None))
        .order_by(models.AccountMemberLink.is_primary.desc(), models.AccountMemberLink.id)
        .all()
    )
    if not links:
        return (client.name or '').strip()

    members_by_id = {
        m.id: m for m in models.AccountMember.query.filter(
            models.AccountMember.id.in_([l.member_id for l in links])
        ).all()
    }
    parts = []
    for l in links:
        m = members_by_id.get(l.member_id)
        if not m:
            continue
        fn = (m.first_name or '').strip()
        ln = (m.last_name or '').strip()
        full = f"{fn} {ln}".strip() if ln else fn
        if full:
            parts.append(full)
    return ' & '.join(parts) if parts else (client.name or '').strip()


def _sync_client_name(client: models.Account) -> str | None:
    """Recompute and persist Client.name from members.

    Returns the old name if it changed, otherwise None.
    """
    old_name = client.name
    new_name = _auto_name(client)
    if new_name and new_name != client.name:
        client.name = new_name
        client._version = (client._version or 1) + 1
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
    if client.customer_type == 'commercial':
        link = (
            models.AccountMemberLink.query
            .filter_by(customer_code=client.customer_code, member_type='entity')
            .filter(models.AccountMemberLink.end_date.is_(None))
            .first()
        )
    else:
        link = (
            models.AccountMemberLink.query
            .filter_by(customer_code=client.customer_code, member_type='insured', is_primary=True)
            .filter(models.AccountMemberLink.end_date.is_(None))
            .first()
        )
    if not link:
        return
    source = models.AccountMember.query.get(link.member_id)
    if not source:
        return
    addrs = source.addresses or []
    addr = next((a for a in addrs if a.get('is_primary')), addrs[0] if addrs else None)
    if not addr:
        return
    if addr.get('address1'):
        client.address1    = addr['address1']
    client.address2    = addr.get('address2') or None
    if addr.get('city'):
        client.city        = addr['city']
    if addr.get('province'):
        client.province    = addr['province']
    if addr.get('postal_code'):
        client.postal_code = addr['postal_code']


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

    # phone/email/address live in JSON columns, so these checks can't be
    # pushed down to SQL — filter in Python once the SQL-side predicates
    # above have narrowed the candidate set.
    needs_python_filter = missing_phone or missing_email or missing_address
    pool = query.all() if needs_python_filter else query.offset((page - 1) * per_page).limit(per_page).all()

    # Bulk-load linked Google contacts once so phone/email/address checks can
    # fall back to Google's copy of the data when the member's own profile
    # fields are blank (e.g. a contact synced from Google but never manually
    # filled in on the Member record itself).
    gc_ids = {m.google_contact_id for m in pool if m.google_contact_id}
    gc_map = (
        {gc.id: gc for gc in models.GoogleContact.query.filter(models.GoogleContact.id.in_(gc_ids)).all()}
        if gc_ids else {}
    )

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

    if needs_python_filter:
        def matches(m):
            if missing_phone and has_phone(m):
                return False
            if missing_email and has_email(m):
                return False
            if missing_address and has_address(m):
                return False
            return True

        matched = [m for m in pool if matches(m)]
        total = len(matched)
        members = matched[(page - 1) * per_page: (page - 1) * per_page + per_page]
    else:
        total = query.count()
        members = pool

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
            'account_count': sum(1 for l in m.account_links if l.end_date is None),
            'has_google_contact': m.google_contact_id is not None,
            'has_phone': has_phone(m),
            'has_email': has_email(m),
            'has_address': has_address(m),
            'has_dob': m.dob is not None,
            'is_driver_only': _is_driver_only(m),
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
            'policy_number': p.policy_number,
            'customer_code': p.client_customer_code,
            'client_name': p.account_rel.name if p.account_rel else None,
            'line_of_business': p.line_of_business_rel.name if p.line_of_business_rel else None,
            'role_type': 'insured',
            'role': pi.role,
            'is_active': p.is_active,
        })
    for pd_row in member.policy_drivers:
        p = pd_row.policy
        if not p:
            continue
        policy_roles.append({
            'policy_id': p.id,
            'policy_number': p.policy_number,
            'customer_code': p.client_customer_code,
            'client_name': p.account_rel.name if p.account_rel else None,
            'line_of_business': p.line_of_business_rel.name if p.line_of_business_rel else None,
            'role_type': 'driver',
            'role': pd_row.role,
            'is_active': p.is_active,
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
        if profile_payload:
            _member_schema.load(profile_payload, instance=member, partial=True)
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    affected_codes = {l.customer_code for l in member.account_links if l.end_date is None}
    touched_clients = []
    for code in affected_codes:
        client = models.Account.query.get(code)
        if client:
            old_name = _sync_client_name(client)
            _sync_client_address(client)
            touched_clients.append((client, old_name))

    db.session.commit()

    for client, old_name in touched_clients:
        _rename_client_dir_if_changed(client.customer_code, old_name, client.name)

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
    """Merge a duplicate Member into the survivor:
      - profile scalar fields: survivor's values are kept unless overridden
        via `overrides` in the payload (from the preview diff dialog)
      - phones/emails/addresses: survivor's arrays are kept as-is
      - account links: repointed to the survivor; if the survivor already has
        an ACTIVE link to the same account, the duplicate's link is
        end-dated first (history preserved, no active-link collision)
      - policy insured/driver roles: repointed to the survivor; dropped if
        the survivor already holds the same role on that policy
      - Google Contact link: survivor's is kept if both exist; otherwise the
        duplicate's is moved over
      - the duplicate AccountMember row is hard-deleted once empty
    """
    body = request.get_json() or {}
    duplicate_id = body.get('duplicate_id')
    if not duplicate_id:
        return jsonify({
            'success': False, 'error': 'Validation failed',
            'message': 'duplicate_id is required.',
        }), 422
    if int(duplicate_id) == survivor_id:
        return jsonify({
            'success': False, 'error': 'Invalid merge',
            'message': 'Cannot merge a member with itself.',
        }), 400

    survivor  = models.AccountMember.query.get_or_404(survivor_id)
    duplicate = models.AccountMember.query.get_or_404(duplicate_id)

    overrides = {
        k: v for k, v in (body.get('overrides') or {}).items() if k in _MERGE_SCALAR_FIELDS
    }
    if overrides:
        try:
            _member_schema.load(overrides, instance=survivor, partial=True)
        except ValidationError as err:
            return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    affected_codes: set[str] = set()

    # Account links — reparent via the relationship (not the raw FK column)
    # so SQLAlchemy's delete-orphan cascade on AccountMember.account_links
    # correctly treats this as a reassignment rather than an orphan removal.
    for link in list(duplicate.account_links):
        if link.end_date is None:
            conflict = (
                models.AccountMemberLink.query
                .filter_by(customer_code=link.customer_code, member_id=survivor.id)
                .filter(models.AccountMemberLink.end_date.is_(None))
                .first()
            )
            if conflict:
                link.end_date = date.today()
        link.member = survivor
        affected_codes.add(link.customer_code)

    # Policy roles — drop the duplicate's row if the survivor already holds
    # the same role on that policy (unique constraint on policy_id+member_id).
    for pi in list(duplicate.policy_insureds):
        exists = models.PolicyInsured.query.filter_by(policy_id=pi.policy_id, member_id=survivor.id).first()
        if exists:
            db.session.delete(pi)
        else:
            pi.member = survivor

    # Auto drivers — reassign member_id to the survivor (AutoDriver has no
    # unique constraint on member_id, so no conflict handling needed).
    models.AutoDriver.query.filter_by(member_id=duplicate.id).update(
        {'member_id': survivor.id}
    )

    # Google Contact link — survivor's wins if both exist.
    if duplicate.google_contact_id is not None and survivor.google_contact_id is None:
        survivor.google_contact_id = duplicate.google_contact_id
        gc = models.GoogleContact.query.get(duplicate.google_contact_id)
        if gc:
            gc.matched_member_id = survivor.id
    duplicate.google_contact_id = None

    # Recompute name/address for every account whose active link changed,
    # then hard-delete the now-empty duplicate.
    touched_clients = []
    for code in affected_codes:
        client = models.Account.query.get(code)
        if client:
            old_name = _sync_client_name(client)
            _sync_client_address(client)
            touched_clients.append((client, old_name))

    db.session.delete(duplicate)
    db.session.commit()

    for client, old_name in touched_clients:
        _rename_client_dir_if_changed(client.customer_code, old_name, client.name)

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
    db.session.flush()

    touched_clients = []
    for code in affected_codes:
        client = models.Account.query.get(code)
        if client:
            old_name = _sync_client_name(client)
            _sync_client_address(client)
            touched_clients.append((client, old_name))

    db.session.commit()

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
    """Link an existing member (pass `member_id`) or create a brand new one
    and link it to this account. Reactivates a previously soft-deleted link
    for the same member/account pair instead of duplicating it."""
    client = models.Account.query.get_or_404(customer_code)
    _assert_account_in_scope(client)
    body = request.get_json() or {}

    try:
        link_data = _link_schema.load(
            {k: body[k] for k in _LINK_FIELDS if k in body}
        )
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    existing_member_id = body.get('member_id')
    profile_payload = {k: body[k] for k in _PROFILE_FIELDS if k in body}
    if existing_member_id and profile_payload:
        return jsonify({
            'success': False,
            'error': 'Conflicting fields',
            'message': 'Cannot specify both member_id and profile fields (first_name, last_name, etc.). Choose one: link an existing member OR create a new one.',
        }), 400

    if existing_member_id:
        member = models.AccountMember.query.get_or_404(existing_member_id)
        active_link = (
            models.AccountMemberLink.query
            .filter_by(customer_code=customer_code, member_id=member.id)
            .filter(models.AccountMemberLink.end_date.is_(None))
            .first()
        )
        if active_link:
            return jsonify({
                'success': False,
                'error': 'Already linked',
                'message': 'This member is already linked to this account.',
            }), 409
        # Reuse the most recent ended link if one exists, to preserve history
        link = (
            models.AccountMemberLink.query
            .filter_by(customer_code=customer_code, member_id=member.id)
            .filter(models.AccountMemberLink.end_date.isnot(None))
            .order_by(models.AccountMemberLink.end_date.desc())
            .first()
        )
        if link:
            link.end_date = None
        else:
            link = models.AccountMemberLink(customer_code=customer_code, member_id=member.id)
            db.session.add(link)
    else:
        try:
            member = _member_schema.load(profile_payload)
        except ValidationError as err:
            return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422
        db.session.add(member)
        db.session.flush()  # need member.id for the link
        link = models.AccountMemberLink(customer_code=customer_code, member_id=member.id)
        db.session.add(link)

    link.member_type  = link_data.member_type
    link.relationship = link_data.relationship
    link.is_primary   = bool(link_data.is_primary)
    db.session.flush()  # ensure link.id/end_date are visible for the demotion query below

    if link.is_primary:
        models.AccountMemberLink.query.filter(
            models.AccountMemberLink.customer_code == customer_code,
            models.AccountMemberLink.member_type   == link.member_type,
            models.AccountMemberLink.end_date.is_(None),
            models.AccountMemberLink.id            != link.id,
        ).update({'is_primary': False})

    old_name = _sync_client_name(client)
    _sync_client_address(client)
    db.session.commit()
    _rename_client_dir_if_changed(client.customer_code, old_name, client.name)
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
        if profile_payload:
            _member_schema.load(profile_payload, instance=member, partial=True)
        if link_payload:
            _link_schema.load(link_payload, instance=link, partial=True)
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    if link.is_primary:
        models.AccountMemberLink.query.filter(
            models.AccountMemberLink.customer_code == customer_code,
            models.AccountMemberLink.member_type   == link.member_type,
            models.AccountMemberLink.end_date.is_(None),
            models.AccountMemberLink.id            != link.id,
        ).update({'is_primary': False})

    old_name = _sync_client_name(client)
    _sync_client_address(client)
    db.session.commit()
    _rename_client_dir_if_changed(client.customer_code, old_name, client.name)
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

    link.end_date = date.today()

    old_name = _sync_client_name(client)
    _sync_client_address(client)
    db.session.commit()
    _rename_client_dir_if_changed(client.customer_code, old_name, client.name)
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
