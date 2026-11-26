"""
DEPRECATED(modernization): Legacy Insurer Statement API.

Retained temporarily for historical legacy statement workflows and locked down
behind ``statements.manage`` IAM permission.

Endpoints for creating, managing, and reconciling insurer statements.

Blueprint prefix: /api/statements   (registered on commissions_bp or api_bp)

Routes
------
POST   /api/statements/                     create statement header
GET    /api/statements/                     list statements (with filters)
GET    /api/statements/<id>                 get single statement + items
DELETE /api/statements/<id>                 delete an un-reconciled statement

POST   /api/statements/<id>/items           add line items to a statement
DELETE /api/statements/<id>/items/<item_id> remove an item

POST   /api/statements/<id>/auto-match      run auto-match
POST   /api/statements/<id>/items/<item_id>/match    manual match
POST   /api/statements/<id>/items/<item_id>/unmatch  unmatch

POST   /api/statements/<id>/reconcile       finalise & write ledger entries
GET    /api/statements/<id>/summary         stats for display
"""
from flask import Blueprint, g, request, jsonify
from datetime import date, datetime
from marshmallow import ValidationError

from app.extensions import db
from app.services import statement_service
from app.services.auth.permissions import user_has_permission
from app.services.auth.rbac import user_is_admin
from .schemas import (
    InsurerStatementInputSchema, StatementItemInputSchema,
    StatementItemUpdateSchema, ManualMatchSchema, ReconcileSchema,
)

statements_bp = Blueprint('statements', __name__, url_prefix='/statements')


@statements_bp.before_request
def _require_statements_manage():
    if request.method == 'OPTIONS':
        return None
    user = getattr(g, 'current_user', None)
    if user is None:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    if not (user_is_admin(user) or user_has_permission(user, 'statements.manage')):
        return jsonify({
            'success': False,
            'error': 'Forbidden',
            'required_permission': 'statements.manage',
        }), 403
    return None

_create_stmt_schema  = InsurerStatementInputSchema()
_item_schema         = StatementItemInputSchema()
_items_schema        = StatementItemInputSchema(many=True)
_item_update_schema  = StatementItemUpdateSchema()
_manual_match_schema = ManualMatchSchema()
_reconcile_schema    = ReconcileSchema()


# ── helpers ──────────────────────────────────────────────────────────────────

def _bad(msg, code=400):
    return jsonify({'success': False, 'error': msg}), code


def _ok(data, code=200):
    return jsonify({'success': True, **data}), code


# ── STATEMENT HEADER ─────────────────────────────────────────────────────────

@statements_bp.route('/', methods=['POST'])
def create_statement():
    """
    Create a new insurer statement header.

    Body:
        insurance_company_id  (required)
        statement_month       YYYY-MM (required)
        statement_date        YYYY-MM-DD (optional)
        reported_premium      number (optional)
        reported_commission   number (optional)
        file_name             string (optional)
        notes                 string (optional)
    """
    try:
        data = _create_stmt_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    try:
        stmt = statement_service.create_statement(
            insurance_company_id=data['insurance_company_id'],
            statement_month=data['statement_month'],
            statement_date=data['statement_date'],
            reported_premium=data['reported_premium'],
            reported_commission=data['reported_commission'],
            file_name=data['file_name'],
            notes=data['notes'],
        )
        db.session.commit()
        return _ok({'statement': stmt.to_dict()}, 201)
    except ValueError as e:
        db.session.rollback()
        return _bad(str(e))
    except Exception as e:
        db.session.rollback()
        return _bad(f'Failed to create statement: {e}', 500)


@statements_bp.route('/', methods=['GET'])
def list_statements():
    """
    List statements.

    Query params:
        insurance_company_id  filter by company
        statement_month       filter by month (YYYY-MM)
        status                filter by status
        page / per_page       pagination (default 1 / 20)
    """
    from models import InsurerStatement

    q = InsurerStatement.query

    company_id = request.args.get('insurance_company_id', type=int)
    month      = request.args.get('statement_month')
    status     = request.args.get('status')

    if company_id:
        q = q.filter_by(insurance_company_id=company_id)
    if month:
        q = q.filter_by(statement_month=month)
    if status:
        q = q.filter_by(status=status)

    q = q.order_by(InsurerStatement.statement_month.desc(),
                   InsurerStatement.id.desc())

    page     = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 20, type=int), 500)
    paged    = q.paginate(page=page, per_page=per_page, error_out=False)

    return _ok({
        'statements': [s.to_dict() for s in paged.items],
        'total': paged.total,
        'page': page,
        'per_page': per_page,
        'total_pages': paged.pages,
    })


@statements_bp.route('/<int:statement_id>', methods=['GET'])
def get_statement(statement_id):
    from models import InsurerStatement
    stmt = InsurerStatement.query.get_or_404(statement_id)
    return _ok({'statement': stmt.to_dict(include_items=True)})


@statements_bp.route('/<int:statement_id>', methods=['DELETE'])
def delete_statement(statement_id):
    from models import InsurerStatement
    stmt = InsurerStatement.query.get_or_404(statement_id)
    if stmt.status == 'reconciled':
        return _bad('Cannot delete a reconciled statement')
    db.session.delete(stmt)
    db.session.commit()
    return _ok({'deleted_id': statement_id})


# ── STATEMENT ITEMS ───────────────────────────────────────────────────────────

@statements_bp.route('/<int:statement_id>/items', methods=['POST'])
def add_items(statement_id):
    """
    Add line items.  Body must be either a single item object or a list.

    Each item:
        raw_policy_number  (required)
        raw_commission     (required)
        raw_transaction_type, raw_premium, raw_commission_rate,
        raw_insured_name, notes  (all optional)
    """
    raw = request.get_json() or {}
    raw_list = raw if isinstance(raw, list) else [raw]

    try:
        items = _items_schema.load(raw_list)
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    try:
        created = statement_service.add_items(statement_id, items)
        db.session.commit()
        return _ok({'added': len(created), 'items': [i.to_dict() for i in created]}, 201)
    except ValueError as e:
        db.session.rollback()
        return _bad(str(e))
    except Exception as e:
        db.session.rollback()
        return _bad(f'Failed to add items: {e}', 500)


@statements_bp.route('/<int:statement_id>/items/<int:item_id>', methods=['DELETE'])
def delete_item(statement_id, item_id):
    from models import StatementItem
    item = StatementItem.query.filter_by(
        id=item_id, statement_id=statement_id
    ).first_or_404()
    if item.statement.status == 'reconciled':
        return _bad('Cannot delete an item from a reconciled statement')
    db.session.delete(item)
    db.session.commit()
    return _ok({'deleted_id': item_id})


@statements_bp.route('/<int:statement_id>/items/<int:item_id>', methods=['PATCH'])
def update_item(statement_id, item_id):
    """Update raw fields or notes on an unmatched item."""
    from models import StatementItem
    item = StatementItem.query.filter_by(
        id=item_id, statement_id=statement_id
    ).first_or_404()
    if item.statement.status == 'reconciled':
        return _bad('Cannot edit an item on a reconciled statement')

    try:
        data = _item_update_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    for field, value in data.items():
        setattr(item, field, value)

    db.session.commit()
    return _ok({'item': item.to_dict()})


# ── MATCHING ─────────────────────────────────────────────────────────────────

@statements_bp.route('/<int:statement_id>/auto-match', methods=['POST'])
def auto_match(statement_id):
    """Run automatic matching on all unmatched items."""
    try:
        result = statement_service.auto_match(statement_id)
        db.session.commit()
        return _ok(result)
    except ValueError as e:
        db.session.rollback()
        return _bad(str(e))
    except Exception as e:
        db.session.rollback()
        return _bad(f'Auto-match failed: {e}', 500)


@statements_bp.route('/<int:statement_id>/items/<int:item_id>/match', methods=['POST'])
def manual_match(statement_id, item_id):
    """
    Manually match an item to a PolicyTransaction.

    Body:
        policy_event_id  (required)
        notes            (optional)
    """
    try:
        data = _manual_match_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    try:
        item = statement_service.manual_match_item(
            item_id=item_id,
            policy_event_id=data['policy_event_id'],
            notes=data['notes'],
        )
        db.session.commit()
        return _ok({'item': item.to_dict()})
    except ValueError as e:
        db.session.rollback()
        return _bad(str(e))
    except Exception as e:
        db.session.rollback()
        return _bad(f'Match failed: {e}', 500)


@statements_bp.route('/<int:statement_id>/items/<int:item_id>/unmatch', methods=['POST'])
def unmatch(statement_id, item_id):
    """Remove match linkage from an item."""
    try:
        item = statement_service.unmatch_item(item_id)
        db.session.commit()
        return _ok({'item': item.to_dict()})
    except ValueError as e:
        db.session.rollback()
        return _bad(str(e))
    except Exception as e:
        db.session.rollback()
        return _bad(f'Unmatch failed: {e}', 500)


# ── RECONCILIATION ────────────────────────────────────────────────────────────

@statements_bp.route('/<int:statement_id>/reconcile', methods=['POST'])
def reconcile(statement_id):
    """
    Finalise the statement: write COMMISSION_RECEIVED ledger entries,
    mark status reconciled (or discrepancy).

    Body:
        allow_unmatched  bool, default false
    """
    try:
        data = _reconcile_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422

    allow_unmatched = data['allow_unmatched']

    try:
        result = statement_service.reconcile_statement(
            statement_id=statement_id,
            allow_unmatched=allow_unmatched,
        )
        db.session.commit()
        return _ok(result)
    except ValueError as e:
        db.session.rollback()
        return _bad(str(e))
    except Exception as e:
        db.session.rollback()
        return _bad(f'Reconciliation failed: {e}', 500)


@statements_bp.route('/<int:statement_id>/summary', methods=['GET'])
def summary(statement_id):
    """Stats overview for a statement (match/discrepancy counts, totals)."""
    try:
        result = statement_service.get_statement_summary(statement_id)
        return _ok({'summary': result})
    except ValueError as e:
        return _bad(str(e), 404)
    except Exception as e:
        return _bad(f'Failed to load summary: {e}', 500)


# ─────────────────────────────────────────────────────────────────────────────
# Backfill – create BillingLedger entries for existing PolicyTransaction rows
# ─────────────────────────────────────────────────────────────────────────────

@statements_bp.route('/backfill-ledger', methods=['POST'])
def backfill_ledger():
    """Idempotent backfill: write BillingLedger entries for every PolicyTransaction
    that does not yet have any ledger rows.

    POST /api/statements/backfill-ledger
    Body (optional JSON):
      { "dry_run": true }   – report counts without writing anything
    """
    from app.services import ledger_service

    data = request.get_json() or {}
    dry_run = bool(data.get('dry_run', False))

    try:
        result = ledger_service.backfill_ledger_entries(dry_run=dry_run)
        return _ok({
            'message': 'Backfill complete' if not dry_run else 'Dry run complete',
            **result,
        })
    except Exception as e:
        db.session.rollback()
        return _bad(f'Backfill failed: {e}', 500)
