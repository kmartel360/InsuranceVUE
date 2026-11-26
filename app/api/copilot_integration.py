"""DEPRECATED(modernization): Legacy Flask GitHub Copilot OAuth blueprint superseded by ``app/routers/oauth.py``.

Unregistered from ``app/api/__init__.py``. Safe to delete once OAuth migration soak completes.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from flask import Blueprint, current_app, g, jsonify, redirect, request
from sqlalchemy import update

from app.extensions import db
from app.api.schemas import CopilotCampaignBriefSchema
from app.services.copilot import campaign_copy_service
from app.services.copilot import github_oauth_service as github_oauth
from app.utils.audit import create_audit_log
import models

logger = logging.getLogger(__name__)

copilot_integration_bp = Blueprint(
    "copilot_integration", __name__, url_prefix="/copilot/github"
)


def _frontend_redirect(result: str) -> str:
    base = current_app.config.get("FRONTEND_URL", "http://localhost:5173").rstrip("/")
    return f"{base}/account-settings?tab=integrations&{result}"


@copilot_integration_bp.get("/status")
def status():
    user = getattr(g, "current_user", None)
    if not user:
        return jsonify({"error": "Authentication required"}), 401
    return jsonify({
        "configured": github_oauth.is_configured(),
        "connected": bool(user.github_copilot_access_token),
        "username": user.github_copilot_username,
        "connected_at": user.github_copilot_connected_at.isoformat() if user.github_copilot_connected_at else None,
    })


@copilot_integration_bp.get("/connect-url")
def connect_url():
    user = getattr(g, "current_user", None)
    if not user:
        return jsonify({"error": "Authentication required"}), 401
    if not github_oauth.is_configured():
        return jsonify({"error": "GitHub Copilot integration is not configured."}), 503
    state = github_oauth.make_state_token(user.id)
    return jsonify({"auth_url": github_oauth.build_authorization_url(state)})


@copilot_integration_bp.post("/campaign-copy")
def campaign_copy():
    user = getattr(g, "current_user", None)
    if not user:
        return jsonify({"error": "Authentication required"}), 401
    if not user.github_copilot_access_token:
        return jsonify({"error": "Connect your GitHub Copilot account to continue."}), 409

    from marshmallow import ValidationError

    try:
        brief = CopilotCampaignBriefSchema().load(request.get_json(silent=True) or {})
    except ValidationError as err:
        return jsonify({"error": "Validation failed", "details": err.messages}), 422

    try:
        generated = campaign_copy_service.generate_campaign_copy(user.id, brief)
    except github_oauth.CopilotIntegrationError as exc:
        message = str(exc)
        status_code = 409 if message.startswith(("Connect", "Reconnect")) else 502
        return jsonify({"error": "Copilot request failed", "message": message}), status_code
    except Exception as exc:
        logger.warning("Copilot campaign generation failed for user %s (%s)", user.id, type(exc).__name__)
        return jsonify({
            "error": "Copilot request failed",
            "message": "Copilot could not generate campaign copy. Please try again.",
        }), 502

    create_audit_log(
        db,
        operation="generate",
        entity_type="copilot_campaign_copy",
        entity_id=user.id,
        note=f"Generated campaign copy for {brief['audience']} audience on {', '.join(brief['platforms'])}.",
    )
    db.session.commit()
    return jsonify({"success": True, "data": generated})


@copilot_integration_bp.get("/callback")
def callback():
    if request.args.get("error"):
        return redirect(_frontend_redirect("copilot_error=access_denied"))

    code = request.args.get("code", "")
    state = request.args.get("state", "")
    state_data = github_oauth.verify_state_token(state) if state else None
    if not code or not state_data:
        return redirect(_frontend_redirect("copilot_error=state_invalid"))

    user = db.session.get(models.User, state_data.get("user_id"))
    if not user or not user.active:
        return redirect(_frontend_redirect("copilot_error=user_not_found"))

    try:
        token_data = github_oauth.exchange_code(code)
        github_user = github_oauth.get_github_user(token_data["access_token"])
        linked_user = models.User.query.filter(
            models.User.github_copilot_user_id == github_user["id"],
            models.User.id != user.id,
        ).first()
        if linked_user:
            return redirect(_frontend_redirect("copilot_error=account_already_linked"))

        user.github_copilot_access_token = github_oauth.encrypt_token(token_data["access_token"])
        user.github_copilot_refresh_token = github_oauth.encrypt_token(token_data.get("refresh_token"))
        user.github_copilot_access_token_expires_at = github_oauth.expires_at(token_data, "expires_in")
        user.github_copilot_refresh_token_expires_at = github_oauth.expires_at(
            token_data, "refresh_token_expires_in"
        )
        user.github_copilot_user_id = github_user["id"]
        user.github_copilot_username = github_user["login"][:39]
        user.github_copilot_connected_at = datetime.now(timezone.utc).replace(tzinfo=None)
        g.current_user = user
        create_audit_log(
            db,
            operation="connect",
            entity_type="user_github_copilot",
            entity_id=user.id,
            note=f"GitHub account {user.github_copilot_username} connected.",
        )
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.warning(
            "GitHub Copilot account connection failed for user %s (%s)",
            user.id,
            type(exc).__name__,
        )
        return redirect(_frontend_redirect("copilot_error=connection_failed"))

    logger.info("GitHub Copilot account connected for user %s (%s)", user.id, user.github_copilot_username)
    return redirect(_frontend_redirect("copilot_connected=1"))


@copilot_integration_bp.delete("/disconnect")
def disconnect():
    user = getattr(g, "current_user", None)
    if not user:
        return jsonify({"error": "Authentication required"}), 401
    db.session.execute(
        update(models.User)
        .where(models.User.id == user.id)
        .values(
            github_copilot_access_token=None,
            github_copilot_refresh_token=None,
            github_copilot_access_token_expires_at=None,
            github_copilot_refresh_token_expires_at=None,
            github_copilot_user_id=None,
            github_copilot_username=None,
            github_copilot_connected_at=None,
        )
    )
    create_audit_log(
        db,
        operation="disconnect",
        entity_type="user_github_copilot",
        entity_id=user.id,
        note="GitHub Copilot account disconnected.",
    )
    db.session.commit()
    return jsonify({"message": "GitHub Copilot account disconnected."})