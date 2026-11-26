"""Earnings, dashboard and Book of Business reports for rewrite policies."""

from flask import Blueprint, jsonify, request
from marshmallow import ValidationError

from app.auth import get_current_user
from app.extensions import db
from app.utils.core.audit import create_audit_log
from app.services.policy import rewrite_analytics as reporting
from app.services.policy import rewrite_dashboard_service as dashboard_service
from .policy_rewrite_analytics_schemas import (
    RewriteBookOfBusinessQuerySchema,
    RewriteCommissionTrendQuerySchema,
    RewriteDashboardStatsQuerySchema,
    RewriteEarningsMonthQuerySchema,
    RewriteEarningsQuerySchema,
    RewriteReconcileSchema,
)
from .utils import register_error_handlers


bp = Blueprint("policy_rewrite_analytics", __name__, url_prefix="/policy-rewrite/analytics")
register_error_handlers(bp)

_earnings_query = RewriteEarningsQuerySchema()
_month_query = RewriteEarningsMonthQuerySchema()
_book_query = RewriteBookOfBusinessQuerySchema()
_dashboard_query = RewriteDashboardStatsQuerySchema()
_trend_query = RewriteCommissionTrendQuerySchema()
_reconcile_body = RewriteReconcileSchema()


def _failure(message, status, *, label="Rewrite analytics request failed", details=None):
    payload = {"success": False, "error": label, "message": message}
    if details is not None:
        payload["details"] = details
    return jsonify(payload), status


def _load_query(schema):
    try:
        return schema.load(request.args), None
    except ValidationError as error:
        return None, error.messages


def _authenticated_user():
    user = get_current_user()
    if user is None:
        return None, _failure("Authentication required.", 401, label="Unauthorized")
    return user, None


@bp.route("/earnings", methods=["GET"])
def get_rewrite_earnings():
    user, error = _authenticated_user()
    if error:
        return error
    data, errors = _load_query(_earnings_query)
    if errors:
        return _failure("Invalid query parameters.", 422, label="Validation failed", details=errors)
    report = reporting.earnings(user.id, data["fiscal_year"])
    return jsonify({"success": True, "data": report})


@bp.route("/earnings/month-details", methods=["GET"])
def get_rewrite_earnings_month_detail():
    user, error = _authenticated_user()
    if error:
        return error
    data, errors = _load_query(_month_query)
    if errors:
        return _failure("Invalid query parameters.", 422, label="Validation failed", details=errors)
    report = reporting.earnings_month_detail(user.id, data["month"])
    return jsonify({"success": True, "data": report})


@bp.route("/book-of-business", methods=["GET"])
def get_rewrite_book_of_business():
    user, error = _authenticated_user()
    if error:
        return error
    data, errors = _load_query(_book_query)
    if errors:
        return _failure("Invalid query parameters.", 422, label="Validation failed", details=errors)
    report = reporting.book_of_business(user.id, active_only=data["active_only"])
    return jsonify({"success": True, "data": report})


@bp.route("/earnings/transactions/<ledger>/<int:transaction_id>/reconcile", methods=["PATCH"])
def set_rewrite_transaction_reconciled(ledger, transaction_id):
    user, error = _authenticated_user()
    if error:
        return error
    if ledger not in reporting.LEDGERS:
        return _failure("Transaction not found.", 404, label="Not found")
    try:
        data = _reconcile_body.load(request.get_json(silent=True) or {})
    except ValidationError as err:
        return _failure("Invalid request body.", 422, label="Validation failed", details=err.messages)
    try:
        transaction, before = reporting.set_reconciled(
            user.id, ledger, transaction_id, data["reconciled"], user.id,
        )
    except reporting.RewriteReconciliationError as err:
        db.session.rollback()
        return _failure(str(err), err.status_code)
    after = reporting.reconciliation_state(transaction)
    create_audit_log(
        db,
        operation="update",
        entity_type=f"policy_rewrite_{ledger}_transaction",
        entity_id=transaction.id,
        changes={"action": "reconcile", "before": before, "after": after},
        note="Rewrite earnings reconciliation checkmark.",
    )
    db.session.commit()
    return jsonify({"success": True, "data": {"id": transaction.id, "ledger": ledger, **after}})


@bp.route("/dashboard/stats", methods=["GET"])
def get_rewrite_dashboard_stats():
    user, error = _authenticated_user()
    if error:
        return error
    data, errors = _load_query(_dashboard_query)
    if errors:
        return _failure("Invalid query parameters.", 422, label="Validation failed", details=errors)
    stats = reporting.dashboard_month_stats(user.id, data["months"])
    return jsonify({"success": True, "data": stats})


@bp.route("/dashboard/policy-counts", methods=["GET"])
def get_rewrite_policy_counts():
    user, error = _authenticated_user()
    if error:
        return error
    return jsonify({"success": True, "data": reporting.policy_counts(user.id)})


@bp.route("/dashboard/summary", methods=["GET"])
def get_rewrite_dashboard_summary():
    user, error = _authenticated_user()
    if error:
        return error
    return jsonify({"success": True, "data": dashboard_service.dashboard_summary(user)})


@bp.route("/commission-trend", methods=["GET"])
def get_rewrite_commission_trend():
    user, error = _authenticated_user()
    if error:
        return error
    data, errors = _load_query(_trend_query)
    if errors:
        return _failure("Invalid query parameters.", 422, label="Validation failed", details=errors)
    return jsonify({"success": True, "data": reporting.commission_trend(user.id, data["months"])})
