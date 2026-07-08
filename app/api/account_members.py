"""
Account Members API — CRUD for AccountMember records.

Routes (registered under api_bp):
  GET    /clients/<code>/members             — list members
  POST   /clients/<code>/members             — create member
  PUT    /clients/<code>/members/<id>        — update member
  DELETE /clients/<code>/members/<id>        — delete member

  GET    /member-relationship-types          — list all active types
  POST   /member-relationship-types          — create (admin)
  PUT    /member-relationship-types/<id>     — update (admin)
  DELETE /member-relationship-types/<id>     — delete (admin)
"""

from flask import Blueprint, jsonify, request
from marshmallow import ValidationError
from pathlib import Path
from app.extensions import db
from app.utils.document_service import DocumentService
import models
from .schemas import AccountMemberSchema, MemberRelationshipTypeSchema

member_bp = Blueprint('account_members', __name__)

_member_schema  = AccountMemberSchema()
_members_schema = AccountMemberSchema(many=True)
_mrt_schema     = MemberRelationshipTypeSchema()
_mrts_schema    = MemberRelationshipTypeSchema(many=True)


# ── Helpers ──────────────────────────────────────────────────────────────────

def _auto_name(client: models.Client) -> str:
    """Generate display name from members that *define* this account's identity.

    Personal / farm accounts
    ------------------------
    Name = all member_type='insured' members joined with ' & ', primary first.
    member_type='contact' are dependents (kids, other household members) and do
    NOT contribute to the account name — they have their own accounts if needed.

    Commercial accounts
    -------------------
    Name = entity member's company_name (the incorporated/registered name).
    """
    if client.customer_type == 'commercial':
        entity = (
            models.AccountMember.query
            .filter_by(customer_code=client.customer_code, member_type='entity')
            .order_by(models.AccountMember.is_primary.desc(), models.AccountMember.id)
            .first()
        )
        if entity and entity.company_name:
            return entity.company_name.strip()
        return (client.name or '').strip()

    # Personal / farm: insured members only (contacts are dependents, not account identifiers)
    members = (
        models.AccountMember.query
        .filter_by(customer_code=client.customer_code, member_type='insured')
        .order_by(models.AccountMember.is_primary.desc(), models.AccountMember.id)
        .all()
    )
    if not members:
        return (client.name or '').strip()

    parts = []
    for m in members:
        fn = (m.first_name or '').strip()
        ln = (m.last_name or '').strip()
        full = f"{fn} {ln}".strip() if ln else fn
        if full:
            parts.append(full)
    return ' & '.join(parts) if parts else (client.name or '').strip()


def _sync_client_name(client: models.Client) -> str | None:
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


def _sync_client_address(client: models.Client) -> None:
    """Mirror the primary member's primary address back to Client flat address fields."""
    if client.customer_type == 'commercial':
        source = (
            models.AccountMember.query
            .filter_by(customer_code=client.customer_code, member_type='entity')
            .first()
        )
    else:
        source = (
            models.AccountMember.query
            .filter_by(customer_code=client.customer_code, member_type='insured', is_primary=True)
            .first()
        )
    if not source:
        return
    addrs = source.addresses or []
    addr = next((a for a in addrs if a.get('is_primary')), addrs[0] if addrs else None)
    if not addr:
        return
    if addr.get('address1'):
        client.address1    = addr['address1']
        client.address     = addr['address1']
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
    """Global member search across all accounts.

    Query params:
      q        — search string (min 2 chars); matched against first_name, last_name,
                 company_name, phones JSON text, emails JSON text
      type     — optional filter: 'insured' | 'contact' | 'entity'
      limit    — max results (default 20, max 50)

    Response items include a `client` sub-object with customer_code, name, customer_type.
    """
    import sqlalchemy as sa

    q = (request.args.get('q') or '').strip()
    member_type_filter = request.args.get('type')
    limit = min(int(request.args.get('limit', 20)), 50)

    if len(q) < 2:
        return jsonify({'success': True, 'data': []})

    term = f'%{q}%'

    query = (
        models.AccountMember.query
        .join(models.Client, models.AccountMember.customer_code == models.Client.customer_code)
        .filter(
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
        .order_by(
            models.AccountMember.is_primary.desc(),
            models.AccountMember.last_name,
            models.AccountMember.first_name,
        )
    )

    if member_type_filter in ('insured', 'contact', 'entity'):
        query = query.filter(models.AccountMember.member_type == member_type_filter)

    members = query.limit(limit).all()

    results = []
    for m in members:
        d = _member_schema.dump(m)
        # Attach a lightweight client summary so the UI can show which account they belong to
        c = m.client
        d['client'] = {
            'customer_code': c.customer_code,
            'name': c.name,
            'customer_type': c.customer_type,
            'active': c.active,
        } if c else None
        results.append(d)

    return jsonify({'success': True, 'data': results})


# ── Member CRUD ───────────────────────────────────────────────────────────────

@member_bp.route('/clients/<string:customer_code>/members', methods=['GET'])
def list_members(customer_code: str):
    models.Client.query.get_or_404(customer_code)
    members = (
        models.AccountMember.query
        .filter_by(customer_code=customer_code)
        .order_by(models.AccountMember.is_primary.desc(), models.AccountMember.created_at)
        .all()
    )
    return jsonify({'success': True, 'data': _members_schema.dump(members)})


@member_bp.route('/clients/<string:customer_code>/members', methods=['POST'])
def create_member(customer_code: str):
    client = models.Client.query.get_or_404(customer_code)
    try:
        member = _member_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    member.customer_code = customer_code

    # If marking primary, demote all others of same member_type
    if member.is_primary:
        models.AccountMember.query.filter_by(
            customer_code=customer_code,
            member_type=member.member_type,
            is_primary=True,
        ).update({'is_primary': False})

    db.session.add(member)
    db.session.flush()  # get id before name sync

    old_name = _sync_client_name(client)
    _sync_client_address(client)
    db.session.commit()
    _rename_client_dir_if_changed(client.customer_code, old_name, client.name)
    return jsonify({'success': True, 'data': _member_schema.dump(member)}), 201


@member_bp.route('/clients/<string:customer_code>/members/<int:member_id>', methods=['PUT'])
def update_member(customer_code: str, member_id: int):
    client = models.Client.query.get_or_404(customer_code)
    member = models.AccountMember.query.filter_by(
        id=member_id, customer_code=customer_code
    ).first_or_404()

    try:
        updated = _member_schema.load(
            request.get_json() or {}, instance=member, partial=True
        )
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    if updated.is_primary:
        models.AccountMember.query.filter(
            models.AccountMember.customer_code == customer_code,
            models.AccountMember.member_type   == updated.member_type,
            models.AccountMember.id            != member_id,
            models.AccountMember.is_primary    == True,  # noqa: E712
        ).update({'is_primary': False})

    old_name = _sync_client_name(client)
    _sync_client_address(client)
    db.session.commit()
    _rename_client_dir_if_changed(client.customer_code, old_name, client.name)
    return jsonify({'success': True, 'data': _member_schema.dump(updated)})


@member_bp.route('/clients/<string:customer_code>/members/<int:member_id>', methods=['DELETE'])
def delete_member(customer_code: str, member_id: int):
    client = models.Client.query.get_or_404(customer_code)
    member = models.AccountMember.query.filter_by(
        id=member_id, customer_code=customer_code
    ).first_or_404()

    db.session.delete(member)
    db.session.flush()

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
    try:
        rtype = _mrt_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    db.session.add(rtype)
    db.session.commit()
    return jsonify({'success': True, 'data': _mrt_schema.dump(rtype)}), 201


@member_bp.route('/member-relationship-types/<int:type_id>', methods=['PUT'])
def update_relationship_type(type_id: int):
    rtype = models.MemberRelationshipType.query.get_or_404(type_id)
    try:
        updated = _mrt_schema.load(request.get_json() or {}, instance=rtype, partial=True)
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    db.session.commit()
    return jsonify({'success': True, 'data': _mrt_schema.dump(updated)})


@member_bp.route('/member-relationship-types/<int:type_id>', methods=['DELETE'])
def delete_relationship_type(type_id: int):
    rtype = models.MemberRelationshipType.query.get_or_404(type_id)
    db.session.delete(rtype)
    db.session.commit()
    return '', 204
