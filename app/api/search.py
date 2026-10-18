from flask import jsonify, request
from app.extensions import db, limiter
from . import api_bp
from .utils import apply_account_visibility
from app.auth import get_current_user
import models
import sqlalchemy as sa


@api_bp.route('/search', methods=['GET'])
@limiter.limit('200 per hour')
def global_search():
    """
    Multi-entity global search.

    Query Parameters:
    - q (string, required): Search query (min 2 chars)

    Response:
    {
      "clients":    [{"type": "client",   "customer_code", "name", "phone", "city", "province"}],
      "policies":   [{"type": "policy",   "id", "policy_number", "customer_code", "client_name",
                       "line_of_business", "insurance_company", "is_active"}],
      "activities": [{"type": "activity", "id", "title", "customer_code", "client_name",
                       "activity_type", "status"}]
    }
    """
    query = request.args.get('q', '').strip()
    if not query or len(query) < 2:
        return jsonify({'clients': [], 'policies': [], 'activities': []})

    search_term = f'%{query}%'

    # ── Clients ──────────────────────────────────────────────────────────────
    import re as _re
    digits_only = _re.sub(r'\D', '', query)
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

    # ── Activities ───────────────────────────────────────────────────────────
    activity_rows = (
        models.ClientActivity.query
        .filter(models.ClientActivity.title.ilike(search_term))
        .limit(2)
        .all()
    )

    activity_client_codes = list({a.client_customer_code for a in activity_rows})
    activity_clients: dict[str, str] = {}
    if activity_client_codes:
        rows2 = (
            db.session.query(models.Account.customer_code, models.Account.name)
            .filter(models.Account.customer_code.in_(activity_client_codes))
            .all()
        )
        activity_clients = {r.customer_code: r.name for r in rows2}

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
        'activities': [
            {
                'type': 'activity',
                'id': a.id,
                'title': a.title,
                'customer_code': a.client_customer_code,
                'client_name': activity_clients.get(a.client_customer_code),
                'activity_type': a.activity_type,
                'status': a.status,
            }
            for a in activity_rows
        ],
    })
