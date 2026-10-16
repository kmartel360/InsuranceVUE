"""
Google Contacts integration — sync, fuzzy-match, and approve/reject against Clients.

Routes (all under /api/google-contacts via api_bp sub-blueprint):
  POST   /sync              — pull contacts from Google People API, upsert into google_contact table
  GET    /                  — list synced contacts; filter by match_status
  GET    /<id>/matches      — fuzzy-match candidates for a single contact
  POST   /<id>/approve      — approve a match: link contact → client
  POST   /<id>/reject       — reject (ignore) a contact
  DELETE /<id>              — remove a contact record entirely
  GET    /by-company/<id>       — get the contact linked to an InsuranceCompany
  POST   /<id>/link-company     — link a contact directly to an InsuranceCompany
  POST   /create-and-link-company — create a Google contact for an InsuranceCompany and link it
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from flask import Blueprint, g, jsonify, request

from app.extensions import db
import models

logger = logging.getLogger(__name__)

google_contacts_bp = Blueprint(
    'google_contacts', __name__, url_prefix='/google-contacts'
)


# ---------------------------------------------------------------------------
# Auth helper (shared pattern with google_calendar.py)
# ---------------------------------------------------------------------------

def _require_auth():
    user = getattr(g, 'current_user', None)
    if not user:
        return None, (jsonify({'error': 'Authentication required'}), 401)
    return user, None


def _get_google_credentials(user: models.User):
    """Return refreshed Google credentials for user, or None if not connected.

    Raises _ReauthRequired if the stored token was issued without the contacts
    scope (user needs to disconnect and reconnect to grant the new scope).
    """
    if not user.google_calendar_refresh_token:
        return None

    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    _SCOPES = [
        'openid',
        'https://www.googleapis.com/auth/userinfo.email',
        'https://www.googleapis.com/auth/calendar.readonly',
        'https://www.googleapis.com/auth/calendar.events',
        'https://www.googleapis.com/auth/contacts',
    ]

    from flask import current_app
    creds = Credentials(
        token=user.google_calendar_access_token,
        refresh_token=user.google_calendar_refresh_token,
        token_uri='https://oauth2.googleapis.com/token',
        client_id=current_app.config['GOOGLE_CLIENT_ID'],
        client_secret=current_app.config['GOOGLE_CLIENT_SECRET'],
        scopes=_SCOPES,
    )

    if not creds.valid:
        try:
            creds.refresh(Request())
            user.google_calendar_access_token = creds.token
            user.google_calendar_token_expiry = creds.expiry
            db.session.commit()
        except Exception as exc:
            err_str = str(exc)
            logger.warning('Google token refresh failed for user %s: %s', user.id, exc)
            if 'invalid_scope' in err_str:
                raise _ReauthRequired(
                    'Your Google account needs to be reconnected to grant Contacts access. '
                    'Please go to Account Settings, disconnect your Google account, then reconnect it.'
                ) from exc
            if 'invalid_grant' in err_str or 'Token has been expired or revoked' in err_str:
                # Refresh token is permanently revoked — clear it so user is prompted to reconnect
                user.google_calendar_access_token = None
                user.google_calendar_refresh_token = None
                user.google_calendar_token_expiry = None
                db.session.commit()
                raise _ReauthRequired(
                    'Your Google account connection has expired or been revoked. '
                    'Please go to Account Settings, disconnect your Google account, then reconnect it.'
                ) from exc
            return None

    return creds


class _ReauthRequired(Exception):
    """Raised when the stored refresh token lacks required scopes."""


# ---------------------------------------------------------------------------
# Fuzzy matching
# ---------------------------------------------------------------------------

def _normalize_phone(s: str) -> str:
    """Strip all non-digit characters and return last 10 digits."""
    digits = ''.join(c for c in (s or '') if c.isdigit())
    return digits[-10:] if len(digits) >= 10 else digits


def _fuzzy_match_clients(contact: models.GoogleContact, limit: int = 8) -> list:
    """
    Score every active account against the Google contact using member-level data.
    Members are the source of truth for contact information (phones, emails, names).

    Matching criteria (descending priority):
      1. Email exact match against any member email  → score 1.0
      2. Phone last-10 match against any member phone → score 0.90
      3. Name token_sort_ratio against member names   → scaled 0–1 (threshold 0.55)
    Returns top `limit` candidates with score ≥ 0.50.
    """
    from rapidfuzz import fuzz

    contact_name = (contact.display_name or
                    f"{contact.given_name or ''} {contact.family_name or ''}".strip()).lower()
    contact_emails = {e.get('value', '').lower() for e in (contact.emails or []) if e.get('value')}
    contact_phones = {_normalize_phone(p.get('value', '')) for p in (contact.phone_numbers or []) if p.get('value')}
    contact_phones.discard('')

    # Load all active accounts
    clients = models.Account.query.filter_by(active=True).all()
    if not clients:
        return []

    # Load all active links (+ their global Members) for those accounts in one
    # query — links are the source of truth for account/member association now
    # (a Member can be linked to multiple accounts; AccountMember.customer_code
    # is deprecated and no longer authoritative).
    links = (
        db.session.query(models.AccountMemberLink, models.AccountMember)
        .join(models.AccountMember, models.AccountMember.id == models.AccountMemberLink.member_id)
        .filter(
            models.AccountMemberLink.customer_code.in_([c.customer_code for c in clients]),
            models.AccountMemberLink.end_date.is_(None),
        )
        .all()
    )

    # Build per-account member indexes
    member_emails: dict[str, set[str]] = {}   # customer_code → set of lowercase emails
    member_phones: dict[str, set[str]] = {}   # customer_code → set of normalised phones
    member_names:  dict[str, list[str]] = {}  # customer_code → list of searchable name strings

    for link, m in links:
        code = link.customer_code
        for e in (m.emails or []):
            if isinstance(e, dict) and e.get('email'):
                member_emails.setdefault(code, set()).add(e['email'].lower())
        for p in (m.phones or []):
            if isinstance(p, dict) and p.get('number'):
                normalised = _normalize_phone(p['number'])
                if normalised:
                    member_phones.setdefault(code, set()).add(normalised)
        # Build searchable name strings
        if link.member_type == 'entity' and m.company_name:
            member_names.setdefault(code, []).append(m.company_name.lower())
        elif m.first_name or m.last_name:
            full = f"{m.first_name or ''} {m.last_name or ''}".strip().lower()
            if full:
                member_names.setdefault(code, []).append(full)

    candidates = []

    for client in clients:
        code = client.customer_code
        score = 0.0
        reasons: list[str] = []

        # 1. Email match against any member
        if contact_emails & member_emails.get(code, set()):
            score = 1.0
            reasons.append('Email match')

        # 2. Phone match against any member
        if score < 0.90 and contact_phones & member_phones.get(code, set()):
            score = max(score, 0.90)
            reasons.append('Phone match')

        # 3. Name fuzzy match — score against each member name, take best
        if score < 0.90 and contact_name:
            best_name_score = 0.0
            for name_str in member_names.get(code, []):
                ratio = fuzz.token_sort_ratio(contact_name, name_str) / 100.0
                if ratio > best_name_score:
                    best_name_score = ratio
            if best_name_score >= 0.55:
                score = max(score, best_name_score)
                reasons.append(f'Name {int(best_name_score * 100)}%')

        if score >= 0.50:
            # Surface a representative email/phone from members for display in the UI
            display_email = next(iter(member_emails.get(code, [])), None)
            display_phone = next(iter(member_phones.get(code, [])), None)
            candidates.append({
                'customer_code': code,
                'name':          client.name,
                'email':         display_email,
                'phone':         display_phone,
                'customer_type': client.customer_type,
                'score':         round(score, 3),
                'reasons':       reasons,
            })

    candidates.sort(key=lambda x: x['score'], reverse=True)
    return candidates[:limit]


def _contact_search_score(contact: models.GoogleContact, query: str) -> float:
    """Fuzzy relevance score (0-1) of a contact against a free-text search query.

    Used by list_contacts' `search` param (the "Find & Link Google Contact"
    picker on the Member pages) so a query that's a letter or two off from
    the contact's actual name still surfaces it, instead of requiring an
    exact substring match.
    """
    from rapidfuzz import fuzz

    name = (contact.display_name or
            f"{contact.given_name or ''} {contact.family_name or ''}".strip()).lower()
    org = (contact.organization or '').lower()
    emails = ' '.join(e.get('value', '') for e in (contact.emails or []) if e.get('value')).lower()
    phones_digits = ''.join(
        c for c in ' '.join(p.get('value', '') for p in (contact.phone_numbers or []))
        if c.isdigit()
    )
    query_digits = ''.join(c for c in query if c.isdigit())

    score = 0.0

    # Exact substring matches are always a strong signal.
    if query in name or query in org or query in emails:
        score = max(score, 0.95)

    # Fuzzy name matching — tolerates typos/letter transpositions.
    if name:
        score = max(score, fuzz.partial_ratio(query, name) / 100.0)
        score = max(score, fuzz.token_sort_ratio(query, name) / 100.0)

    # Fuzzy organization matching, weighted slightly lower than name.
    if org:
        score = max(score, (fuzz.partial_ratio(query, org) / 100.0) * 0.9)

    # Phone digit substring match (e.g. searching a partial phone number).
    if query_digits and len(query_digits) >= 3 and query_digits in phones_digits:
        score = max(score, 0.9)

    return score


def _backfill_member_from_google(member: models.AccountMember, gc: models.GoogleContact) -> None:
    """Fill in the member's own phone/email/address/dob fields from a linked
    Google contact, but only where the member doesn't already have a value —
    never overwrites data already on file."""
    if not (member.phones or []) and gc.phone_numbers:
        member.phones = [
            {'type': p.get('type') or 'mobile', 'number': p['value']}
            for p in gc.phone_numbers if p.get('value')
        ]
    if not (member.emails or []) and gc.emails:
        member.emails = [
            {'type': e.get('type') or 'personal', 'email': e['value']}
            for e in gc.emails if e.get('value')
        ]
    if not (member.addresses or []) and any(
        (gc.google_address1, gc.google_city, gc.google_province, gc.google_postal_code)
    ):
        member.addresses = [{
            'type': 'mailing',
            'is_primary': True,
            'address1': gc.google_address1,
            'address2': None,
            'city': gc.google_city,
            'province': gc.google_province,
            'postal_code': gc.google_postal_code,
        }]
    if not member.dob and gc.google_dob:
        member.dob = gc.google_dob


def _contact_to_dict(c: models.GoogleContact) -> dict:
    # Resolve display name for matched client via matched_member (avoid removed FK relationships)
    matched_client_name: str | None = None
    best_candidate_name: str | None = None

    if c.matched_client_id:
        mc = models.Account.query.filter_by(customer_code=c.matched_client_id).first()
        matched_client_name = mc.name if mc else None

    if c.best_candidate_id:
        bc = models.Account.query.filter_by(customer_code=c.best_candidate_id).first()
        best_candidate_name = bc.name if bc else None

    matched_member_id: int | None = None
    if c.matched_member:
        matched_member_id = c.matched_member.id

    matched_insurance_company_id: int | None = None
    matched_insurance_company_name: str | None = None
    if c.matched_insurance_company:
        matched_insurance_company_id = c.matched_insurance_company.id
        matched_insurance_company_name = c.matched_insurance_company.name

    return {
        'id':                   c.id,
        'google_resource_name': c.google_resource_name,
        'display_name':         c.display_name,
        'given_name':           c.given_name,
        'family_name':          c.family_name,
        'organization':         c.organization,
        'photo_url':            c.photo_url,
        'emails':               c.emails or [],
        'phone_numbers':        c.phone_numbers or [],
        'google_address1':      c.google_address1,
        'google_city':          c.google_city,
        'google_province':      c.google_province,
        'google_postal_code':   c.google_postal_code,
        'google_dob':           c.google_dob.isoformat() if c.google_dob else None,
        'synced_at':            c.synced_at.isoformat() if c.synced_at else None,
        'match_status':         c.match_status,
        'match_score':          c.match_score,
        'matched_client_id':    c.matched_client_id,
        'matched_client_name':  matched_client_name,
        'matched_member_id':    matched_member_id,
        'best_candidate_id':    c.best_candidate_id,
        'best_candidate_name':  best_candidate_name,
        'matched_insurance_company_id':   matched_insurance_company_id,
        'matched_insurance_company_name': matched_insurance_company_name,
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@google_contacts_bp.route('/sync', methods=['POST'])
def sync_contacts():
    """
    Fetch all contacts from Google People API and upsert into google_contact table.
    Returns counts of created / updated records.
    """
    user, err = _require_auth()
    if err:
        return err

    if not user.google_calendar_refresh_token:
        return jsonify({'success': False, 'error': 'Google account not connected'}), 400

    try:
        creds = _get_google_credentials(user)
    except _ReauthRequired as exc:
        return jsonify({
            'success': False,
            'error': 'REAUTH_REQUIRED',
            'message': str(exc),
        }), 403

    if not creds:
        return jsonify({'success': False, 'error': 'Google token expired — please reconnect'}), 401

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    page_token = None
    try:
        from googleapiclient.discovery import build

        service = build('people', 'v1', credentials=creds)
        created = 0
        updated = 0
        seen_resource_names: set[str] = set()

        while True:
            kwargs = {
                'resourceName': 'people/me',
                'pageSize': 1000,
                'personFields': 'names,emailAddresses,phoneNumbers,organizations,photos,addresses',
            }
            if page_token:
                kwargs['pageToken'] = page_token

            resp = service.people().connections().list(**kwargs).execute()
            connections = resp.get('connections', [])

            for person in connections:
                resource_name = person.get('resourceName', '')
                if not resource_name:
                    continue
                seen_resource_names.add(resource_name)

                # Extract fields
                names        = person.get('names', [])
                display_name = names[0].get('displayName') if names else None
                given_name   = names[0].get('givenName')   if names else None
                family_name  = names[0].get('familyName')  if names else None

                orgs         = person.get('organizations', [])
                organization = orgs[0].get('name') if orgs else None

                photos   = person.get('photos', [])
                photo_url = photos[0].get('url') if photos else None

                addrs = person.get('addresses', [])
                addr0 = addrs[0] if addrs else {}
                google_address1    = (addr0.get('streetAddress') or addr0.get('formattedValue') or '').split('\n')[0].strip() or None
                google_city        = addr0.get('city') or None
                google_province    = addr0.get('region') or None
                google_postal_code = addr0.get('postalCode') or None

                # Extract birthday (Google returns year/month/day dict; year may be absent)
                google_dob = None
                birthdays = person.get('birthdays', [])
                if birthdays:
                    bday = birthdays[0].get('date', {})
                    y, m_val, d = bday.get('year'), bday.get('month'), bday.get('day')
                    if y and m_val and d:
                        try:
                            from datetime import date as _date
                            google_dob = _date(int(y), int(m_val), int(d))
                        except (ValueError, TypeError):
                            pass

                emails = [
                    {'value': e.get('value', ''), 'type': e.get('type', '')}
                    for e in person.get('emailAddresses', [])
                ]
                phones = [
                    {'value': p.get('value', ''), 'type': p.get('type', '')}
                    for p in person.get('phoneNumbers', [])
                ]

                # Upsert
                existing = models.GoogleContact.query.filter_by(
                    user_id=user.id,
                    google_resource_name=resource_name,
                ).first()

                if existing:
                    existing.display_name      = display_name
                    existing.given_name        = given_name
                    existing.family_name       = family_name
                    existing.organization      = organization
                    existing.photo_url         = photo_url
                    existing.emails            = emails
                    existing.phone_numbers     = phones
                    existing.google_address1    = google_address1
                    existing.google_city        = google_city
                    existing.google_province    = google_province
                    existing.google_postal_code = google_postal_code
                    existing.google_dob         = google_dob
                    existing.synced_at         = now
                    existing.updated_at        = now
                    updated += 1
                    if existing.matched_member_id:
                        linked_member = models.AccountMember.query.get(existing.matched_member_id)
                        if linked_member:
                            _backfill_member_from_google(linked_member, existing)
                else:
                    contact = models.GoogleContact(
                        user_id=user.id,
                        google_resource_name=resource_name,
                        display_name=display_name,
                        given_name=given_name,
                        family_name=family_name,
                        organization=organization,
                        photo_url=photo_url,
                        emails=emails,
                        phone_numbers=phones,
                        google_address1=google_address1,
                        google_city=google_city,
                        google_province=google_province,
                        google_postal_code=google_postal_code,
                        google_dob=google_dob,
                        synced_at=now,
                        match_status='pending',
                        created_at=now,
                        updated_at=now,
                    )
                    db.session.add(contact)
                    created += 1

            page_token = resp.get('nextPageToken')
            if not page_token:
                break

        # This call fetches the full current contact list (no syncToken), so any
        # locally-synced contact not seen this pass has been deleted on Google's side.
        stale = models.GoogleContact.query.filter(
            models.GoogleContact.user_id == user.id,
            ~models.GoogleContact.google_resource_name.in_(seen_resource_names),
        ).all()
        deleted = len(stale)
        unlinked_members = 0
        for contact in stale:
            # Clear google_contact_id on any linked members (matches reject/unlink/delete_contact pattern)
            unlinked_members += models.AccountMember.query.filter_by(
                google_contact_id=contact.id
            ).update({'google_contact_id': None})
            models.InsuranceCompany.query.filter_by(
                google_contact_id=contact.id
            ).update({'google_contact_id': None})
            db.session.delete(contact)

        db.session.commit()
        logger.info(
            'Google contacts sync for user %s: %d created, %d updated, %d deleted, %d members unlinked',
            user.id, created, updated, deleted, unlinked_members,
        )

        return jsonify({
            'success': True,
            'data': {
                'created': created,
                'updated': updated,
                'deleted': deleted,
                'unlinked_members': unlinked_members,
                'total': created + updated,
            },
        })

    except Exception as exc:
        db.session.rollback()
        logger.exception('Google contacts sync failed for user %s', user.id)
        err_str = str(exc)
        if 'invalid_grant' in err_str or 'Token has been expired or revoked' in err_str:
            user.google_calendar_access_token = None
            user.google_calendar_refresh_token = None
            user.google_calendar_token_expiry = None
            try:
                db.session.commit()
            except Exception:
                db.session.rollback()
            return jsonify({
                'success': False,
                'error': 'REAUTH_REQUIRED',
                'message': (
                    'Your Google account connection has expired or been revoked. '
                    'Please go to Account Settings, disconnect your Google account, then reconnect it.'
                ),
            }), 403
        return jsonify({'success': False, 'error': err_str}), 500


@google_contacts_bp.route('/by-member/<int:member_id>', methods=['GET'])
def get_contact_for_member(member_id: int):
    """Return the GoogleContact linked to this specific Member (global — not
    scoped to any one account), or null if none. Used by the standalone
    Member Detail page."""
    user, err = _require_auth()
    if err:
        return err

    contact = models.GoogleContact.query.filter_by(
        user_id=user.id, matched_member_id=member_id
    ).first()
    return jsonify({'success': True, 'data': _contact_to_dict(contact) if contact else None})


@google_contacts_bp.route('/<int:contact_id>/link-member', methods=['POST'])
def link_member(contact_id: int):
    """
    Link a Google contact directly to a Member, independent of any single
    account (used by the global Member Detail page). Body: { member_id }.
    """
    user, err = _require_auth()
    if err:
        return err

    contact = models.GoogleContact.query.filter_by(id=contact_id, user_id=user.id).first()
    if not contact:
        return jsonify({'error': 'Contact not found'}), 404

    body = request.get_json() or {}
    member_id = body.get('member_id')
    if not member_id:
        return jsonify({'error': 'member_id is required'}), 422

    member = models.AccountMember.query.get(member_id)
    if not member:
        return jsonify({'error': 'Member not found'}), 404

    # Clear any previous Google link on that member, and any previous member
    # link on this contact, before establishing the new one.
    models.AccountMember.query.filter(
        models.AccountMember.google_contact_id == contact.id,
        models.AccountMember.id != member.id,
    ).update({'google_contact_id': None})
    member.google_contact_id = contact.id
    contact.matched_member_id = member.id
    contact.match_status = 'approved'
    _backfill_member_from_google(member, contact)

    # Best-effort: keep the legacy matched_client_id display field populated
    # with one of the member's currently-active accounts, if any.
    active_link = (
        models.AccountMemberLink.query
        .filter_by(member_id=member.id)
        .filter(models.AccountMemberLink.end_date.is_(None))
        .first()
    )
    if active_link:
        contact.matched_client_id = active_link.customer_code

    contact.updated_at = datetime.utcnow()
    db.session.commit()

    logger.info(
        'User %s linked Google contact %s directly to member %s',
        user.id, contact.google_resource_name, member.id,
    )
    return jsonify({'success': True, 'data': _contact_to_dict(contact)})


@google_contacts_bp.route('/by-company/<int:company_id>', methods=['GET'])
def get_contact_for_company(company_id: int):
    """Return the GoogleContact linked to this InsuranceCompany, or null."""
    user, err = _require_auth()
    if err:
        return err

    contact = models.GoogleContact.query.filter_by(
        user_id=user.id, matched_insurance_company_id=company_id
    ).first()
    return jsonify({'success': True, 'data': _contact_to_dict(contact) if contact else None})


@google_contacts_bp.route('/<int:contact_id>/link-company', methods=['POST'])
def link_company(contact_id: int):
    """
    Link a Google contact directly to an InsuranceCompany. Body: { company_id }.
    """
    user, err = _require_auth()
    if err:
        return err

    contact = models.GoogleContact.query.filter_by(id=contact_id, user_id=user.id).first()
    if not contact:
        return jsonify({'error': 'Contact not found'}), 404

    body = request.get_json() or {}
    company_id = body.get('company_id')
    if not company_id:
        return jsonify({'error': 'company_id is required'}), 422

    company = models.InsuranceCompany.query.get(company_id)
    if not company:
        return jsonify({'error': 'Insurance company not found'}), 404

    # Clear any previous Google link on that company, and any previous company
    # link on this contact, before establishing the new one.
    models.InsuranceCompany.query.filter(
        models.InsuranceCompany.google_contact_id == contact.id,
        models.InsuranceCompany.id != company.id,
    ).update({'google_contact_id': None})
    company.google_contact_id = contact.id
    contact.matched_insurance_company_id = company.id
    contact.match_status = 'approved'
    contact.updated_at = datetime.utcnow()
    db.session.commit()

    logger.info(
        'User %s linked Google contact %s directly to insurance company %s',
        user.id, contact.google_resource_name, company.id,
    )
    return jsonify({'success': True, 'data': _contact_to_dict(contact)})


@google_contacts_bp.route('/by-client/<string:customer_code>', methods=['GET'])
def get_contacts_for_client(customer_code: str):
    """
    Return all GoogleContact records linked to any AccountMember of this client.
    """
    user, err = _require_auth()
    if err:
        return err

    # All members actively linked to this client that have a google_contact link
    links = (
        db.session.query(models.AccountMemberLink, models.AccountMember)
        .join(models.AccountMember, models.AccountMember.id == models.AccountMemberLink.member_id)
        .filter(
            models.AccountMemberLink.customer_code == customer_code,
            models.AccountMemberLink.end_date.is_(None),
            models.AccountMember.google_contact_id.isnot(None),
        )
        .all()
    )
    members = [m for _link, m in links]
    link_type_by_gc_id = {m.google_contact_id: link.member_type for link, m in links}
    gc_ids = [m.google_contact_id for m in members]
    contacts = (
        models.GoogleContact.query
        .filter(models.GoogleContact.id.in_(gc_ids))
        .order_by(models.GoogleContact.display_name)
        .all()
    ) if gc_ids else []

    # Build member context per contact
    member_map = {m.google_contact_id: m for m in members}
    result = []
    for c in contacts:
        d = _contact_to_dict(c)
        m = member_map.get(c.id)
        d['linked_member_id']   = m.id if m else None
        if m:
            if link_type_by_gc_id.get(c.id) == 'entity':
                d['linked_member_name'] = m.company_name or ''
            else:
                first = (m.first_name or '').strip()
                last  = (m.last_name  or '').strip()
                d['linked_member_name'] = f"{first}{' ' + last if last else ''}".strip()
        else:
            d['linked_member_name'] = None
        result.append(d)

    return jsonify({'success': True, 'data': result})


@google_contacts_bp.route('/', methods=['GET'])
def list_contacts():
    """
    List synced Google contacts for the current user.
    Query params:
      status   — filter by match_status (pending|approved|rejected|all)  default: all
      search   — fuzzy name/email filter
      page     — 1-based page number  (default 1)
      per_page — page size            (default 50, max 200)
    """
    user, err = _require_auth()
    if err:
        return err

    status   = request.args.get('status', 'all')
    search   = request.args.get('search', '').strip().lower()
    sort     = request.args.get('sort', 'name')   # 'name' | 'match_score'
    order    = request.args.get('order', 'asc' if sort == 'name' else 'desc')
    page     = max(1, int(request.args.get('page', 1)))
    per_page = min(200, max(1, int(request.args.get('per_page', 50))))

    q = models.GoogleContact.query.filter_by(user_id=user.id)

    if status != 'all':
        q = q.filter_by(match_status=status)

    if not search:
        if sort == 'match_score':
            score_col = models.GoogleContact.match_score
            q = q.order_by(
                score_col.desc().nullslast() if order == 'desc' else score_col.asc().nullsfirst()
            )
        else:
            q = q.order_by(models.GoogleContact.display_name)

    contacts = q.all()

    if search:
        # Fuzzy relevance search (tolerant of typos/one-letter-off queries)
        # instead of a strict ILIKE substring filter — see _contact_search_score.
        scored = [(c, _contact_search_score(c, search)) for c in contacts]
        contacts = [c for c, score in sorted(scored, key=lambda x: x[1], reverse=True) if score >= 0.55]

    total = len(contacts)
    start = (page - 1) * per_page
    page_contacts = contacts[start: start + per_page]

    return jsonify({
        'success': True,
        'data': {
            'contacts': [_contact_to_dict(c) for c in page_contacts],
            'total': total,
            'page': page,
            'per_page': per_page,
        },
    })


@google_contacts_bp.route('/<int:contact_id>/matches', methods=['GET'])
def get_matches(contact_id: int):
    """Return fuzzy-match client candidates for a single Google contact."""
    user, err = _require_auth()
    if err:
        return err

    contact = models.GoogleContact.query.filter_by(id=contact_id, user_id=user.id).first()
    if not contact:
        return jsonify({'error': 'Contact not found'}), 404

    candidates = _fuzzy_match_clients(contact)

    # Store the best score AND best candidate on the record (for display in list)
    if candidates:
        best = candidates[0]
        if contact.match_score != best['score']:
            contact.match_score = best['score']
        if contact.best_candidate_id != best['customer_code']:
            contact.best_candidate_id = best['customer_code']
        db.session.commit()

    return jsonify({'success': True, 'data': candidates})


@google_contacts_bp.route('/<int:contact_id>/approve', methods=['POST'])
def approve_match(contact_id: int):
    """
    Approve a match between a Google contact and a Client.
    Body: { customer_code: "123456" }
    """
    user, err = _require_auth()
    if err:
        return err

    contact = models.GoogleContact.query.filter_by(id=contact_id, user_id=user.id).first()
    if not contact:
        return jsonify({'error': 'Contact not found'}), 404

    body = request.get_json() or {}
    customer_code = body.get('customer_code', '').strip()
    if not customer_code:
        return jsonify({'error': 'customer_code is required'}), 422

    client = models.Account.query.filter_by(customer_code=customer_code).first()
    if not client:
        return jsonify({'error': 'Client not found'}), 404

    body2 = request.get_json() or {}
    member_id = body2.get('member_id')  # optional: link to specific member

    # Find or fall back to primary insured member of the client (via the
    # active AccountMemberLink — AccountMember.customer_code/is_primary are
    # deprecated and no longer authoritative).
    member: models.AccountMember | None = None
    if member_id:
        active_link = models.AccountMemberLink.query.filter_by(
            customer_code=customer_code, member_id=member_id
        ).filter(models.AccountMemberLink.end_date.is_(None)).first()
        if active_link:
            member = models.AccountMember.query.get(member_id)
    if not member:
        primary_link = (
            models.AccountMemberLink.query
            .filter_by(customer_code=customer_code, is_primary=True)
            .filter(models.AccountMemberLink.end_date.is_(None))
            .first()
            or models.AccountMemberLink.query
            .filter_by(customer_code=customer_code)
            .filter(models.AccountMemberLink.end_date.is_(None))
            .order_by(models.AccountMemberLink.id)
            .first()
        )
        if primary_link:
            member = models.AccountMember.query.get(primary_link.member_id)

    if member:
        # Clear any previous Google link on that member
        models.AccountMember.query.filter(
            models.AccountMember.google_contact_id == contact.id,
            models.AccountMember.id != member.id,
        ).update({'google_contact_id': None})
        member.google_contact_id = contact.id
        contact.matched_member_id = member.id
        _backfill_member_from_google(member, contact)

    contact.matched_client_id = customer_code  # keep for backward-compat display
    contact.match_status      = 'approved'
    contact.updated_at        = datetime.utcnow()

    db.session.commit()

    logger.info(
        'User %s approved Google contact %s → client %s member %s',
        user.id, contact.google_resource_name, customer_code,
        member.id if member else None,
    )
    return jsonify({'success': True, 'data': _contact_to_dict(contact)})


@google_contacts_bp.route('/<int:contact_id>/reject', methods=['POST'])
def reject_match(contact_id: int):
    """Mark a Google contact as rejected (no matching client)."""
    user, err = _require_auth()
    if err:
        return err

    contact = models.GoogleContact.query.filter_by(id=contact_id, user_id=user.id).first()
    if not contact:
        return jsonify({'error': 'Contact not found'}), 404

    contact.match_status       = 'rejected'
    contact.matched_client_id  = None
    contact.matched_member_id  = None
    contact.updated_at         = datetime.utcnow()
    # Clear google_contact_id on any linked members
    models.AccountMember.query.filter_by(google_contact_id=contact.id).update({'google_contact_id': None})
    db.session.commit()

    return jsonify({'success': True, 'data': _contact_to_dict(contact)})


@google_contacts_bp.route('/<int:contact_id>/reset', methods=['POST'])
def reset_match(contact_id: int):
    """Reset a contact back to pending (undo reject or un-link an approved match)."""
    user, err = _require_auth()
    if err:
        return err

    contact = models.GoogleContact.query.filter_by(id=contact_id, user_id=user.id).first()
    if not contact:
        return jsonify({'error': 'Contact not found'}), 404

    contact.match_status       = 'pending'
    contact.matched_client_id  = None
    contact.matched_member_id  = None
    contact.updated_at         = datetime.utcnow()
    # Clear google_contact_id on any linked members
    models.AccountMember.query.filter_by(google_contact_id=contact.id).update({'google_contact_id': None})
    db.session.commit()

    return jsonify({'success': True, 'data': _contact_to_dict(contact)})


@google_contacts_bp.route('/<int:contact_id>/unlink', methods=['POST'])
def unlink_member(contact_id: int):
    """
    Unlink a Google contact from its matched AccountMember or InsuranceCompany.
    Resets match_status to pending.
    """
    user, err = _require_auth()
    if err:
        return err

    contact = models.GoogleContact.query.filter_by(id=contact_id, user_id=user.id).first()
    if not contact:
        return jsonify({'error': 'Contact not found'}), 404

    # Clear google_contact_id on all linked members / insurance companies
    models.AccountMember.query.filter_by(google_contact_id=contact.id).update({'google_contact_id': None})
    models.InsuranceCompany.query.filter_by(google_contact_id=contact.id).update({'google_contact_id': None})

    contact.matched_client_id = None
    contact.matched_member_id = None
    contact.matched_insurance_company_id = None
    contact.match_status      = 'pending'
    contact.updated_at        = datetime.utcnow()
    db.session.commit()
    return jsonify({'success': True, 'data': _contact_to_dict(contact)})


@google_contacts_bp.route('/<int:contact_id>', methods=['DELETE'])
def delete_contact(contact_id: int):
    """Remove a synced Google contact record."""
    user, err = _require_auth()
    if err:
        return err

    contact = models.GoogleContact.query.filter_by(id=contact_id, user_id=user.id).first()
    if not contact:
        return jsonify({'error': 'Contact not found'}), 404

    db.session.delete(contact)
    db.session.commit()
    return jsonify({'success': True})


@google_contacts_bp.route('/<int:contact_id>/sync-update', methods=['PUT'])
def sync_update(contact_id: int):
    """
    Update the matched app Client record and/or the linked Google contact.

    Body: {
      update_app:    bool,   // default true
      update_google: bool,   // default false
      app: {
        first_name, last_name, company_name, contact,
        emails: [{type, email}], phones: [{type, number}]
      },
      google: {
        given_name, family_name, organization,
        emails: [{value, type}], phones: [{value, type}]
      }
    }
    """
    user, err = _require_auth()
    if err:
        return err

    contact = models.GoogleContact.query.filter_by(id=contact_id, user_id=user.id).first()
    if not contact:
        return jsonify({'error': 'Contact not found'}), 404

    if contact.match_status != 'approved' or not contact.matched_client_id:
        return jsonify({'error': 'Contact is not linked to a client'}), 400

    client = models.Account.query.filter_by(customer_code=contact.matched_client_id).first()
    if not client:
        return jsonify({'error': 'Linked client not found'}), 404

    # The specific member this contact is linked to (may be None for legacy links)
    member: models.AccountMember | None = contact.matched_member

    # For personal clients without an explicitly linked member, fall back to primary insured
    if not member and client.customer_type == 'personal':
        primary_link = (
            models.AccountMemberLink.query
            .filter_by(customer_code=client.customer_code, member_type='insured', is_primary=True)
            .filter(models.AccountMemberLink.end_date.is_(None))
            .first()
        )
        if primary_link:
            member = models.AccountMember.query.get(primary_link.member_id)

    body = request.get_json() or {}
    update_app    = body.get('update_app', True)
    update_google = body.get('update_google', False)
    app_data      = body.get('app', {})
    google_data   = body.get('google', {})

    result = {'app_updated': False, 'google_updated': False}

    # ── Update app client ────────────────────────────────────────────────────
    if update_app and app_data:
        # Update the matched member's personal data
        if member:
            for field in ('first_name', 'last_name'):
                if field in app_data:
                    setattr(member, field, app_data[field] or None)
            if 'dob' in app_data:
                raw_dob = app_data['dob']
                if raw_dob:
                    try:
                        from datetime import date as _date
                        member.dob = _date.fromisoformat(str(raw_dob))
                    except (ValueError, TypeError):
                        pass
                else:
                    member.dob = None
            if 'emails' in app_data:
                member.emails = [
                    {'type': e.get('type', 'personal'), 'email': e.get('email', '')}
                    for e in (app_data['emails'] or []) if e.get('email')
                ]
            if 'phones' in app_data:
                member.phones = [
                    {'type': p.get('type', 'mobile'), 'number': p.get('number', '')}
                    for p in (app_data['phones'] or []) if p.get('number')
                ]

        # Update account-level address and company info on Client
        for field in ('company_name', 'address1', 'city', 'province', 'postal_code'):
            if field in app_data:
                setattr(client, field, app_data[field] or None)

        # Mirror address fields into member.addresses so the sync dialog reads
        # the updated value next time (it prefers member.addresses over client flat fields)
        addr_fields = ('address1', 'city', 'province', 'postal_code')
        if member and any(f in app_data for f in addr_fields):
            existing = list(member.addresses or [])
            primary_idx = next((i for i, a in enumerate(existing) if a.get('is_primary')), 0)
            entry = dict(existing[primary_idx]) if existing else {
                'type': 'mailing', 'is_primary': True, 'address2': None,
            }
            for f in addr_fields:
                if f in app_data:
                    entry[f] = app_data[f] or None
            if existing:
                existing[primary_idx] = entry
                member.addresses = existing
            else:
                member.addresses = [entry]

        # Account-level emails/phones only when there's no linked member
        # (for commercial clients with a linked member, emails/phones live on the member, not the client)
        if not member:
            if 'emails' in app_data:
                client.emails = [
                    {'type': e.get('type', 'personal'), 'email': e.get('email', '')}
                    for e in (app_data['emails'] or []) if e.get('email')
                ]
            if 'phones' in app_data:
                client.phones = [
                    {'type': p.get('type', 'mobile'), 'number': p.get('number', '')}
                    for p in (app_data['phones'] or []) if p.get('number')
                ]

        # Rebuild display name from members
        from .account_members import _auto_name
        new_name = _auto_name(client)
        if new_name:
            client.name = new_name

        # Increment version for optimistic-lock consumers
        client._version = (client._version or 1) + 1
        db.session.commit()
        result['app_updated'] = True
        logger.info('sync_update: client %s updated by user %s', client.customer_code, user.id)

    # ── Update Google contact ────────────────────────────────────────────────
    if update_google and google_data:
        try:
            creds = _get_google_credentials(user)
        except _ReauthRequired as exc:
            return jsonify({
                'success': False,
                'error': 'REAUTH_REQUIRED',
                'message': str(exc),
            }), 403

        if not creds:
            return jsonify({
                'success': False,
                'error': 'Google token expired — please reconnect',
            }), 401

        try:
            from googleapiclient.discovery import build

            service       = build('people', 'v1', credentials=creds)
            resource_name = contact.google_resource_name

            # Fetch current person to get etag (required for updateContact)
            person = service.people().get(
                resourceName=resource_name,
                personFields='metadata,names,emailAddresses,phoneNumbers,organizations,addresses',
            ).execute()
            etag = person.get('etag', '')

            update_body   = {'etag': etag, 'resourceName': resource_name}
            update_fields = []

            if 'given_name' in google_data or 'family_name' in google_data:
                given  = (google_data.get('given_name')  or '').strip()
                family = (google_data.get('family_name') or '').strip()
                display = f'{given} {family}'.strip() or google_data.get('organization', '') or ''
                update_body['names'] = [{'givenName': given, 'familyName': family, 'displayName': display}]
                update_fields.append('names')

            if 'organization' in google_data:
                org = (google_data.get('organization') or '').strip()
                update_body['organizations'] = [{'name': org, 'type': 'work'}]
                update_fields.append('organizations')

            if 'emails' in google_data:
                update_body['emailAddresses'] = [
                    {'value': e.get('value', ''), 'type': e.get('type', 'other')}
                    for e in (google_data['emails'] or []) if e.get('value')
                ]
                update_fields.append('emailAddresses')

            if 'phones' in google_data:
                update_body['phoneNumbers'] = [
                    {'value': p.get('value', ''), 'type': p.get('type', 'other')}
                    for p in (google_data['phones'] or []) if p.get('value')
                ]
                update_fields.append('phoneNumbers')

            if any(k in google_data for k in ('address1', 'city', 'province', 'postal_code')):
                street = (google_data.get('address1') or '').strip()
                city   = (google_data.get('city')     or '').strip()
                region = (google_data.get('province') or '').strip()
                postal = (google_data.get('postal_code') or '').strip()
                update_body['addresses'] = [{
                    'streetAddress': street,
                    'city':          city,
                    'region':        region,
                    'postalCode':    postal,
                    'type':          'home',
                    'formattedValue': ', '.join(p for p in [street, city, region, postal] if p),
                }]
                update_fields.append('addresses')

            if update_fields:
                service.people().updateContact(
                    resourceName=resource_name,
                    updatePersonFields=','.join(update_fields),
                    body=update_body,
                ).execute()

                # Mirror the changes to our local google_contact row
                if 'names' in update_body:
                    n = update_body['names'][0]
                    contact.given_name   = n.get('givenName', '')
                    contact.family_name  = n.get('familyName', '')
                    contact.display_name = n.get('displayName', '')
                if 'organizations' in update_body:
                    contact.organization = update_body['organizations'][0].get('name', '')
                if 'emailAddresses' in update_body:
                    contact.emails = [
                        {'value': e['value'], 'type': e.get('type', '')}
                        for e in update_body['emailAddresses']
                    ]
                if 'phoneNumbers' in update_body:
                    contact.phone_numbers = [
                        {'value': p['value'], 'type': p.get('type', '')}
                        for p in update_body['phoneNumbers']
                    ]
                if 'addresses' in update_body:
                    a = update_body['addresses'][0]
                    contact.google_address1    = a.get('streetAddress') or None
                    contact.google_city        = a.get('city') or None
                    contact.google_province    = a.get('region') or None
                    contact.google_postal_code = a.get('postalCode') or None
                contact.updated_at = datetime.utcnow()
                db.session.commit()

            result['google_updated'] = True
            logger.info('sync_update: Google contact %s updated by user %s', resource_name, user.id)

        except Exception as exc:
            db.session.rollback()
            logger.exception('sync_update: Google People API call failed for contact %s', contact_id)
            err_str = str(exc)
            if 'invalid_grant' in err_str or 'Token has been expired or revoked' in err_str:
                # Clear the revoked token so the user is prompted to reconnect
                user.google_calendar_access_token = None
                user.google_calendar_refresh_token = None
                user.google_calendar_token_expiry = None
                try:
                    db.session.commit()
                except Exception:
                    db.session.rollback()
                return jsonify({
                    'success': False,
                    'error': 'REAUTH_REQUIRED',
                    'message': (
                        'Your Google account connection has expired or been revoked. '
                        'Please go to Account Settings, disconnect your Google account, then reconnect it.'
                    ),
                }), 403
            if any(kw in err_str for kw in ('403', 'PERMISSION_DENIED', 'insufficient', 'forbidden')):
                return jsonify({
                    'success': False,
                    'error': 'INSUFFICIENT_SCOPE',
                    'message': (
                        'Google account needs re-authorization with contacts write permission. '
                        'Please disconnect and reconnect your Google account.'
                    ),
                }), 403
            return jsonify({'success': False, 'error': err_str}), 500

    return jsonify({
        'success': True,
        'data': {
            **result,
            'contact': _contact_to_dict(contact),
        },
    })


@google_contacts_bp.route('/create-and-link', methods=['POST'])
def create_and_link():
    """
    Create a new Google Contact via the People API and immediately link it to an
    AccountMember.

    Body: {
      member_id:   int,           // required — AccountMember to link
      given_name:  str | null,
      family_name: str | null,
      phones:      [{value, type}],  // optional
      emails:      [{value, type}],  // optional
    }

    Returns the created GoogleContact record (same shape as _contact_to_dict).
    """
    user, err = _require_auth()
    if err:
        return err

    body = request.get_json() or {}
    member_id = body.get('member_id')
    if not member_id:
        return jsonify({'error': 'member_id is required'}), 400

    member = models.AccountMember.query.get(member_id)
    if not member:
        return jsonify({'error': 'Member not found'}), 404

    # Auth check: the member must have an active account link; any authenticated user may create.
    # A Member can be linked to multiple accounts now — prefer the primary link.
    active_link = (
        models.AccountMemberLink.query
        .filter_by(member_id=member_id)
        .filter(models.AccountMemberLink.end_date.is_(None))
        .order_by(models.AccountMemberLink.is_primary.desc(), models.AccountMemberLink.created_at)
        .first()
    )
    if not active_link:
        return jsonify({'error': 'Member is not linked to any account'}), 404
    client = models.Account.query.filter_by(customer_code=active_link.customer_code).first()
    if not client:
        return jsonify({'error': 'Client not found'}), 404

    # Get Google credentials
    try:
        creds = _get_google_credentials(user)
    except _ReauthRequired as exc:
        return jsonify({'success': False, 'error': 'REAUTH_REQUIRED', 'message': str(exc)}), 403

    if not creds:
        return jsonify({'success': False, 'error': 'Google account not connected or token expired'}), 401

    given_name  = (body.get('given_name')  or '').strip() or None
    family_name = (body.get('family_name') or '').strip() or None
    phones_raw  = body.get('phones') or []
    emails_raw  = body.get('emails') or []

    display_name = ' '.join(p for p in [given_name, family_name] if p).strip()

    try:
        from googleapiclient.discovery import build

        service = build('people', 'v1', credentials=creds)

        person_body: dict = {}

        # Names
        if given_name or family_name:
            person_body['names'] = [{
                'givenName':   given_name  or '',
                'familyName':  family_name or '',
                'displayName': display_name,
            }]

        # Phones
        if phones_raw:
            person_body['phoneNumbers'] = [
                {'value': p.get('value', ''), 'type': p.get('type', 'mobile')}
                for p in phones_raw if p.get('value')
            ]

        # Emails
        if emails_raw:
            person_body['emailAddresses'] = [
                {'value': e.get('value', ''), 'type': e.get('type', 'personal')}
                for e in emails_raw if e.get('value')
            ]

        created_person = service.people().createContact(body=person_body).execute()

        resource_name = created_person.get('resourceName', '')

        # Build normalised phone/email lists for storage
        stored_phones = [
            {'value': p.get('value', ''), 'type': p.get('type', '')}
            for p in phones_raw if p.get('value')
        ]
        stored_emails = [
            {'value': e.get('value', ''), 'type': e.get('type', '')}
            for e in emails_raw if e.get('value')
        ]

        now = datetime.now(timezone.utc).replace(tzinfo=None)

        # Upsert GoogleContact row
        gc = models.GoogleContact.query.filter_by(
            google_resource_name=resource_name,
            user_id=user.id,
        ).first()

        if gc is None:
            gc = models.GoogleContact(
                google_resource_name=resource_name,
                user_id=user.id,
            )
            db.session.add(gc)

        gc.display_name   = display_name or None
        gc.given_name     = given_name
        gc.family_name    = family_name
        gc.phone_numbers  = stored_phones
        gc.emails         = stored_emails
        gc.synced_at      = now
        gc.match_status   = 'approved'
        gc.match_score    = 1.0
        gc.matched_client_id = client.customer_code
        gc.matched_member_id = member.id
        gc.best_candidate_id = client.customer_code

        db.session.flush()

        # Link member back to this contact
        member.google_contact_id = gc.id
        _backfill_member_from_google(member, gc)

        db.session.commit()

        logger.info(
            'create_and_link: created Google contact %s and linked to member %s (client %s) by user %s',
            resource_name, member.id, client.customer_code, user.id,
        )

        return jsonify({'success': True, 'data': _contact_to_dict(gc)})

    except Exception as exc:
        db.session.rollback()
        logger.exception('create_and_link: People API error for user %s', user.id)
        err_str = str(exc)
        if 'invalid_grant' in err_str or 'Token has been expired or revoked' in err_str:
            user.google_calendar_access_token  = None
            user.google_calendar_refresh_token = None
            user.google_calendar_token_expiry  = None
            try:
                db.session.commit()
            except Exception:
                db.session.rollback()
            return jsonify({
                'success': False,
                'error': 'REAUTH_REQUIRED',
                'message': (
                    'Your Google account connection has expired. '
                    'Please disconnect and reconnect your Google account.'
                ),
            }), 403
        return jsonify({'success': False, 'error': str(exc)}), 500


@google_contacts_bp.route('/create-and-link-company', methods=['POST'])
def create_and_link_company():
    """
    Create a new Google Contact via the People API for an InsuranceCompany and
    immediately link it.

    Body: {
      company_id: int,               // required — InsuranceCompany to link
      phones:     [{value, type}],   // optional
      emails:     [{value, type}],   // optional
    }

    Returns the created GoogleContact record (same shape as _contact_to_dict).
    """
    user, err = _require_auth()
    if err:
        return err

    body = request.get_json() or {}
    company_id = body.get('company_id')
    if not company_id:
        return jsonify({'error': 'company_id is required'}), 400

    company = models.InsuranceCompany.query.get(company_id)
    if not company:
        return jsonify({'error': 'Insurance company not found'}), 404

    try:
        creds = _get_google_credentials(user)
    except _ReauthRequired as exc:
        return jsonify({'success': False, 'error': 'REAUTH_REQUIRED', 'message': str(exc)}), 403

    if not creds:
        return jsonify({'success': False, 'error': 'Google account not connected or token expired'}), 401

    phones_raw = body.get('phones') or []
    emails_raw = body.get('emails') or []

    try:
        from googleapiclient.discovery import build

        service = build('people', 'v1', credentials=creds)

        person_body: dict = {'organizations': [{'name': company.name}]}

        if phones_raw:
            person_body['phoneNumbers'] = [
                {'value': p.get('value', ''), 'type': p.get('type', 'work')}
                for p in phones_raw if p.get('value')
            ]

        if emails_raw:
            person_body['emailAddresses'] = [
                {'value': e.get('value', ''), 'type': e.get('type', 'work')}
                for e in emails_raw if e.get('value')
            ]

        created_person = service.people().createContact(body=person_body).execute()
        resource_name = created_person.get('resourceName', '')

        stored_phones = [
            {'value': p.get('value', ''), 'type': p.get('type', '')}
            for p in phones_raw if p.get('value')
        ]
        stored_emails = [
            {'value': e.get('value', ''), 'type': e.get('type', '')}
            for e in emails_raw if e.get('value')
        ]

        now = datetime.now(timezone.utc).replace(tzinfo=None)

        gc = models.GoogleContact(
            google_resource_name=resource_name,
            user_id=user.id,
            display_name=company.name,
            organization=company.name,
            phone_numbers=stored_phones,
            emails=stored_emails,
            synced_at=now,
            match_status='approved',
            match_score=1.0,
        )
        db.session.add(gc)
        db.session.flush()

        # Clear any previous Google link on this company before establishing the new one
        models.InsuranceCompany.query.filter(
            models.InsuranceCompany.google_contact_id.isnot(None),
            models.InsuranceCompany.id == company.id,
        ).update({'google_contact_id': None})
        company.google_contact_id = gc.id
        gc.matched_insurance_company_id = company.id

        db.session.commit()

        logger.info(
            'create_and_link_company: created Google contact %s and linked to company %s by user %s',
            resource_name, company.id, user.id,
        )

        return jsonify({'success': True, 'data': _contact_to_dict(gc)})

    except Exception as exc:
        db.session.rollback()
        logger.exception('create_and_link_company: People API error for user %s', user.id)
        err_str = str(exc)
        if 'invalid_grant' in err_str or 'Token has been expired or revoked' in err_str:
            user.google_calendar_access_token  = None
            user.google_calendar_refresh_token = None
            user.google_calendar_token_expiry  = None
            try:
                db.session.commit()
            except Exception:
                db.session.rollback()
            return jsonify({
                'success': False,
                'error': 'REAUTH_REQUIRED',
                'message': (
                    'Your Google account connection has expired. '
                    'Please disconnect and reconnect your Google account.'
                ),
            }), 403
        return jsonify({'success': False, 'error': str(exc)}), 500

