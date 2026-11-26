"""DEPRECATED(modernization): Replaced by ``app/routers/crm.py`` (FastAPI) and ``app/services/crm/search_service.py``."""
from flask import jsonify, request
from sqlalchemy.orm import selectinload
from app.extensions import db, limiter
from . import api_bp
from .utils import apply_account_visibility
from app.auth import get_current_user
import models
import re as _re
import sqlalchemy as sa


def _member_primary_value(entries, key: str) -> str | None:
    if not isinstance(entries, list):
        return None
    for item in entries:
        if isinstance(item, dict) and item.get('is_primary') and item.get(key):
            return str(item[key])
    for item in entries:
        if isinstance(item, dict) and item.get(key):
            return str(item[key])
    return None


def _member_display_name(member: models.AccountMember) -> str:
    if member.primary_member_type == 'entity' and member.company_name:
        return member.company_name
    parts = [p for p in (member.first_name, member.last_name) if p]
    if parts:
        return ' '.join(parts)
    if member.company_name:
        return member.company_name
    return '(unnamed)'


@api_bp.route('/search', methods=['GET'])
@limiter.limit('200 per hour')
def global_search():
    """
    Multi-entity global search.

    Query Parameters:
    - q (string, required): Search query (min 2 chars)

    Response:
    {
      "clients":  [{"type": "client", "customer_code", "name", "phone", "city", "province"}],
      "members":  [{"type": "member", "id", "name", "member_type", "phone", "email", "account_names"}],
      "policies": [{"type": "policy", "id", "policy_number", "customer_code", "client_name",
                    "line_of_business", "insurance_company", "is_active"}]
    }
    """
    query = request.args.get('q', '').strip()
    if not query or len(query) < 2:
        return jsonify({'clients': [], 'members': [], 'policies': []})

    search_term = f'%{query}%'
    digits_only = _re.sub(r'\D', '', query)

    # ── Clients ──────────────────────────────────────────────────────────────
    normalized_phone = sa.func.replace(
        sa.func.replace(
            sa.func.replace(
                sa.func.replace(sa.cast(models.Account.phones, sa.Text), '-', ''),
            ' ', ''),
        '(', ''),
    ')', '')

    client_rows = (
        apply_account_visibility(models.Account.query, get_current_user())
        .filter(
            sa.or_(
                models.Account.name.ilike(search_term),
                models.Account.customer_code.ilike(search_term),
                sa.cast(models.Account.phones, sa.Text).ilike(search_term),
                sa.cast(models.Account.emails, sa.Text).ilike(search_term),
                *([normalized_phone.ilike(f'%{digits_only}%')] if len(digits_only) >= 4 else []),
            )
        )
        .limit(4)
        .all()
    )

    # ── Members ──────────────────────────────────────────────────────────────
    normalized_member_phone = sa.func.replace(
        sa.func.replace(
            sa.func.replace(
                sa.func.replace(sa.cast(models.AccountMember.phones, sa.Text), '-', ''),
            ' ', ''),
        '(', ''),
    ')', '')

    member_rows = (
        models.AccountMember.query
        .filter(
            sa.or_(
                models.AccountMember.first_name.ilike(search_term),
                models.AccountMember.last_name.ilike(search_term),
                models.AccountMember.company_name.ilike(search_term),
                sa.func.concat(
                    sa.func.coalesce(models.AccountMember.first_name, ''),
                    ' ',
                    sa.func.coalesce(models.AccountMember.last_name, ''),
                ).ilike(search_term),
                sa.cast(models.AccountMember.phones, sa.Text).ilike(search_term),
                sa.cast(models.AccountMember.emails, sa.Text).ilike(search_term),
                *([normalized_member_phone.ilike(f'%{digits_only}%')] if len(digits_only) >= 4 else []),
            )
        )
        .order_by(models.AccountMember.last_name, models.AccountMember.first_name)
        .options(
            selectinload(models.AccountMember.account_links)
            .selectinload(models.AccountMemberLink.client)
        )
        .limit(4)
        .all()
    )

    # ── Policies ─────────────────────────────────────────────────────────────
    policy_rows = (
        models.PolicyTerm.query
        .options(
            db.joinedload(models.PolicyTerm.line_of_business_rel),
            db.joinedload(models.PolicyTerm.insurance_company_rel),
        )
        .filter(models.PolicyTerm.policy_number.ilike(search_term))
        .limit(3)
        .all()
    )

    # Batch-load client names for policies to avoid N+1
    policy_client_codes = list({p.client_customer_code for p in policy_rows})
    policy_clients: dict[str, str] = {}
    if policy_client_codes:
        rows = (
            db.session.query(models.Account.customer_code, models.Account.name)
            .filter(models.Account.customer_code.in_(policy_client_codes))
            .all()
        )
        policy_clients = {r.customer_code: r.name for r in rows}

    return jsonify({
        'clients': [
            {
                'type': 'client',
                'customer_code': c.customer_code,
                'name': c.name,
                'phone': c.primary_phone,
                'city': c.city,
                'province': c.province,
            }
            for c in client_rows
        ],
        'members': [
            {
                'type': 'member',
                'id': m.id,
                'name': _member_display_name(m),
                'member_type': m.primary_member_type,
                'phone': _member_primary_value(m.phones, 'number'),
                'email': _member_primary_value(m.emails, 'email'),
                'account_names': [
                    link.client.name
                    for link in m.account_links
                    if link.end_date is None and link.client is not None
                ],
            }
            for m in member_rows
        ],
        'policies': [
            {
                'type': 'policy',
                'id': p.id,
                'policy_number': p.policy_number,
                'customer_code': p.client_customer_code,
                'client_name': policy_clients.get(p.client_customer_code),
                'line_of_business': p.line_of_business_rel.name if p.line_of_business_rel else None,
                'insurance_company': p.insurance_company_rel.name if p.insurance_company_rel else None,
                'is_active': p.is_active,
            }
            for p in policy_rows
        ],
    })
