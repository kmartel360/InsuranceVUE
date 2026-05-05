"""
Short Rate Cancellation Table API

Endpoints:
  GET    /short-rate/tables                  list tables (filter by company/LOB)
  POST   /short-rate/tables                  create table
  GET    /short-rate/tables/<id>             get single table
  PUT    /short-rate/tables/<id>             update table
  DELETE /short-rate/tables/<id>            soft-delete (is_active=False)
  POST   /short-rate/calculate              compute short rate for a cancellation
"""
from decimal import Decimal, ROUND_HALF_UP
from datetime import date

from flask import Blueprint, request, jsonify
from marshmallow import ValidationError

from app.extensions import db
from models import ShortRateCancellationTable, InsuranceCompany, LineOfBusiness
from .schemas import ShortRateCancellationTableSchema, ShortRateCalculateSchema
from .utils import register_error_handlers

short_rate_bp = Blueprint('short_rate', __name__, url_prefix='/short-rate')
register_error_handlers(short_rate_bp)

_table_schema = ShortRateCancellationTableSchema()
_tables_schema = ShortRateCancellationTableSchema(many=True)
_calc_schema = ShortRateCalculateSchema()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _validate_tiers(table_type: str, tiers: list) -> str | None:
    """Return an error string or None if tiers are valid."""
    if not isinstance(tiers, list) or len(tiers) == 0:
        return "tiers must be a non-empty list"
    for i, tier in enumerate(tiers):
        if not isinstance(tier, dict):
            return f"tier[{i}] must be an object"
        if not isinstance(tier.get('day_from'), int) or not isinstance(tier.get('day_to'), int):
            return f"tier[{i}] must have integer day_from and day_to"
        if tier['day_from'] > tier['day_to']:
            return f"tier[{i}] day_from must be <= day_to"
        if table_type == 'lookup':
            if not isinstance(tier.get('retained_pct'), (int, float)):
                return f"tier[{i}] lookup tier must have numeric retained_pct"
        elif table_type == 'formula':
            formula = tier.get('formula')
            if formula not in ('pro_rata', 'pro_rata_plus_penalty'):
                return f"tier[{i}] formula must be 'pro_rata' or 'pro_rata_plus_penalty'"
            if formula == 'pro_rata_plus_penalty':
                if not isinstance(tier.get('penalty_pct'), (int, float)):
                    return f"tier[{i}] pro_rata_plus_penalty tier must have numeric penalty_pct"
    return None


def _calculate(table: ShortRateCancellationTable, annual_premium: Decimal,
               start_date: date, cancellation_date: date) -> dict:
    """
    Compute short rate retention and refund.

    days_in_force = cancellation_date - start_date  (inclusive of start, exclusive of cancel)
    term_days     = same value (per business rule: term = days in force)
    """
    days_in_force = (cancellation_date - start_date).days
    if days_in_force < 0:
        raise ValueError("cancellation_date must be after start_date")

    tiers = table.tiers or []

    # Find matching tier
    matching_tier = None
    for tier in tiers:
        if tier['day_from'] <= days_in_force <= tier['day_to']:
            matching_tier = tier
            break

    # If beyond last tier, use final tier
    if matching_tier is None and tiers:
        last = tiers[-1]
        if days_in_force > last['day_to']:
            matching_tier = last

    if matching_tier is None:
        raise ValueError(f"No tier found for {days_in_force} days in force")

    two = Decimal('0.01')

    if table.table_type == 'lookup':
        retained_pct = Decimal(str(matching_tier['retained_pct']))
        retained_amount = (annual_premium * retained_pct / 100).quantize(two, ROUND_HALF_UP)
        pro_rata_earned = None
        penalty_pct = None
        penalty_amount = None
    else:
        # formula type
        pro_rata_earned = (annual_premium * days_in_force / 365).quantize(two, ROUND_HALF_UP)
        if matching_tier['formula'] == 'pro_rata':
            retained_amount = pro_rata_earned
            retained_pct = (pro_rata_earned / annual_premium * 100).quantize(two, ROUND_HALF_UP)
            penalty_pct = Decimal('0')
            penalty_amount = Decimal('0')
        else:
            penalty_pct = Decimal(str(matching_tier['penalty_pct']))
            penalty_amount = (annual_premium * penalty_pct / 100).quantize(two, ROUND_HALF_UP)
            retained_amount = (pro_rata_earned + penalty_amount).quantize(two, ROUND_HALF_UP)
            retained_pct = (retained_amount / annual_premium * 100).quantize(two, ROUND_HALF_UP)

    refund_amount = (annual_premium - retained_amount).quantize(two, ROUND_HALF_UP)
    # Refund can't be negative
    if refund_amount < 0:
        refund_amount = Decimal('0')
        retained_amount = annual_premium

    return {
        'days_in_force': days_in_force,
        'annual_premium': str(annual_premium),
        'table_type': table.table_type,
        'tier': matching_tier,
        'retained_pct': str(retained_pct),
        'retained_amount': str(retained_amount),
        'refund_amount': str(refund_amount),
        'pro_rata_earned': str(pro_rata_earned) if pro_rata_earned is not None else None,
        'penalty_pct': str(penalty_pct) if penalty_pct is not None else None,
        'penalty_amount': str(penalty_amount) if penalty_amount is not None else None,
    }


# ---------------------------------------------------------------------------
# Routes — CRUD
# ---------------------------------------------------------------------------

@short_rate_bp.route('/tables', methods=['GET'])
def list_tables():
    insurance_company_id = request.args.get('insurance_company_id', type=int)
    line_of_business_id  = request.args.get('line_of_business_id',  type=int)
    include_inactive     = request.args.get('include_inactive', 'false').lower() == 'true'

    q = ShortRateCancellationTable.query
    if insurance_company_id:
        q = q.filter_by(insurance_company_id=insurance_company_id)
    if line_of_business_id is not None:
        from sqlalchemy import or_
        q = q.filter(
            (ShortRateCancellationTable.line_of_business_id == line_of_business_id) |
            ShortRateCancellationTable.line_of_business_id.is_(None)
        )
    if not include_inactive:
        q = q.filter_by(is_active=True)

    tables = q.order_by(ShortRateCancellationTable.name).all()
    return jsonify({'data': _tables_schema.dump(tables)}), 200


@short_rate_bp.route('/tables', methods=['POST'])
def create_table():
    body = request.get_json() or {}
    try:
        table = _table_schema.load(body)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    err_msg = _validate_tiers(table.table_type, table.tiers or [])
    if err_msg:
        return jsonify({'error': err_msg}), 422

    db.session.add(table)
    db.session.commit()
    return jsonify({'data': _table_schema.dump(table)}), 201


@short_rate_bp.route('/tables/<int:table_id>', methods=['GET'])
def get_table(table_id):
    table = ShortRateCancellationTable.query.get_or_404(table_id)
    return jsonify({'data': _table_schema.dump(table)}), 200


@short_rate_bp.route('/tables/<int:table_id>', methods=['PUT'])
def update_table(table_id):
    table = ShortRateCancellationTable.query.get_or_404(table_id)
    body = request.get_json() or {}
    try:
        table = _table_schema.load(body, instance=table, partial=True)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    if table.tiers:
        err_msg = _validate_tiers(table.table_type, table.tiers)
        if err_msg:
            return jsonify({'error': err_msg}), 422

    db.session.commit()
    return jsonify({'data': _table_schema.dump(table)}), 200


@short_rate_bp.route('/tables/<int:table_id>', methods=['DELETE'])
def delete_table(table_id):
    table = ShortRateCancellationTable.query.get_or_404(table_id)
    table.is_active = False
    db.session.commit()
    return jsonify({'message': 'Table deactivated'}), 200


# ---------------------------------------------------------------------------
# Routes — Calculator
# ---------------------------------------------------------------------------

@short_rate_bp.route('/calculate', methods=['POST'])
def calculate():
    body = request.get_json() or {}
    try:
        data = _calc_schema.load(body)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    table = ShortRateCancellationTable.query.get(data['table_id'])
    if not table or not table.is_active:
        return jsonify({'error': 'Short rate table not found or inactive'}), 404

    try:
        result = _calculate(
            table,
            Decimal(str(data['annual_premium'])),
            data['start_date'],
            data['cancellation_date'],
        )
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

    result['table_name'] = table.name
    result['table_id'] = table.id
    return jsonify({'data': result}), 200
