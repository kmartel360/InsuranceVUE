"""
Prospects API — CRM pipeline for tracking potential clients before conversion.
"""
from datetime import datetime, date, timedelta
from flask import jsonify, request
from app.extensions import db
from app.utils.audit import get_operator
from . import api_bp
from .schemas import ProspectSchema, ProspectQuoteSchema
from marshmallow import ValidationError
import models

_prospect_schema = ProspectSchema()
_prospects_schema = ProspectSchema(many=True)
_quote_schema = ProspectQuoteSchema()
_quotes_schema = ProspectQuoteSchema(many=True)


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _prospect_not_found():
    return jsonify({'success': False, 'error': 'Not found', 'message': 'Prospect not found'}), 404


def _build_query():
    """Build a base Prospect query with optional eager-loading."""
    return (
        models.Prospect.query
        .outerjoin(models.Prospect.assigned_user_rel)
    )


# ─── List / Search ────────────────────────────────────────────────────────────

@api_bp.route('/prospects', methods=['GET'])
def list_prospects():
    """List prospects with optional filters.

    Query params:
      status, assigned_user_id, brokerage_id, branch_id,
      search (display_name / email / phone), page, per_page (default 50)
    """
    try:
        q = models.Prospect.query

        # --- filters ---
        status = request.args.get('status')
        if status:
            q = q.filter(models.Prospect.status == status)

        assigned_user_id = request.args.get('assigned_user_id', type=int)
        if assigned_user_id:
            q = q.filter(models.Prospect.assigned_user_id == assigned_user_id)

        brokerage_id = request.args.get('brokerage_id', type=int)
        if brokerage_id:
            q = q.filter(models.Prospect.brokerage_id == brokerage_id)

        branch_id = request.args.get('branch_id', type=int)
        if branch_id:
            q = q.filter(models.Prospect.branch_id == branch_id)

        search = (request.args.get('search') or '').strip()
        if search:
            like = f'%{search}%'
            q = q.filter(
                db.or_(
                    models.Prospect.first_name.ilike(like),
                    models.Prospect.last_name.ilike(like),
                    models.Prospect.company_name.ilike(like),
                )
            )

        # --- sorting ---
        q = q.order_by(models.Prospect.created_at.desc())

        # --- pagination ---
        page = request.args.get('page', type=int)
        per_page = min(request.args.get('per_page', 50, type=int), 500)

        if page:
            pagination = q.paginate(page=page, per_page=per_page, error_out=False)
            return jsonify({
                'success': True,
                'data': _prospects_schema.dump(pagination.items),
                'meta': {
                    'page': page,
                    'per_page': per_page,
                    'total': pagination.total,
                    'pages': pagination.pages,
                },
            })

        prospects = q.limit(per_page).all()
        return jsonify({'success': True, 'data': _prospects_schema.dump(prospects)})

    except Exception as exc:
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


# ─── Create ───────────────────────────────────────────────────────────────────

@api_bp.route('/prospects', methods=['POST'])
def create_prospect():
    """Create a new prospect."""
    try:
        data = request.get_json() or {}

        if not data.get('customer_type') in ('personal', 'commercial'):
            data['customer_type'] = 'personal'

        # At least one of: company_name OR (first_name / last_name)
        has_name = (
            (data.get('company_name') or '').strip()
            or (data.get('first_name') or '').strip()
            or (data.get('last_name') or '').strip()
        )
        if not has_name:
            return jsonify({
                'success': False,
                'error': 'Validation failed',
                'message': 'At least one of company_name or first_name/last_name is required.',
            }), 422

        try:
            prospect = _prospect_schema.load(data)
        except ValidationError as err:
            return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

        db.session.add(prospect)
        db.session.commit()
        return jsonify({'success': True, 'data': _prospect_schema.dump(prospect)}), 201

    except Exception as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


# ─── Get single ───────────────────────────────────────────────────────────────

@api_bp.route('/prospects/<int:prospect_id>', methods=['GET'])
def get_prospect(prospect_id):
    """Return a single prospect by ID."""
    prospect = models.Prospect.query.get(prospect_id)
    if not prospect:
        return _prospect_not_found()
    return jsonify({'success': True, 'data': _prospect_schema.dump(prospect)})


# ─── Update ───────────────────────────────────────────────────────────────────

@api_bp.route('/prospects/<int:prospect_id>', methods=['PUT'])
def update_prospect(prospect_id):
    """Update a prospect (partial — only supplied keys are changed)."""
    prospect = models.Prospect.query.get(prospect_id)
    if not prospect:
        return _prospect_not_found()

    try:
        data = request.get_json() or {}

        try:
            _prospect_schema.load(data, instance=prospect, partial=True)
        except ValidationError as err:
            return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

        prospect.updated_at = datetime.utcnow()
        db.session.commit()
        return jsonify({'success': True, 'data': _prospect_schema.dump(prospect)})

    except Exception as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


# ─── Delete ───────────────────────────────────────────────────────────────────

@api_bp.route('/prospects/<int:prospect_id>', methods=['DELETE'])
def delete_prospect(prospect_id):
    """Hard-delete a prospect."""
    prospect = models.Prospect.query.get(prospect_id)
    if not prospect:
        return _prospect_not_found()

    try:
        db.session.delete(prospect)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Prospect deleted.'})
    except Exception as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


# ─── Convert to Client ────────────────────────────────────────────────────────

@api_bp.route('/prospects/<int:prospect_id>/convert', methods=['POST'])
def convert_prospect(prospect_id):
    """Convert a prospect into a Client record.

    Creates a new Client using the prospect's data, marks the prospect
    as won, and stores the link back via converted_client_code.

    Optional body (JSON):
      writing_user_id — override writing user on the new client
      quote_ids       — list of ProspectQuote IDs to carry forward as policy
                        quotes on the new client account
    """
    prospect = models.Prospect.query.get(prospect_id)
    if not prospect:
        return _prospect_not_found()

    if prospect.converted_client_code:
        return jsonify({
            'success': False,
            'error': 'Already converted',
            'message': f'Prospect already converted to client {prospect.converted_client_code}.',
            'customer_code': prospect.converted_client_code,
        }), 409

    try:
        extra = request.get_json() or {}

        # Build a display name (Client.name is NOT NULL)
        if prospect.customer_type == 'commercial' and prospect.company_name:
            display_name = prospect.company_name
        else:
            parts = [p for p in [prospect.first_name, prospect.last_name] if p]
            display_name = ' '.join(parts) if parts else '(Converted Prospect)'

        customer_code = models.Client.generate_customer_code()

        client = models.Client(
            customer_code=customer_code,
            customer_type=prospect.customer_type,
            name=display_name,
            first_name=prospect.first_name,
            last_name=prospect.last_name,
            company_name=prospect.company_name,
            phones=prospect.phones or [],
            emails=prospect.emails or [],
            address=prospect.address,
            city=prospect.city,
            province=prospect.province,
            postal_code=prospect.postal_code,
            brokerage_id=prospect.brokerage_id,
            branch_id=prospect.branch_id,
            writing_user_id=extra.get('writing_user_id') or prospect.assigned_user_id,
            active=True,
        )
        db.session.add(client)
        db.session.flush()  # get customer_code confirmed before creating policies

        # ── Seed selected quotes as policy quotes ─────────────────────────────
        seeded_policies = []
        quote_ids = extra.get('quote_ids') or []
        for qid in quote_ids:
            pq = models.ProspectQuote.query.filter_by(
                id=qid, prospect_id=prospect_id
            ).first()
            if not pq:
                continue

            # Generate a quote policy number (user can update during issuing)
            policy_number = f"QTE-{pq.id:05d}"

            # Use X-date as start of new term; default to today
            start = pq.x_date or date.today()
            expiry = date(start.year + 1, start.month, start.day)

            policy = models.Policy(
                client_customer_code=customer_code,
                policy_number=policy_number,
                start_date=start,
                expiry_date=expiry,
                premium=pq.quoted_premium,
                latest_premium=pq.quoted_premium,
                policy_status='pending',   # unissued quote
                issued_at=None,
                brokerage_id=prospect.brokerage_id,
                branch_id=prospect.branch_id,
                writing_user_id=extra.get('writing_user_id') or prospect.assigned_user_id,
            )
            db.session.add(policy)
            db.session.flush()  # get policy.id

            # Seed coverage from lob_data
            lob_data = pq.lob_data or {}
            if pq.lob == 'home':
                cov = models.HomeCoverage(
                    policy_id=policy.id,
                    coverage_data=lob_data,
                )
                db.session.add(cov)
            elif pq.lob == 'auto':
                cov = models.AutoCoverage(
                    policy_id=policy.id,
                    vehicles=lob_data.get('vehicles') or [],
                )
                db.session.add(cov)

            seeded_policies.append({
                'policy_id': policy.id,
                'policy_number': policy_number,
                'lob': pq.lob,
            })

        # Mark prospect as won / converted
        prospect.status = 'won'
        prospect.converted_at = datetime.utcnow()
        prospect.converted_client_code = customer_code

        db.session.commit()
        return jsonify({
            'success': True,
            'message': 'Prospect successfully converted to client.',
            'customer_code': customer_code,
            'seeded_policies': seeded_policies,
            'data': _prospect_schema.dump(prospect),
        }), 201

    except Exception as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


# ─── Quote CRUD ───────────────────────────────────────────────────────────────

@api_bp.route('/prospects/<int:prospect_id>/quotes', methods=['GET'])
def list_prospect_quotes(prospect_id):
    models.Prospect.query.get_or_404(prospect_id)
    quotes = (
        models.ProspectQuote.query
        .filter_by(prospect_id=prospect_id)
        .order_by(models.ProspectQuote.x_date.asc().nullslast())
        .all()
    )
    return jsonify({'success': True, 'data': _quotes_schema.dump(quotes)})


@api_bp.route('/prospects/<int:prospect_id>/quotes', methods=['POST'])
def create_prospect_quote(prospect_id):
    models.Prospect.query.get_or_404(prospect_id)
    try:
        data = request.get_json() or {}
        data['prospect_id'] = prospect_id
        quote = _quote_schema.load(data)
        quote.prospect_id = prospect_id
        db.session.add(quote)
        db.session.commit()
        return jsonify({'success': True, 'data': _quote_schema.dump(quote)}), 201
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422
    except Exception as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


@api_bp.route('/prospects/<int:prospect_id>/quotes/<int:quote_id>', methods=['PUT'])
def update_prospect_quote(prospect_id, quote_id):
    quote = models.ProspectQuote.query.filter_by(
        id=quote_id, prospect_id=prospect_id
    ).first_or_404()
    try:
        data = request.get_json() or {}
        _quote_schema.load(data, instance=quote, partial=True)
        quote.updated_at = datetime.utcnow()
        db.session.commit()
        return jsonify({'success': True, 'data': _quote_schema.dump(quote)})
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422
    except Exception as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


@api_bp.route('/prospects/<int:prospect_id>/quotes/<int:quote_id>', methods=['DELETE'])
def delete_prospect_quote(prospect_id, quote_id):
    quote = models.ProspectQuote.query.filter_by(
        id=quote_id, prospect_id=prospect_id
    ).first_or_404()
    try:
        db.session.delete(quote)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Quote deleted.'})
    except Exception as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


# ─── X-Dates Dashboard ────────────────────────────────────────────────────────

@api_bp.route('/prospects/x-dates', methods=['GET'])
def list_x_dates():
    """Return upcoming X-dates (prospect policy renewals) as a flat list.

    Query params:
      days     — look-ahead window in days (default 90)
      lob      — filter by line of business
      status   — filter by prospect status (excludes won/lost by default)
    """
    days = min(request.args.get('days', 90, type=int), 365)
    lob_filter = request.args.get('lob')
    prospect_status = request.args.get('status')

    cutoff = date.today() + timedelta(days=days)

    q = (
        db.session.query(models.ProspectQuote)
        .join(models.Prospect, models.ProspectQuote.prospect_id == models.Prospect.id)
        .filter(
            models.ProspectQuote.x_date.isnot(None),
            models.ProspectQuote.x_date <= cutoff,
            models.ProspectQuote.x_date >= date.today(),
        )
    )

    if lob_filter:
        q = q.filter(models.ProspectQuote.lob == lob_filter)

    if prospect_status:
        q = q.filter(models.Prospect.status == prospect_status)
    else:
        # Default: exclude won/lost prospects
        q = q.filter(models.Prospect.status.notin_(['won', 'lost']))

    # Exclude do-not-solicit prospects
    q = q.filter(models.Prospect.do_not_solicit == False)  # noqa: E712

    quotes = q.order_by(models.ProspectQuote.x_date.asc()).all()

    result = []
    for pq in quotes:
        p = pq.prospect
        xd = pq.x_date
        days_remaining = (xd - date.today()).days if xd else None
        result.append({
            **pq.to_dict(),
            'days_remaining': days_remaining,
            'prospect': {
                'id': p.id,
                'display_name': p.display_name,
                'status': p.status,
                'do_not_solicit': p.do_not_solicit,
                'emails': p.emails or [],
                'phones': p.phones or [],
            },
        })

    return jsonify({'success': True, 'data': result})


# ─── Utilities ────────────────────────────────────────────────────────────────

def _parse_date(value):
    """Safely parse an ISO date string or return None."""
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        return None
