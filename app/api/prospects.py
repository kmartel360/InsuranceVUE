"""
Prospects API — CRM pipeline for tracking potential clients before conversion.
"""
from datetime import datetime
from flask import jsonify, request
from app.extensions import db
from app.utils.audit import get_operator
from . import api_bp
import models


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
                'data': [p.to_dict() for p in pagination.items],
                'meta': {
                    'page': page,
                    'per_page': per_page,
                    'total': pagination.total,
                    'pages': pagination.pages,
                },
            })

        prospects = q.limit(per_page).all()
        return jsonify({'success': True, 'data': [p.to_dict() for p in prospects]})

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

        prospect = models.Prospect(
            brokerage_id=data.get('brokerage_id'),
            branch_id=data.get('branch_id'),
            assigned_user_id=data.get('assigned_user_id'),
            customer_type=data.get('customer_type', 'personal'),
            first_name=data.get('first_name'),
            last_name=data.get('last_name'),
            company_name=data.get('company_name'),
            phones=data.get('phones', []),
            emails=data.get('emails', []),
            address=data.get('address'),
            city=data.get('city'),
            province=data.get('province'),
            postal_code=data.get('postal_code'),
            source=data.get('source'),
            status=data.get('status', 'new'),
            lines_of_business_interest=data.get('lines_of_business_interest', []),
            estimated_annual_premium=data.get('estimated_annual_premium'),
            notes=data.get('notes'),
            follow_up_date=_parse_date(data.get('follow_up_date')),
        )
        db.session.add(prospect)
        db.session.commit()
        return jsonify({'success': True, 'data': prospect.to_dict()}), 201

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
    return jsonify({'success': True, 'data': prospect.to_dict()})


# ─── Update ───────────────────────────────────────────────────────────────────

@api_bp.route('/prospects/<int:prospect_id>', methods=['PUT'])
def update_prospect(prospect_id):
    """Update a prospect (partial — only supplied keys are changed)."""
    prospect = models.Prospect.query.get(prospect_id)
    if not prospect:
        return _prospect_not_found()

    try:
        data = request.get_json() or {}

        updatable = [
            'brokerage_id', 'branch_id', 'assigned_user_id',
            'customer_type', 'first_name', 'last_name', 'company_name',
            'phones', 'emails',
            'address', 'city', 'province', 'postal_code',
            'source', 'status',
            'lines_of_business_interest', 'estimated_annual_premium',
            'notes',
        ]
        for field in updatable:
            if field in data:
                setattr(prospect, field, data[field])

        if 'follow_up_date' in data:
            prospect.follow_up_date = _parse_date(data['follow_up_date'])

        prospect.updated_at = datetime.utcnow()
        db.session.commit()
        return jsonify({'success': True, 'data': prospect.to_dict()})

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
      writing_user_id  — override writing user on the new client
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

        # Mark prospect as won / converted
        prospect.status = 'won'
        prospect.converted_at = datetime.utcnow()
        prospect.converted_client_code = customer_code

        db.session.commit()
        return jsonify({
            'success': True,
            'message': 'Prospect successfully converted to client.',
            'customer_code': customer_code,
            'data': prospect.to_dict(),
        }), 201

    except Exception as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Server error', 'message': str(exc)}), 500


# ─── Utilities ────────────────────────────────────────────────────────────────

def _parse_date(value):
    """Safely parse an ISO date string or return None."""
    if not value:
        return None
    try:
        from datetime import date
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        return None
