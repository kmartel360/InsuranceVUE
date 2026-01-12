"""
commapp_blueprints package

Place to implement and register Flask blueprints as we extract routes
from the large `app.py` file. `register_blueprints(app)` is a stable
entrypoint that `factory.create_app()` will call (if present).
"""
from typing import Any

def register_blueprints(app: Any) -> None:
    """Register blueprints on the provided Flask `app`.

    Start adding blueprint modules under this package and import/register
    them here. Keep this function idempotent.
    """
    # Register clients blueprint when available
    try:
        from . import clients

        clients.register(app)
    except Exception:
        # No-op if clients blueprint not present or registration fails
        pass
    # Register auth blueprint when available
    try:
        from . import auth

        auth.register(app)
    except Exception:
        pass
    # Register terms blueprint when available
    try:
        from . import terms

        terms.register(app)
    except Exception as e:
        print(f"[ERROR] Failed to register terms blueprint: {e}")
        import traceback
        traceback.print_exc()
    # Register documents blueprint when available
    try:
        from . import documents

        documents.register(app)
    except Exception:
        pass
    # Register exports blueprint when available (moved from top-level app.py)
    try:
        from . import exports

        exports.register(app)
    except Exception:
        pass
    # Register settings blueprint when available
    try:
        from . import settings

        settings.register(app)
    except Exception:
        pass
    # Register budget blueprint when available
    try:
        from . import budget

        budget.register(app)
    except Exception:
        pass
    # Register taxes blueprint when available
    try:
        from . import taxes

        taxes.register(app)
    except Exception:
        pass
    # Register reports blueprint when available
    try:
        from . import reports

        reports.register(app)
    except Exception:
        pass
    # Register contacts blueprint when available
    try:
        from . import contacts

        contacts.register(app)
    except Exception:
        pass
    # Register todos blueprint when available
    try:
        from . import todos

        todos.register(app)
    except Exception:
        pass
    # Register commercial blueprint when available
    try:
        from . import commercial

        commercial.register(app)
    except Exception as e:
        print(f"[ERROR] Failed to register commercial blueprint: {e}")
    # Register admin blueprint when available
    try:
        from . import admin

        admin.register(app)
    except Exception:
        pass
    # Register imports blueprint when available
    try:
        from . import imports

        imports.register(app)
    except Exception:
        pass
    # Register debug blueprint when available
    try:
        from . import debug

        debug.register(app)
    except Exception:
        pass
    # Register data_management blueprint when available
    try:
        from . import data_management

        app.register_blueprint(data_management.bp)
    except Exception:
        pass
    # Register sync blueprint when available
    try:
        from .sync import create_sync_blueprint

        app.register_blueprint(create_sync_blueprint())
    except Exception as e:
        print(f"[ERROR] Failed to register sync blueprint: {e}")
    # Register bulk operations blueprint when available
    try:
        from .bulk import create_bulk_blueprint

        app.register_blueprint(create_bulk_blueprint())
    except Exception as e:
        print(f"[ERROR] Failed to register bulk blueprint: {e}")
    # Register search blueprint when available
    try:
        from .search import create_search_blueprint

        app.register_blueprint(create_search_blueprint())
    except Exception as e:
        print(f"[ERROR] Failed to register search blueprint: {e}")
    # Register analytics blueprint when available
    try:
        from .analytics import create_analytics_blueprint

        app.register_blueprint(create_analytics_blueprint())
    except Exception as e:
        print(f"[ERROR] Failed to register analytics blueprint: {e}")
    # Register data integrity blueprint when available
    try:
        from .data_integrity import create_data_integrity_blueprint

        app.register_blueprint(create_data_integrity_blueprint())
    except Exception as e:
        print(f"[ERROR] Failed to register data_integrity blueprint: {e}")
    return
