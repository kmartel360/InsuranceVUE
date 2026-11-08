"""Read-only Earnings and Book of Business reports for rewrite policies."""

from flask import Blueprint, jsonify, request
from marshmallow import ValidationError

from app.auth import get_current_user
from app.services.policy import rewrite_analytics as reporting
from .policy_rewrite_analytics_schemas import (
    RewriteBookOfBusinessQuerySchema,
    RewriteEarningsMonthQuerySchema,
    RewriteEarningsQuerySchema,
)
from .utils import register_error_handlers


bp = Blueprint("policy_rewrite_analytics", __name__, url_prefix="/policy-rewrite/analytics")
register_error_handlers(bp)

_earnings_query = RewriteEarningsQuerySchema()
_month_query = RewriteEarningsMonthQuerySchema()
_book_query = RewriteBookOfBusinessQuerySchema()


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
