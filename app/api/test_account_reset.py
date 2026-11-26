"""DEPRECATED(modernization): Superseded by FastAPI router ``app/routers/accounts.py``
and ``app/services/crm/test_account_reset_crm_service.py`` (Track A Slice A4a).

Unregistered from ``app/api/__init__.py``; kept temporarily for reference until final Flask removal.
"""

import logging

from flask import jsonify, request
from marshmallow import ValidationError
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm.exc import StaleDataError

import models
from app.auth import get_current_user
from app.extensions import db, limiter
from app.services import test_account_reset_service as service
from app.utils.audit import create_audit_log
from app.utils.optimistic_locking import check_version, VersionMismatchError, version_conflict_response
from . import api_bp
from .schemas import TestAccountDeleteSchema, TestAccountMarkSchema
from .utils import account_in_scope, require_admin

logger = logging.getLogger(__name__)


def _account(customer_code, *, lock=True):
    query = models.Account.query.filter_by(customer_code=customer_code).populate_existing()
    account = (query.with_for_update() if lock else query).first_or_404()
    if not account_in_scope(get_current_user(), account):
        from flask import abort
        abort(404)
    return account


def _error(error, status):
    return jsonify({"success": False, "error": "Test reset refused", "message": str(error)}), status


def _cleanup(receipt):
    identity = receipt.id
    try:
        service.cleanup_files(receipt)
    except (OSError, service.TestResetError, DBAPIError):
        db.session.rollback()
        logger.exception("Test reset %s committed; physical file cleanup still pending", identity)
        return jsonify({
            "success": True,
            "data": {"reset_id": identity, "cleanup_pending": True},
            "message": "Database records were deleted, but file cleanup is pending. Retry cleanup; do not repeat the reset.",
        }), 202
    return jsonify({"success": True, "data": {"reset_id": identity, "cleanup_pending": False}})


@api_bp.route("/accounts/<customer_code>/test-reset", methods=["GET", "PUT", "DELETE"])
@limiter.limit("30 per hour")
def test_account_reset(customer_code):
    error = require_admin()
    if error:
        return error
    try:
        if request.method == "GET":
            account = _account(customer_code, lock=False)
            available = service.enabled()
            result = {
                "enabled": available, "is_test_data": account.is_test_data,
                "version": account.version, "preview": None,
            }
            if available and account.is_test_data:
                result["preview"] = service.preview(account)[0]
            return jsonify({"success": True, "data": result})
        schema = TestAccountMarkSchema() if request.method == "PUT" else TestAccountDeleteSchema()
        data = schema.load(request.get_json(silent=True) or {})
        service.require_enabled(lock=True)
        service.lock_reset_tables()
        account = _account(customer_code)
        check_version(account, data["version"])
        if data["confirmation_code"] != customer_code:
            raise service.TestResetError("Type the exact Account code to confirm.", 422)
        if request.method == "PUT":
            old = account.is_test_data
            account.is_test_data = data["is_test_data"]
            create_audit_log(db, "update", "account", customer_code, changes={
                "is_test_data": {"old": old, "new": account.is_test_data},
            }, note="Administrator explicitly changed fake-test-data designation.")
            db.session.commit()
            return jsonify({"success": True, "data": {
                "is_test_data": account.is_test_data, "version": account.version,
            }})
        receipt = service.delete_rows(account, data["preview_token"])
    except ValidationError as exc:
        db.session.rollback()
        return jsonify({"success": False, "error": "Validation failed", "details": exc.messages}), 422
    except VersionMismatchError as exc:
        db.session.rollback()
        return version_conflict_response(exc)
    except service.TestResetError as exc:
        db.session.rollback()
        return _error(exc, exc.status)
    except OSError:
        db.session.rollback()
        logger.exception("Could not safely inspect test account storage before reset")
        return _error("Cannot inspect document storage safely. No reset was committed. Check permissions and reload.", 409)
    except (DBAPIError, StaleDataError):
        db.session.rollback()
        logger.exception("Test account reset failed before commit")
        return _error("Reset could not acquire its locks or satisfy database constraints. No reset was committed. Reload and review.", 409)
    return _cleanup(receipt)


@api_bp.route("/test-account-resets/pending", methods=["GET"])
def pending_test_account_resets():
    error = require_admin()
    if error:
        return error
    rows = models.TestAccountReset.query.filter_by(completed_at=None).order_by(
        models.TestAccountReset.created_at,
    ).all()
    return jsonify({"success": True, "data": [{
        "reset_id": row.id, "customer_code": row.customer_code,
        "created_at": row.created_at.isoformat(),
    } for row in rows]})


@api_bp.route("/test-account-resets/<reset_id>/cleanup", methods=["POST"])
@limiter.limit("30 per hour")
def retry_test_account_cleanup(reset_id):
    error = require_admin()
    if error:
        return error
    try:
        service.require_enabled(lock=True)
        receipt = models.TestAccountReset.query.filter_by(id=reset_id).with_for_update().first_or_404()
        return _cleanup(receipt)
    except service.TestResetError as exc:
        db.session.rollback()
        return _error(exc, exc.status)
    except DBAPIError:
        db.session.rollback()
        logger.exception("Could not lock test reset cleanup receipt")
        return _error("Cleanup could not acquire its database locks. Retry later.", 409)
