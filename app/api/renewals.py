"""
API endpoints for policy renewals management.
"""
from flask import Blueprint, request, jsonify
import logging
logger = logging.getLogger(__name__)
from apifairy import other_responses
from datetime import datetime, date, timedelta
from sqlalchemy import and_
from models import PolicyTerm, Client
from app.extensions import db
from app.api.schemas import PolicySchema
from app.services.commissions.commission_calculator import CommissionCalculator, CommissionCalculationError

renewals_bp = Blueprint('renewals', __name__, url_prefix='/renewals')

VALID_RENEWAL_STATUSES = {'pending', 'contacted', 'quoted', 'renewed', 'lost', 'non_renewed'}


def _build_date_range(month_str, window_days):
    """Return (range_start, range_end, label) from either a month string or a day window."""
    today = date.today()
    if window_days is not None:
        range_start = today
        range_end = today + timedelta(days=int(window_days))
        label = f'next_{window_days}_days'
        return range_start, range_end, label
    # month=YYYY-MM
    year, month = map(int, month_str.split('-'))
    range_start = date(year, month, 1)
    range_end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    return range_start, range_end, month_str


def _fetch_renewals(range_start, range_end):
    """Return policies expiring in [range_start, range_end) that have not yet been renewed."""
    expiring = PolicyTerm.query.filter(
        and_(
            PolicyTerm.expiry_date >= range_start,
            PolicyTerm.expiry_date < range_end,
            PolicyTerm.is_active == True,
            PolicyTerm.issued_at != None,
        )
    ).all()

    result = []
    for policy in expiring:
        # A later term already exists in this chain if the identity's current
        # term has moved on from this one (replaces the old policy_number scan).
        has_renewal = bool(policy.policy_id) and policy.identity.current_term_id != policy.id
        if not has_renewal:
            result.append(policy)
    return result


@renewals_bp.route('', methods=['GET'])
@other_responses({400: 'Invalid parameters', 500: 'Internal server error'})
def get_renewals():
    """
    Get policies expiring in a date range that have not yet been renewed.

    Query params (provide one):
    - month: YYYY-MM — all policies expiring in that calendar month
    - window: 30 | 60 | 90 — policies expiring within N days from today

    Optional:
    - page: page number (default 1)
    - per_page: items per page (default 25)
    """
    try:
        month_str = request.args.get('month')
        window_str = request.args.get('window')

        if not month_str and not window_str:
            return jsonify({'error': 'Provide either month (YYYY-MM) or window (30/60/90)'}), 400

        if window_str and window_str not in ('30', '60', '90'):
            return jsonify({'error': 'window must be 30, 60, or 90'}), 400

        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 25, type=int), 500)

        window_days = int(window_str) if window_str else None
        range_start, range_end, label = _build_date_range(month_str, window_days)

        result_policies = _fetch_renewals(range_start, range_end)

        total = len(result_policies)
        start_idx = (page - 1) * per_page
        paginated = result_policies[start_idx: start_idx + per_page]

        schema = PolicySchema(many=True, only=[
            'id', 'policy_number', 'client_customer_code', 'start_date', 'expiry_date',
            'premium', 'latest_premium', 'line_of_business_id', 'line_of_business',
            'insurance_company_id', 'insurance_company', 'commission_agreement_id',
            'commission_rate', 'is_active', 'is_renewal', 'renewal_status',
        ])
        terms = schema.dump(paginated)

        # Enrich with client name, backward-compat aliases, and estimated at-risk commission
        client_cache = {}
        for i, term in enumerate(terms):
            policy = paginated[i]
            code = policy.client_customer_code
            if code not in client_cache:
                client_cache[code] = Client.query.filter_by(customer_code=code).first()
            client = client_cache[code]
            term['client_name'] = client.name if client else None
            term['customer_code'] = term['client_customer_code']
            term['client_id'] = term['client_customer_code']

            # Prefer the linked agreement's rate (authoritative) over the policy's
            # own fallback commission_rate — same precedence as the comment on
            # PolicyTerm.commission_rate documents.
            agreement = policy.commission_agreement_rel
            rate = (
                float(agreement.commission_rate)
                if agreement and agreement.commission_rate is not None
                else float(policy.commission_rate) if policy.commission_rate is not None
                else None
            )
            premium = float(policy.latest_premium if policy.latest_premium is not None else policy.premium if policy.premium is not None else 0)
            term['commission_rate'] = rate

            # 'At-risk commission' is the producer's (agent's) actual earned share,
            # not the brokerage's full/gross commission — apply the same
            # brokerage/branch/agent split CommissionCalculator uses for real
            # transactions, run prospectively against the renewal (RWL) split.
            agent_commission = None
            if rate is not None:
                total_commission = premium * rate
                effective_user_id = policy.writing_user_id or policy.servicing_user_id
                try:
                    structure, _uca = CommissionCalculator._find_structure(
                        user_id=effective_user_id,
                        branch_id=policy.branch_id,
                        transaction_type='RWL',
                        effective_date=policy.expiry_date or date.today(),
                    )
                    agent_commission = round(total_commission * float(structure.user_percentage) / 100, 2)
                except CommissionCalculationError:
                    agent_commission = None
            term['at_risk_commission'] = agent_commission

        terms.sort(key=lambda x: (x.get('client_name') or x.get('customer_code') or '').lower())

        return jsonify({
            'success': True,
            'data': {
                'terms': terms,
                'label': label,
                'count': len(terms),
                'total': total,
                'page': page,
                'per_page': per_page,
            }
        })

    except ValueError:
        return jsonify({'error': 'Invalid month format. Use YYYY-MM.'}), 400
    except Exception:
        logger.exception('Failed to get renewals')
        return jsonify({'error': 'An unexpected error occurred'}), 500


@renewals_bp.route('/<int:policy_id>/status', methods=['PATCH'])
def update_renewal_status(policy_id):
    """
    Update the renewal pipeline status for a policy.

    Body: { "renewal_status": "pending|contacted|quoted|renewed|lost|non_renewed" }
    """
    try:
        body = request.get_json(silent=True) or {}
        new_status = body.get('renewal_status', '').strip()

        if new_status not in VALID_RENEWAL_STATUSES:
            return jsonify({
                'error': 'Invalid renewal_status',
                'allowed': sorted(VALID_RENEWAL_STATUSES),
            }), 422

        policy = PolicyTerm.query.get(policy_id)
        if policy is None:
            return jsonify({'error': 'Policy not found'}), 404

        policy.renewal_status = new_status
        db.session.commit()

        return jsonify({'success': True, 'data': {'id': policy_id, 'renewal_status': new_status}})

    except Exception:
        db.session.rollback()
        logger.exception('Failed to update renewal status')
        return jsonify({'error': 'An unexpected error occurred'}), 500
