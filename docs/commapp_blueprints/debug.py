"""
Debug endpoints for development and troubleshooting.

This blueprint provides utility endpoints for inspecting application state,
database configuration, and other diagnostic information during development.
"""

from flask import Blueprint, current_app, jsonify

bp = Blueprint("debug", __name__, url_prefix="/__debug")


@bp.route("/db-uri")
def db_uri():
    """
    Debug endpoint for local development to confirm which SQLite file is in use.
    
    Returns:
        JSON with database URI and resolved database path
    """
    try:
        db_path = current_app.config.get("DATABASE_PATH", "unknown")
        db_uri = current_app.config.get("SQLALCHEMY_DATABASE_URI", "unknown")
        
        return jsonify(
            {
                "SQLALCHEMY_DATABASE_URI": db_uri,
                "db_path": db_path,
            }
        )
    except Exception as e:
        return jsonify({"error": f"unable to determine db uri: {str(e)}"})


@bp.route("/config")
def config():
    """
    Debug endpoint to inspect non-sensitive configuration values.
    
    Returns:
        JSON with safe configuration keys and values
    """
    try:
        # Only expose safe config keys (exclude secrets)
        safe_keys = [
            "DEBUG",
            "TESTING",
            "DATABASE_PATH",
            "SQLALCHEMY_DATABASE_URI",
            "SQLALCHEMY_TRACK_MODIFICATIONS",
        ]
        
        safe_config = {
            key: current_app.config.get(key, "not set")
            for key in safe_keys
            if key in current_app.config
        }
        
        return jsonify(safe_config)
    except Exception as e:
        return jsonify({"error": f"unable to retrieve config: {str(e)}"})


@bp.route("/routes")
def routes():
    """
    Debug endpoint to list all registered routes in the application.
    
    Returns:
        JSON with list of route rules and their methods
    """
    try:
        route_list = []
        for rule in current_app.url_map.iter_rules():
            route_list.append(
                {
                    "endpoint": rule.endpoint,
                    "methods": sorted(rule.methods - {"HEAD", "OPTIONS"}),
                    "path": str(rule),
                }
            )
        
        # Sort by path for easier reading
        route_list.sort(key=lambda x: x["path"])
        
        return jsonify({"routes": route_list, "total": len(route_list)})
    except Exception as e:
        return jsonify({"error": f"unable to list routes: {str(e)}"})


def register(app):
    """Register debug blueprint with Flask app."""
    app.register_blueprint(bp)
