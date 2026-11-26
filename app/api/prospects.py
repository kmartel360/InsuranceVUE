"""
Prospects API — CRM pipeline for tracking potential clients before conversion.

Open quotes and X-dates come only from PolicyRewriteQuote drafts. Email
follow-ups update the shared Account, never quote dates or review evidence.
"""
import logging
from datetime import date
from flask import jsonify, request
from app.extensions import db
from app.utils.audit import get_operator, create_audit_log
from . import api_bp
from .schemas import AccountSchema, ProspectEmailLogSchema, ProspectXDatesQuerySchema
from marshmallow import Schema, ValidationError, fields, validate
import models
from sqlalchemy.orm.exc import StaleDataError
from app.utils.core.optimistic_locking import (
    VersionMismatchError,
    check_version,
    database_version_conflict,
    required_version,
    version_conflict_response,
)
from sqlalchemy.exc import SQLAlchemyError
from app.services.policy import rewrite_prospect_service
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.account_service import (
    OWNERSHIP_FIELDS, assign_creation_ownership, validated_ownership_update,
)

_client_schema = AccountSchema()
logger = logging.getLogger(__name__)


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _ownership_input(data):
    provided = {key: data[key] for key in OWNERSHIP_FIELDS if key in data}
    if "assigned_user_id" in data:
        alias = data["assigned_user_id"]
        if alias is not None and provided.get("writing_user_id") is not None and alias != provided["writing_user_id"]:
            raise ValidationError({"assigned_user_id": ["Conflicting writing user assignments."]})
        if alias is not None or "writing_user_id" not in provided:
            provided["writing_user_id"] = alias
    schema = AccountSchema(only=OWNERSHIP_FIELDS, load_instance=False)
    return schema.load(provided)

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


def _prospect_quotes_for_accounts(accounts):
    return rewrite_prospect_service.quotes_for_accounts(accounts)


def _lines_of_business_interest(quotes):
    """Derive LOB interest from open rewrite drafts."""
    return sorted({quote["line_of_business_name"] for quote in quotes})


def _serialize_client_for_prospect_payload(client, quotes=None):
    if quotes is None:
        quotes = _prospect_quotes_for_accounts([client])[client.customer_code]
    return {
        'id': client.customer_code,
        'version': client.version,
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
        'lines_of_business_interest': _lines_of_business_interest(quotes),
        'brokerage_id': client.brokerage_id,
        'branch_id': client.branch_id,
        'assigned_user_id': client.writing_user_id,
        'assigned_user_name': _assigned_user_name(client),
        'created_at': client.created_at.isoformat() if client.created_at else None,
        'updated_at': client.updated_at.isoformat() if client.updated_at else None,
        'quotes': quotes,
    }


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

        page = request.args.get('page', type=int)
        per_page = min(request.args.get('per_page', 50, type=int), 500)

        if page:
            pagination = q.paginate(page=page, per_page=per_page, error_out=False)
            quotes_by_code = _prospect_quotes_for_accounts(pagination.items)
            return jsonify({
                'success': True,
                'data': [
                    _serialize_client_for_prospect_payload(
                        item, quotes_by_code[item.customer_code],
                    )
                    for item in pagination.items
                ],
                'meta': {
                    'page': page,
                    'per_page': per_page,
                    'total': pagination.total,
                    'pages': pagination.pages,
                },
            })

        prospects = q.limit(per_page).all()
        quotes_by_code = _prospect_quotes_for_accounts(prospects)
        return jsonify({
            'success': True,
            'data': [
                _serialize_client_for_prospect_payload(
                    item, quotes_by_code[item.customer_code],
                )
                for item in prospects
            ],
        })

    except Exception as exc:
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


# ─── Create ───────────────────────────────────────────────────────────────────

@api_bp.route('/prospects', methods=['POST'])
def create_prospect():
    """Create a new prospect as a Client row flagged as a prospect."""
    try:
        data = request.get_json() or {}
        ownership = _ownership_input(data)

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
            **ownership,
            do_not_solicit=bool(data.get('do_not_solicit', False)),
            follow_up_date=_parse_date(data.get('follow_up_date')),
            estimated_annual_premium=_to_decimal(data.get('estimated_annual_premium')),
        )

        from app.auth import get_current_user
        assign_creation_ownership(client, get_current_user())
        db.session.add(client)
        db.session.flush()
        create_audit_log(
            db, operation='create', entity_type='account', entity_id=client.customer_code,
            changes={'ownership': {key: getattr(client, key) for key in OWNERSHIP_FIELDS}},
            note='Created through prospect workflow.',
        )
        db.session.commit()
        return jsonify({'success': True, 'data': _serialize_client_for_prospect_payload(client)}), 201

    except ValidationError as err:
        db.session.rollback()
        return jsonify({
            'success': False, 'error': 'Validation failed',
            'message': 'Select valid Account ownership before creating the prospect.',
            'details': err.messages,
        }), 422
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
        if any(key in data for key in (*OWNERSHIP_FIELDS, 'assigned_user_id')):
            from app.auth import get_current_user
            ownership = validated_ownership_update(client, _ownership_input(data), get_current_user())
            changes = {
                key: {'old': getattr(client, key), 'new': value}
                for key, value in ownership.items()
                if getattr(client, key) != value
            }
            for key in changes:
                setattr(client, key, ownership[key])
            if changes:
                create_audit_log(
                    db, operation='update', entity_type='account', entity_id=client.customer_code,
                    changes=changes, note='Prospect ownership assignment.',
                )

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
        if 'do_not_solicit' in data:
            client.do_not_solicit = bool(data['do_not_solicit'])
        if 'follow_up_date' in data:
            client.follow_up_date = _parse_date(data['follow_up_date'])
        if 'estimated_annual_premium' in data:
            client.estimated_annual_premium = _to_decimal(data['estimated_annual_premium'])

        client.updated_at = date.today()
        db.session.commit()
        return jsonify({'success': True, 'data': _serialize_client_for_prospect_payload(client)})

    except ValidationError as err:
        db.session.rollback()
        return jsonify({
            'success': False, 'error': 'Validation failed',
            'message': 'Ownership must include a valid brokerage, branch and writing user.',
            'details': err.messages,
        }), 422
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
        if models.PolicyRewriteQuote.query.filter_by(client_customer_code=client.customer_code).first():
            return jsonify({
                'success': False, 'error': 'Prospect has rewrite records',
                'message': 'This prospect has rewrite quotes or policies. Deactivate the Account instead; its history must be retained.',
            }), 409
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
        body = request.get_json(silent=True) or {}
        expected_version = required_version(body)
        client = (
            models.Account.query.filter_by(customer_code=client.customer_code)
            .with_for_update()
            .populate_existing()
            .first()
        )
        if not client or not client.is_prospect:
            return _client_not_found()
        check_version(client, expected_version)
        client.is_prospect = False
        client.lifecycle_status = 'client'
        client.prospect_stage = 'converted'
        client.updated_at = date.today()
        db.session.commit()
        return jsonify({
            'success': True,
            'message': 'Prospect successfully converted to client.',
            'customer_code': client.customer_code,
            'version': client.version,
            'data': _serialize_client_for_prospect_payload(client),
        }), 201

    except ValidationError as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Validation failed', 'details': exc.messages}), 422
    except VersionMismatchError as exc:
        db.session.rollback()
        return version_conflict_response(exc)
    except StaleDataError:
        return database_version_conflict()
    except Exception as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


# ─── Log Email ────────────────────────────────────────────────────────────────

@api_bp.route('/prospects/<prospect_id>/log-email', methods=['POST'])
def log_prospect_email(prospect_id):
    """Log mail-app opening and optionally schedule a next-year Account follow-up."""
    client = _get_client(prospect_id)
    if not client or not client.is_prospect:
        return _client_not_found()
    try:
        data = ProspectEmailLogSchema().load(request.get_json(silent=True) or {})
        client = models.Account.query.filter_by(
            customer_code=client.customer_code,
        ).with_for_update().populate_existing().one()
        rewrite_prospect_service.log_email(client, data)
        db.session.commit()
        return jsonify({
            'success': True, 'notes': client.notes, 'version': client.version,
            'follow_up_date': client.follow_up_date.isoformat() if client.follow_up_date else None,
        })
    except ValidationError as exc:
        db.session.rollback()
        return jsonify({
            'success': False, 'error': 'Validation failed',
            'message': 'Reload X-Dates and review the email follow-up request.', 'details': exc.messages,
        }), 422
    except PolicyRewriteQuoteError as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Prospect follow-up failed', 'message': str(exc)}), exc.status_code
    except VersionMismatchError as exc:
        db.session.rollback()
        return version_conflict_response(exc)
    except StaleDataError:
        return database_version_conflict()
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Could not save prospect email follow-up")
        return jsonify({
            'success': False, 'error': 'Server error', 'message': 'The prospect follow-up could not be saved.',
        }), 500


# ─── X-Dates Dashboard ────────────────────────────────────────────────────────

@api_bp.route('/prospects/x-dates', methods=['GET'])
def list_x_dates():
    """Return upcoming prospect x-dates as a flat list.

    An x-date is an open rewrite draft's effective x-date (follow-up override or start_date),
    excluding dismissed reminders, scoped by Account visibility.

    Query params:
      days     — look-ahead window in days (default 90)
      lob      — filter by line of business name (substring match)
      status   — filter by prospect lifecycle_status (excludes won/lost by default)
    """
    try:
        from app.auth import get_current_user
        options = ProspectXDatesQuerySchema().load(request.args.to_dict())
        result = rewrite_prospect_service.upcoming_x_dates(options, get_current_user())
        return jsonify({'success': True, 'data': result})

    except ValidationError as exc:
        return jsonify({
            'success': False, 'error': 'Validation failed',
            'message': 'Invalid X-Dates filters.', 'details': exc.messages,
        }), 422
    except SQLAlchemyError:
        logger.exception("Could not load prospect rewrite X-Dates")
        return jsonify({'success': False, 'error': 'Server error', 'message': 'Could not load X-Dates.'}), 500


class ProspectXDateActionSchema(Schema):
    action = fields.String(required=True, validate=validate.OneOf(['next_year', 'ignore']))
    version = fields.Integer(required=True, validate=validate.Range(min=1))


@api_bp.route('/prospects/x-dates/<int:quote_id>/action', methods=['POST'])
def act_on_x_date(quote_id):
    """Apply an X-date action ('next_year' or 'ignore') to an open prospect rewrite quote."""
    from app.auth import get_current_user
    from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError

    user = get_current_user()
    if user is None:
        return jsonify({'success': False, 'error': 'Unauthorized', 'message': 'Authentication required.'}), 401

    try:
        payload = ProspectXDateActionSchema().load(request.get_json(silent=True) or {})
        result = rewrite_prospect_service.apply_x_date_action(quote_id, payload, user)
        db.session.commit()
        return jsonify({'success': True, 'data': result})
    except ValidationError as exc:
        db.session.rollback()
        return jsonify({
            'success': False, 'error': 'Validation failed',
            'message': 'Invalid X-date action payload.', 'details': exc.messages,
        }), 422
    except VersionMismatchError as exc:
        db.session.rollback()
        return version_conflict_response(exc)
    except StaleDataError:
        db.session.rollback()
        return database_version_conflict()
    except PolicyRewriteQuoteError as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'X-date action failed', 'message': str(exc)}), exc.status_code
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Could not update prospect X-date %s", quote_id)
        return jsonify({'success': False, 'error': 'Server error', 'message': 'Could not update X-date.'}), 500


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
