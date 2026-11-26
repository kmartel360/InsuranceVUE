# v2026.08.06
import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import Flask, request
from .config import Config
from .extensions import db, migrate, ma, cors, admin, sess, apifairy, limiter
import click

logger = logging.getLogger(__name__)


def _configure_logging(app: Flask) -> None:
    """Configure unified structured logging (stdout + rotating instance/logs/app.log)."""
    from .observability import configure_logging

    configure_logging(
        log_level=str(app.config.get('LOG_LEVEL', 'INFO')),
        instance_path=app.instance_path,
    )
    # Route Flask's app.logger purely through the unified root structlog handlers
    app.logger.handlers.clear()
    app.logger.propagate = True
    app.logger.info(
        'Logging initialised → %s/logs/app.log (level=%s)',
        app.instance_path,
        app.config.get('LOG_LEVEL', 'INFO'),
    )


def create_app(config_object=Config):
    app = Flask(__name__)
    app.config.from_object(config_object)

    _configure_logging(app)

    # Log configuration
    logger.debug("[CONFIG] MAX_CONTENT_LENGTH: %s", app.config.get('MAX_CONTENT_LENGTH'))
    logger.debug("[CONFIG] TEMPLATE_FOLDER: %s", app.config.get('TEMPLATE_FOLDER'))

    # initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    ma.init_app(app)

    # CORS — configured here (inside create_app) so the app-factory init_app
    # pattern reliably picks up the resources dict...
    import os as _os
    _cors_prod = "https://insure.kmartel.com,https://insurance.kmartel.com,https://api.kmartel.com,https://localhost,capacitor://localhost"
    _cors_dev  = "http://localhost:5173,http://localhost:3000,http://localhost:3001,http://localhost:8080"
    _cors_raw  = _os.getenv(
        "CORS_ORIGINS",
        f"{_cors_prod},{_cors_dev}" if _os.getenv("FLASK_ENV", "production") == "development" else _cors_prod,
    )
    _cors_allowed = [o.strip() for o in _cors_raw.split(",") if o.strip()]
    _cors_opts = dict(
        origins=_cors_allowed,
        supports_credentials=True,
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "x-operator", "X-Operator", "X-CSRF-Token", "X-Request-ID"],
        expose_headers=["Content-Type", "Authorization", "X-CSRF-Token", "X-Request-ID"],
    )
    cors.init_app(app, resources={r"/api/*": _cors_opts, r"/auth/*": _cors_opts})
    
    # Pass existing db instance to Flask-Session
    app.config['SESSION_SQLALCHEMY'] = db
    sess.init_app(app)
    
    apifairy.init_app(app)
    limiter.init_app(app)

    # Import models and admin helpers lazily to ensure db metadata is available
    # application models (project root)
    import models as app_models

    # Initialize Flask-Admin via dedicated admin module (custom views)
    from .admin_views import init_admin
    try:
        init_admin(app, admin, db)
    except Exception:
        # If the DB/tables aren't present yet or an optional dependency is missing,
        # log the error but continue so CLI commands (init-db) still work during setup.
        import logging
        logging.getLogger(__name__).exception("Warning: Admin initialization failed")

    # Register application blueprints
    # NOTE: /api/auth/* is now served natively by FastAPI (app/routers/auth.py).
    # `load_user_from_token` remains wired here for unmigrated Flask routes only.
    from .views import main_bp
    from .auth import load_user_from_token
    from .api import api_bp
    from .api.template import document_template_bp
    from .api.document_templates import document_templates_bp  # Document Templates module
    from .api.commercial_app import commercial_app_bp
    from .api.google_auth import google_auth_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(google_auth_bp)
    app.register_blueprint(document_template_bp)
    app.register_blueprint(document_templates_bp)  # Document Templates module
    app.register_blueprint(commercial_app_bp)  # Commercial Application Builder module
    
    # Register request correlation context before auth middleware so Flask-only
    # requests (and mounted WSGI threads) always carry a sanitized X-Request-ID.
    @app.before_request
    def bind_flask_request_context():
        from flask import g as _g
        from .observability import bind_request_context, get_request_id, sanitize_request_id

        if get_request_id() is None:
            _g._owns_obs_context = True
            bind_request_context(
                sanitize_request_id(request.headers.get('X-Request-ID')),
                method=request.method,
                path=request.path,
            )
        else:
            _g._owns_obs_context = False

    @app.after_request
    def attach_request_id_header(response):
        from .observability import get_request_id

        req_id = get_request_id()
        if req_id and 'X-Request-ID' not in response.headers:
            response.headers['X-Request-ID'] = req_id
        return response

    @app.teardown_request
    def cleanup_flask_request_context(_exc):
        from flask import g as _g
        from .observability import clear_request_context

        if getattr(_g, '_owns_obs_context', False):
            clear_request_context()

    # Register auth middleware to load user from JWT token on every request
    app.before_request(load_user_from_token)

    from werkzeug.exceptions import HTTPException
    from flask import jsonify as _jsonify
    from apifairy.exceptions import ValidationError as _ApifairyValidationError
    from .validation import DomainValidationError as _DomainValidationError

    @app.errorhandler(_ApifairyValidationError)
    def handle_apifairy_validation_error(e):
        # APIFairy's @body(schema) decorator raises this (not an HTTPException) on
        # validation failure — without this handler it falls through to the generic
        # Exception handler below and incorrectly returns 500. See
        # design_docs/CODE_AUDIT_FINDINGS.md finding #6.
        return _jsonify({'error': 'Validation failed', 'details': e.messages}), e.status_code

    @app.errorhandler(_DomainValidationError)
    def handle_domain_validation_error(e):
        return _jsonify({'error': 'Validation failed', 'details': e.details}), e.status_code

    @app.errorhandler(Exception)
    def handle_unhandled_exception(e):
        if isinstance(e, HTTPException):
            return e
        app.logger.error("Unhandled exception: %s", str(e), exc_info=True)
        return _jsonify({'success': False, 'error': 'Internal Server Error', 'message': str(e)}), 500

    @app.before_request
    def handle_api_preflight():
        """Return a successful CORS preflight response for API requests before route resolution."""
        if request.method != 'OPTIONS' or not request.path.startswith('/api/'):
            return None

        origin = request.headers.get('Origin', '')
        allow_origin = origin if origin in _cors_allowed else None
        if not allow_origin:
            allow_origin = origin if origin else None

        response = app.make_response('')
        response.status_code = 200
        response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, PATCH, DELETE, OPTIONS'
        response.headers['Access-Control-Allow-Headers'] = request.headers.get(
            'Access-Control-Request-Headers',
            'Content-Type, Authorization, X-Operator',
        )
        if allow_origin:
            response.headers['Access-Control-Allow-Origin'] = allow_origin
            response.headers['Access-Control-Allow-Credentials'] = 'true'
            response.headers['Vary'] = 'Origin, Access-Control-Request-Headers'
        return response

    @app.after_request
    def add_security_headers(response):
        """Add security headers to all responses."""
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        # X-XSS-Protection is deprecated and can cause issues in modern browsers;
        # CSP (set below / by nginx) is the correct replacement.
        response.headers.pop('X-XSS-Protection', None)
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        response.headers['Permissions-Policy'] = 'geolocation=(), microphone=(), camera=()'
        # HSTS: tell browsers to use HTTPS for 1 year, include subdomains.
        # Only effective over HTTPS — harmless on HTTP dev traffic.
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        # Content-Security-Policy: mitigates XSS and data injection attacks.
        # Applies to Flask-rendered pages only (Flask-Admin, Swagger/apidocs) — the
        # PrimeVue SPA is served separately by nginx (see frontend-primevue/nginx.conf).
        # 'unsafe-inline' on script-src is kept for Flask-Admin's/Swagger UI's inline
        # widget-init scripts; 'unsafe-eval' was dropped — nothing here needs it.
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' data:; "
            "connect-src 'self' https:; "
            "frame-ancestors 'none'; "
            "object-src 'none'; "
            "base-uri 'self'"
        )
        # Prevent sensitive API responses from being cached by browsers/proxies.
        if request.path.startswith('/api/'):
            response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, private'
            response.headers['Pragma'] = 'no-cache'
        # Remove Flask/Werkzeug version fingerprint from response headers.
        response.headers.pop('Server', None)
        return response

    @app.after_request
    def log_api_mutation(response):
        """Generic audit trail entry for every non-GET /api/* request.

        Catches writes that don't call create_audit_log() themselves so there's
        always a baseline who/what/when/result record, even for routes that
        haven't been individually instrumented.
        """
        if request.method in ('GET', 'HEAD', 'OPTIONS') or not request.path.startswith('/api/'):
            return response
        try:
            from app.utils.audit import create_audit_log
            create_audit_log(
                db,
                operation=request.method.lower(),
                entity_type='api_request',
                entity_id=request.path[:128],
                note=f'status={response.status_code}',
            )
            db.session.commit()
        except Exception:
            db.session.rollback()
            app.logger.exception('Failed to write API audit log entry')
        return response

    @app.before_request
    def protect_api_docs():
        """Require admin authentication to access the Swagger UI and OpenAPI spec."""
        from flask import request as _req, g as _g, jsonify as _jsonify
        protected = ('/apidocs', '/apispec.json')
        if _req.path.startswith(protected):
            user = getattr(_g, 'current_user', None)
            if user is None or not (user.is_admin or any(r.name == 'admin' for r in user.roles)):
                return _jsonify({'error': 'Admin authentication required to view API docs'}), 401

    @app.before_request
    def enforce_csrf():
        """Double-submit CSRF check for cookie-based sessions.

        Only applies when the request carries an ``access_token`` cookie (i.e.
        the user is authenticated via httpOnly cookie).  Bearer-only API clients
        skip this check entirely so existing integrations keep working.
        """
        from flask import request as _req, jsonify as _jsonify
        if _req.method in ('GET', 'HEAD', 'OPTIONS'):
            return None
        # Logout and login must always be allowed — blocking logout traps the
        # user in a broken state; blocking login creates a chicken-and-egg
        # problem where an expired cookie prevents re-authentication.
        if _req.path in ('/api/auth/logout', '/api/auth/login'):
            return None
        if not _req.cookies.get('access_token'):
            return None  # Bearer-only request — no CSRF needed
        csrf_cookie = _req.cookies.get('csrf_token', '')
        csrf_header = _req.headers.get('X-CSRF-Token', '')
        if not csrf_cookie or csrf_cookie != csrf_header:
            return _jsonify({'error': 'CSRF validation failed'}), 403

    # ── One-time startup migrations ───────────────────────────────────────────
    # Run after all blueprints are registered so DB models and services are ready.
    @app.before_request
    def _run_startup_migrations():
        """Run idempotent one-time migrations on the first real request."""
        # Use a module-level flag so this only fires once per process lifetime,
        # not once per request.
        if getattr(app, '_startup_migrations_done', False):
            return
        app._startup_migrations_done = True  # type: ignore[attr-defined]
        try:
            from app.utils.migrate_client_dirs import run as _migrate_dirs
            result = _migrate_dirs()
            if not result.get('already_done'):
                import logging
                logging.getLogger(__name__).info(
                    'Client-dir migration: renamed=%d db_rows=%d errors=%d',
                    result.get('renamed', 0),
                    result.get('db_rows', 0),
                    len(result.get('errors', [])),
                )
        except Exception:
            import logging
            logging.getLogger(__name__).exception('Startup migration failed (non-fatal)')

    # CLI helper: create DB tables
    @app.cli.command('init-db')
    @click.option('--seed', is_flag=True, help='Seed reference data after creating tables')
    def init_db(seed):
        """Create all database tables."""
        with app.app_context():
            db.create_all()
            click.echo('Database tables created.')
            
            if seed:
                click.echo('Seeding reference data...')
                app_models.seed_tax_categories()
                click.echo('  - Tax categories seeded')
                app_models.seed_insurance_companies()
                click.echo('  - Insurance companies seeded')
                app_models.seed_contacts()
                click.echo('  - Contacts seeded')
                app_models.seed_lines_of_business()
                click.echo('  - Lines of business seeded')
                click.echo('Reference data seeding complete.')

    # CLI helper: seed reference data
    @app.cli.command('seed-data')
    def seed_data():
        """Seed reference data (tax categories, insurance companies, contacts, policy types)."""
        with app.app_context():
            click.echo('Seeding reference data...')
            app_models.seed_tax_categories()
            click.echo('  - Tax categories seeded')
            app_models.seed_insurance_companies()
            click.echo('  - Insurance companies seeded')
            app_models.seed_contacts()
            click.echo('  - Contacts seeded')
            app_models.seed_lines_of_business()
            click.echo('  - Lines of business seeded')
            click.echo('Reference data seeding complete.')

    # CLI helper: create an admin user
    @app.cli.command('create-admin')
    @click.option('--email', prompt=True)
    @click.option('--password', prompt=True, hide_input=True, confirmation_prompt=True)
    def create_admin(email, password):
        """Create an admin user with the provided email and password."""
        from app.utils.password import hash_password
        with app.app_context():
            # Ensure admin role exists
            admin_role = app_models.Role.query.filter_by(name='admin').first()
            if not admin_role:
                admin_role = app_models.Role(name='admin', description='Administrator')
                db.session.add(admin_role)
                db.session.commit()

            user = app_models.User.query.filter_by(email=email).first()
            if user:
                click.echo('User already exists; updating password and ensuring admin role.')
                user.password = hash_password(password)
            else:
                user = app_models.User(email=email, password=hash_password(password), active=True)
                db.session.add(user)

            if admin_role not in user.roles:
                user.roles.append(admin_role)

            db.session.commit()
            click.echo(f'Admin user {email} created/updated.')

    # CLI helper: purge expired token blacklist rows
    @app.cli.command('purge-token-blacklist')
    def purge_token_blacklist():
        """Delete expired rows from the token_blacklist table."""
        with app.app_context():
            from datetime import datetime as _dt
            count = app_models.TokenBlacklist.query.filter(
                app_models.TokenBlacklist.expires_at < _dt.utcnow()
            ).delete()
            db.session.commit()
            click.echo(f'Purged {count} expired token blacklist entries.')

    # CLI helper: update expired policies
    @app.cli.command('update-expired-policies')
    def update_expired_policies_cmd():
        """Mark all expired policies as inactive."""
        from datetime import date
        with app.app_context():
            today = date.today()
            click.echo(f"Checking for expired policies as of {today}...")
            
            # Find all active, *issued* policies with expiry_date in the past.
            # Exclude unissued quotes (issued_at IS NULL) — they have no expiry meaning.
            expired_policies = app_models.PolicyTerm.query.filter(
                app_models.PolicyTerm.is_active == True,
                app_models.PolicyTerm.issued_at != None,
                app_models.PolicyTerm.expiry_date < today
            ).all()
            
            if not expired_policies:
                click.echo("No expired policies found.")
                return
            
            click.echo(f"Found {len(expired_policies)} expired policies to mark as inactive:")
            
            for policy in expired_policies:
                click.echo(f"  Policy {policy.policy_number} (Client {policy.client_customer_code}): "
                           f"Expired on {policy.expiry_date}")
                policy.is_active = False
                policy.policy_status = 'expired'
            
            try:
                db.session.commit()
                click.echo(f"\n✓ Successfully marked {len(expired_policies)} policies as inactive.")
            except Exception as e:
                db.session.rollback()
                click.echo(f"\n✗ Error updating policies: {e}", err=True)

    @app.errorhandler(Exception)
    def handle_unhandled_exception(exc):
        """Log genuine unhandled exceptions with structured exc_info, then return a JSON 500."""
        from flask import jsonify as _jsonify
        from werkzeug.exceptions import HTTPException
        # Don't log or swallow standard HTTP exceptions (404, 405, …) as unhandled 500s
        if isinstance(exc, HTTPException):
            return exc
        app.logger.error(
            'Unhandled exception on %s %s',
            request.method,
            request.path,
            exc_info=exc,
        )
        return _jsonify({'success': False, 'error': str(exc)}), 500

    from app.services.policy.rewrite_legacy_import.cli import register_cli as register_legacy_import_cli
    register_legacy_import_cli(app)

    return app
