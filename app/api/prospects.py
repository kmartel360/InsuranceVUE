"""
Prospects API — CRM pipeline for tracking potential clients before conversion.
"""
from datetime import datetime, date, timedelta
from flask import jsonify, request
from app.extensions import db
from app.utils.audit import get_operator
from . import api_bp
from .schemas import ClientQuoteSchema, AccountSchema
from marshmallow import ValidationError
import models

_client_schema = AccountSchema()
_client_quote_schema = ClientQuoteSchema()
_client_quotes_schema = ClientQuoteSchema(many=True)


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _client_not_found():
    return jsonify({'success': False, 'error': 'Not found', 'message': 'Client not found'}), 404


def _get_client(identifier):
    if identifier is None:
        return None
    identifier_text = str(identifier)
    if identifier_text.isdigit() and len(identifier_text) == 6:
        client = models.Account.query.get(identifier_text)
    else:
        client = models.Account.query.filter_by(customer_code=identifier_text).first()
    if client is None:
        return None
    from app.auth import get_current_user
    from .utils import account_in_scope
    if not account_in_scope(get_current_user(), client):
        return None
    return client


def _assigned_user_name(client):
    user = getattr(client, 'writing_user_rel', None)
    if not user:
        return None
    return user.username or user.email


def _lines_of_business_interest(client):
    """Derive LOB interest from the client's quotes rather than a separate field."""
    lobs = {q.lob for q in (client.quotes or []) if q.lob}
    return sorted(lobs)


def _serialize_client_for_prospect_payload(client):
    return {
        'id': client.customer_code,
        'customer_code': client.customer_code,
        'customer_type': client.customer_type or 'personal',
        'first_name': None,
        'last_name': None,
        'company_name': client.name if client.customer_type == 'commercial' else None,
        'display_name': client.name or '(No name)',
        'phones': client.phones or [],
        'emails': client.emails or [],
        'address': client.address1,
        'city': client.city,
        'province': client.province,
        'postal_code': client.postal_code,
        'source': client.source,
        'status': client.lifecycle_status or ('new' if client.is_prospect else 'client'),
        'lifecycle_status': client.lifecycle_status or ('prospect' if client.is_prospect else 'client'),
        'prospect_stage': client.prospect_stage,
        'is_prospect': bool(client.is_prospect),
        'do_not_solicit': bool(client.do_not_solicit),
        'notes': client.notes,
        'follow_up_date': client.follow_up_date.isoformat() if client.follow_up_date else None,
        'estimated_annual_premium': float(client.estimated_annual_premium) if client.estimated_annual_premium is not None else None,
        'lines_of_business_interest': _lines_of_business_interest(client),
        'brokerage_id': client.brokerage_id,
        'branch_id': client.branch_id,
        'assigned_user_id': client.writing_user_id,
        'assigned_user_name': _assigned_user_name(client),
        'created_at': client.created_at.isoformat() if client.created_at else None,
        'updated_at': client.updated_at.isoformat() if client.updated_at else None,
        'quotes': [_serialize_client_quote(q) for q in (client.quotes or [])],
    }


def _serialize_client_quote(quote):
    payload = quote.to_dict()
    payload['prospect_id'] = quote.client_customer_code
    return payload



# ─── List / Search ────────────────────────────────────────────────────────────

@api_bp.route('/prospects', methods=['GET'])
def list_prospects():
    """List prospects backed by Client rows where is_prospect = true."""
    try:
        from app.auth import get_current_user
        from .utils import apply_account_visibility
        q = apply_account_visibility(
            models.Account.query.filter(models.Account.is_prospect.is_(True)), get_current_user()
        )

        status = request.args.get('status')
        if status:
            q = q.filter(models.Account.lifecycle_status == status)

        source = request.args.get('source')
        if source:
            q = q.filter(models.Account.source == source)

        assigned_user_id = request.args.get('assigned_user_id', type=int)
        if assigned_user_id:
            q = q.filter(models.Account.writing_user_id == assigned_user_id)

        brokerage_id = request.args.get('brokerage_id', type=int)
        if brokerage_id:
            q = q.filter(models.Account.brokerage_id == brokerage_id)

        branch_id = request.args.get('branch_id', type=int)
        if branch_id:
            q = q.filter(models.Account.branch_id == branch_id)

        search = (request.args.get('search') or '').strip()
        if search:
            like = f'%{search}%'
            q = q.filter(
                db.or_(
                    models.Account.name.ilike(like),
                    models.Account.contact.ilike(like),
                    models.Account.address1.ilike(like),
                )
            )

        q = q.order_by(models.Account.created_at.desc())
        q = q.options(db.joinedload(models.Account.quotes))

        page = request.args.get('page', type=int)
        per_page = min(request.args.get('per_page', 50, type=int), 500)

        if page:
            pagination = q.paginate(page=page, per_page=per_page, error_out=False)
            return jsonify({
                'success': True,
                'data': [_serialize_client_for_prospect_payload(item) for item in pagination.items],
                'meta': {
                    'page': page,
                    'per_page': per_page,
                    'total': pagination.total,
                    'pages': pagination.pages,
                },
            })

        prospects = q.limit(per_page).all()
        return jsonify({'success': True, 'data': [_serialize_client_for_prospect_payload(item) for item in prospects]})

    except Exception as exc:
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


# ─── Create ───────────────────────────────────────────────────────────────────

@api_bp.route('/prospects', methods=['POST'])
def create_prospect():
    """Create a new prospect as a Client row flagged as a prospect."""
    try:
        data = request.get_json() or {}

        customer_type = data.get('customer_type') if data.get('customer_type') in ('personal', 'commercial') else 'personal'
        display_name = (data.get('name') or '').strip() or (data.get('company_name') or '').strip() or ' '.join(
            part for part in [data.get('first_name'), data.get('last_name')] if part
        ).strip()
        if not display_name:
            return jsonify({
                'success': False,
                'error': 'Validation failed',
                'message': 'At least one of name, company_name or first_name/last_name is required.',
            }), 422

        client = models.Account(
            customer_code=models.Account.generate_customer_code(),
            customer_type=customer_type,
            name=display_name,
            contact=data.get('contact'),
            phones=data.get('phones') or [],
            emails=data.get('emails') or [],
            address1=data.get('address'),
            city=data.get('city'),
            province=data.get('province'),
            postal_code=data.get('postal_code'),
            notes=data.get('notes'),
            active=data.get('active', True),
            is_prospect=True,
            lifecycle_status=(data.get('lifecycle_status') or data.get('status') or 'new').strip() or 'new',
            source=data.get('source'),
            prospect_stage=data.get('prospect_stage'),
            brokerage_id=data.get('brokerage_id'),
            branch_id=data.get('branch_id'),
            writing_user_id=data.get('assigned_user_id') or data.get('writing_user_id'),
            do_not_solicit=bool(data.get('do_not_solicit', False)),
            follow_up_date=_parse_date(data.get('follow_up_date')),
            estimated_annual_premium=_to_decimal(data.get('estimated_annual_premium')),
        )

        db.session.add(client)
        db.session.commit()
        return jsonify({'success': True, 'data': _serialize_client_for_prospect_payload(client)}), 201

    except Exception as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


# ─── Get single ───────────────────────────────────────────────────────────────

@api_bp.route('/prospects/<prospect_id>', methods=['GET'])
def get_prospect(prospect_id):
    """Return a single prospect-backed client."""
    client = _get_client(prospect_id)
    if not client or not client.is_prospect:
        return _client_not_found()
    return jsonify({'success': True, 'data': _serialize_client_for_prospect_payload(client)})


# ─── Update ───────────────────────────────────────────────────────────────────

@api_bp.route('/prospects/<prospect_id>', methods=['PUT'])
def update_prospect(prospect_id):
    """Update a prospect-backed client."""
    client = _get_client(prospect_id)
    if not client or not client.is_prospect:
        return _client_not_found()

    try:
        data = request.get_json() or {}

        if 'name' in data:
            client.name = (data['name'] or '').strip() or client.name
        if 'contact' in data:
            client.contact = data['contact']
        if 'phones' in data:
            client.phones = data['phones'] or []
        if 'emails' in data:
            client.emails = data['emails'] or []
        if 'address' in data:
            client.address1 = data['address']
        if 'city' in data:
            client.city = data['city']
        if 'province' in data:
            client.province = data['province']
        if 'postal_code' in data:
            client.postal_code = data['postal_code']
        if 'notes' in data:
            client.notes = data['notes']
        if 'active' in data:
            client.active = bool(data['active'])
        if 'status' in data:
            client.lifecycle_status = (data['status'] or '').strip() or client.lifecycle_status
        if 'lifecycle_status' in data:
            client.lifecycle_status = (data['lifecycle_status'] or '').strip() or client.lifecycle_status
        if 'source' in data:
            client.source = data['source']
        if 'prospect_stage' in data:
            client.prospect_stage = data['prospect_stage']
        if 'customer_type' in data and data['customer_type'] in ('personal', 'commercial'):
            client.customer_type = data['customer_type']
        if 'brokerage_id' in data:
            client.brokerage_id = data['brokerage_id']
        if 'branch_id' in data:
            client.branch_id = data['branch_id']
        if 'assigned_user_id' in data:
            client.writing_user_id = data['assigned_user_id']
        if 'writing_user_id' in data:
            client.writing_user_id = data['writing_user_id']
        if 'do_not_solicit' in data:
            client.do_not_solicit = bool(data['do_not_solicit'])
        if 'follow_up_date' in data:
            client.follow_up_date = _parse_date(data['follow_up_date'])
        if 'estimated_annual_premium' in data:
            client.estimated_annual_premium = _to_decimal(data['estimated_annual_premium'])

        client.updated_at = date.today()
        db.session.commit()
        return jsonify({'success': True, 'data': _serialize_client_for_prospect_payload(client)})

    except Exception as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


# ─── Delete ───────────────────────────────────────────────────────────────────

@api_bp.route('/prospects/<prospect_id>', methods=['DELETE'])
def delete_prospect(prospect_id):
    """Hard-delete a prospect-backed client."""
    client = _get_client(prospect_id)
    if not client or not client.is_prospect:
        return _client_not_found()

    try:
        db.session.delete(client)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Prospect deleted.'})
    except Exception as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


# ─── Convert to Client ────────────────────────────────────────────────────────

@api_bp.route('/prospects/<prospect_id>/convert', methods=['POST'])
def convert_prospect(prospect_id):
    """Convert a prospect-backed client into a regular client without creating a duplicate record."""
    client = _get_client(prospect_id)
    if not client or not client.is_prospect:
        return _client_not_found()

    try:
        client.is_prospect = False
        client.lifecycle_status = 'client'
        client.prospect_stage = 'converted'
        client.updated_at = date.today()
        db.session.commit()
        return jsonify({
            'success': True,
            'message': 'Prospect successfully converted to client.',
            'customer_code': client.customer_code,
            'data': _serialize_client_for_prospect_payload(client),
        }), 201

    except Exception as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


# ─── Quote CRUD ───────────────────────────────────────────────────────────────

@api_bp.route('/prospects/<prospect_id>/quotes', methods=['GET'])
def list_prospect_quotes(prospect_id):
    client = _get_client(prospect_id)
    if not client or not client.is_prospect:
        return _client_not_found()
    quotes = (
        models.ClientQuote.query
        .filter_by(client_customer_code=client.customer_code)
        .order_by(models.ClientQuote.x_date.asc().nullslast())
        .all()
    )
    return jsonify({'success': True, 'data': [_serialize_client_quote(q) for q in quotes]})


@api_bp.route('/prospects/<prospect_id>/quotes', methods=['POST'])
def create_prospect_quote(prospect_id):
    client = _get_client(prospect_id)
    if not client or not client.is_prospect:
        return _client_not_found()
    try:
        data = request.get_json() or {}

        lob = (data.get('lob') or '').strip()
        if lob not in ('home', 'auto', 'commercial', 'life', 'other'):
            return jsonify({'success': False, 'error': 'Validation failed',
                           'details': {'lob': ['Must be one of: home, auto, commercial, life, other']}}), 422

        status = (data.get('status') or 'draft').strip()
        if status not in ('draft', 'presented', 'accepted', 'declined', 'expired'):
            status = 'draft'

        quote = models.ClientQuote(
            client_customer_code=client.customer_code,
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
        return jsonify({'success': True, 'data': _serialize_client_quote(quote)}), 201
    except Exception as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


@api_bp.route('/prospects/<prospect_id>/quotes/<int:quote_id>', methods=['PUT'])
def update_prospect_quote(prospect_id, quote_id):
    client = _get_client(prospect_id)
    if not client or not client.is_prospect:
        return _client_not_found()
    quote = models.ClientQuote.query.filter_by(
        id=quote_id, client_customer_code=client.customer_code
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
        return jsonify({'success': True, 'data': _serialize_client_quote(quote)})
    except Exception as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


@api_bp.route('/prospects/<prospect_id>/quotes/<int:quote_id>', methods=['DELETE'])
def delete_prospect_quote(prospect_id, quote_id):
    client = _get_client(prospect_id)
    if not client or not client.is_prospect:
        return _client_not_found()
    quote = models.ClientQuote.query.filter_by(
        id=quote_id, client_customer_code=client.customer_code
    ).first_or_404()
    try:
        db.session.delete(quote)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Quote deleted.'})
    except Exception as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


@api_bp.route('/prospects/<prospect_id>/log-email', methods=['POST'])
def log_prospect_email(prospect_id):
    """Append a timestamped note to the prospect and optionally advance the quote x_date.

    Body JSON:
      subject    str   — email subject line (included in the note)
      quote_id   int?  — if provided and re_xdate is true, advances x_date to next year
      re_xdate   bool? — when true, updates quote.x_date to the next annual occurrence
    """
    client = _get_client(prospect_id)
    if not client or not client.is_prospect:
        return _client_not_found()
    try:
        body = request.get_json() or {}
        subject  = (body.get('subject') or '').strip()
        quote_id = body.get('quote_id')
        re_xdate = bool(body.get('re_xdate', False))

        today = date.today()
        note_line = f"[{today.isoformat()}] Email sent: {subject}" if subject else f"[{today.isoformat()}] Email sent"

        existing = (client.notes or '').rstrip()
        client.notes = f"{existing}\n{note_line}" if existing else note_line
        client.updated_at = today

        if re_xdate and quote_id:
            cq = models.ClientQuote.query.filter_by(
                id=quote_id, client_customer_code=client.customer_code
            ).first()
            if cq and cq.x_date:
                # Advance x_date to the next annual occurrence
                projected = _project_x_date(cq.x_date, today)
                cq.x_date = projected
                cq.updated_at = datetime.utcnow()

        db.session.commit()
        return jsonify({'success': True, 'notes': client.notes})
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
      status   — filter by prospect lifecycle_status (excludes won/lost by default)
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
            db.session.query(models.ClientQuote)
            .join(models.Account, models.ClientQuote.client_customer_code == models.Account.customer_code)
            .filter(models.ClientQuote.x_date.isnot(None))
            .filter(models.Account.is_prospect.is_(True))
        )

        if lob_filter:
            q = q.filter(models.ClientQuote.lob == lob_filter)

        if prospect_status:
            q = q.filter(models.Account.lifecycle_status == prospect_status)
        else:
            q = q.filter(models.Account.lifecycle_status.notin_(['won', 'lost']))

        all_quotes = q.all()

        result = []
        for cq in all_quotes:
            projected = _project_x_date(cq.x_date, today)
            if not (grace_start <= projected <= cutoff):
                continue

            days_remaining = (projected - today).days
            c = cq.client
            result.append({
                **_serialize_client_quote(cq),
                # Override x_date with the upcoming anniversary so the UI
                # displays the correct date without confusing the user
                'x_date': projected.isoformat(),
                'original_x_date': cq.x_date.isoformat() if cq.x_date else None,
                'days_remaining': days_remaining,
                'overdue': days_remaining < 0,
                'prospect': {
                    'id': c.customer_code,
                    'display_name': c.name,
                    'status': c.lifecycle_status,
                    'do_not_solicit': bool(c.do_not_solicit),
                    'emails': c.emails or [],
                    'phones': c.phones or [],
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
