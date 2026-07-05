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

        # Eager-load quotes in the same query to avoid N+1
        q = q.options(db.joinedload(models.Prospect.quotes))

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

        lob = (data.get('lob') or '').strip()
        if lob not in ('home', 'auto', 'commercial', 'life', 'other'):
            return jsonify({'success': False, 'error': 'Validation failed',
                           'details': {'lob': ['Must be one of: home, auto, commercial, life, other']}}), 422

        status = (data.get('status') or 'draft').strip()
        if status not in ('draft', 'presented', 'accepted', 'declined', 'expired'):
            status = 'draft'

        quote = models.ProspectQuote(
            prospect_id=prospect_id,
            lob=lob,
            x_date=_parse_date(data.get('x_date')),
            current_insurer=data.get('current_insurer'),
            current_premium=_to_decimal(data.get('current_premium')),
            quoted_premium=_to_decimal(data.get('quoted_premium')),
            quote_date=_parse_date(data.get('quote_date')),
            quote_valid_until=_parse_date(data.get('quote_valid_until')),
            status=status,
            notes=data.get('notes'),
            lob_data=data.get('lob_data') or {},
        )
        db.session.add(quote)
        db.session.commit()
        return jsonify({'success': True, 'data': _quote_schema.dump(quote)}), 201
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

        if 'lob' in data:
            lob = (data['lob'] or '').strip()
            if lob not in ('home', 'auto', 'commercial', 'life', 'other'):
                return jsonify({'success': False, 'error': 'Validation failed',
                               'details': {'lob': ['Invalid value']}}), 422
            quote.lob = lob

        if 'x_date' in data:            quote.x_date = _parse_date(data['x_date'])
        if 'current_insurer' in data:   quote.current_insurer = data['current_insurer']
        if 'current_premium' in data:   quote.current_premium = _to_decimal(data['current_premium'])
        if 'quoted_premium' in data:    quote.quoted_premium = _to_decimal(data['quoted_premium'])
        if 'quote_date' in data:        quote.quote_date = _parse_date(data['quote_date'])
        if 'quote_valid_until' in data: quote.quote_valid_until = _parse_date(data['quote_valid_until'])
        if 'notes' in data:             quote.notes = data['notes']
        if 'lob_data' in data:          quote.lob_data = data['lob_data'] or {}
        if 'status' in data:
            s = (data['status'] or '').strip()
            if s in ('draft', 'presented', 'accepted', 'declined', 'expired'):
                quote.status = s

        quote.updated_at = datetime.utcnow()
        db.session.commit()
        return jsonify({'success': True, 'data': _quote_schema.dump(quote)})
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


@api_bp.route('/prospects/<int:prospect_id>/log-email', methods=['POST'])
def log_prospect_email(prospect_id):
    """Append a timestamped note to the prospect and optionally advance the quote x_date.

    Body JSON:
      subject    str   — email subject line (included in the note)
      quote_id   int?  — if provided and re_xdate is true, advances x_date to next year
      re_xdate   bool? — when true, updates quote.x_date to the next annual occurrence
    """
    prospect = models.Prospect.query.get(prospect_id)
    if not prospect:
        return _prospect_not_found()
    try:
        body = request.get_json() or {}
        subject  = (body.get('subject') or '').strip()
        quote_id = body.get('quote_id')
        re_xdate = bool(body.get('re_xdate', False))

        today = date.today()
        note_line = f"[{today.isoformat()}] Email sent: {subject}" if subject else f"[{today.isoformat()}] Email sent"

        existing = (prospect.notes or '').rstrip()
        prospect.notes = f"{existing}\n{note_line}" if existing else note_line
        prospect.updated_at = datetime.utcnow()

        if re_xdate and quote_id:
            pq = models.ProspectQuote.query.filter_by(
                id=quote_id, prospect_id=prospect_id
            ).first()
            if pq and pq.x_date:
                # Advance x_date to the next annual occurrence
                projected = _project_x_date(pq.x_date, today)
                pq.x_date = projected
                pq.updated_at = datetime.utcnow()

        db.session.commit()
        return jsonify({'success': True, 'notes': prospect.notes})
    except Exception as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


# ─── X-Dates Dashboard ────────────────────────────────────────────────────────

@api_bp.route('/prospects/x-dates', methods=['GET'])
def list_x_dates():
    """Return upcoming X-dates (prospect policy renewals) as a flat list.

    X-dates are projected to their next annual occurrence so that a quote
    captured with x_date=2025-07-25 automatically surfaces as 2026-07-25
    the following year — no manual updates required.

    Query params:
      days     — look-ahead window in days (default 90)
      lob      — filter by line of business
      status   — filter by prospect status (excludes won/lost by default)
    """
    try:
        days = min(request.args.get('days', 90, type=int), 365)
        lob_filter = request.args.get('lob')
        prospect_status = request.args.get('status')

        today = date.today()
        cutoff = today + timedelta(days=days)
        # Include a 14-day grace window for overdue x-dates
        grace_start = today - timedelta(days=14)

        # Fetch all quotes with an x_date for active prospects — projection
        # is done in Python so we don't need complex SQL date arithmetic.
        q = (
            db.session.query(models.ProspectQuote)
            .join(models.Prospect, models.ProspectQuote.prospect_id == models.Prospect.id)
            .filter(models.ProspectQuote.x_date.isnot(None))
        )

        if lob_filter:
            q = q.filter(models.ProspectQuote.lob == lob_filter)

        if prospect_status:
            q = q.filter(models.Prospect.status == prospect_status)
        else:
            q = q.filter(models.Prospect.status.notin_(['won', 'lost']))

        q = q.filter(models.Prospect.do_not_solicit == False)  # noqa: E712

        all_quotes = q.all()

        result = []
        for pq in all_quotes:
            projected = _project_x_date(pq.x_date, today)
            if not (grace_start <= projected <= cutoff):
                continue

            days_remaining = (projected - today).days
            p = pq.prospect
            result.append({
                **pq.to_dict(),
                # Override x_date with the upcoming anniversary so the UI
                # displays the correct date without confusing the user
                'x_date': projected.isoformat(),
                'original_x_date': pq.x_date.isoformat() if pq.x_date else None,
                'days_remaining': days_remaining,
                'overdue': days_remaining < 0,
                'prospect': {
                    'id': p.id,
                    'display_name': p.display_name,
                    'status': p.status,
                    'do_not_solicit': p.do_not_solicit,
                    'emails': p.emails or [],
                    'phones': p.phones or [],
                },
            })

        result.sort(key=lambda r: r['x_date'])
        return jsonify({'success': True, 'data': result})

    except Exception as exc:
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


# ─── Utilities ────────────────────────────────────────────────────────────────

def _parse_date(value):
    """Safely parse an ISO date string or return None."""
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def _to_decimal(value):
    """Safely coerce a value to float or None."""
    if value is None:
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def _project_x_date(x_date: date, today: date) -> date:
    """Return the next upcoming annual occurrence of x_date.

    If 2025-07-25 is stored and today is 2026-07-04, this returns 2026-07-25.
    Handles Feb 29 in non-leap years by clamping to Feb 28.
    """
    def try_replace(year: int) -> date:
        try:
            return x_date.replace(year=year)
        except ValueError:
            # Feb 29 → Feb 28 in non-leap year
            return x_date.replace(year=year, day=28)

    projected = try_replace(today.year)
    # If this year's occurrence is already more than 14 days past, use next year
    if projected < today - timedelta(days=14):
        projected = try_replace(today.year + 1)
    return projected
