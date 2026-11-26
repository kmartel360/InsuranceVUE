import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file if it exists
env_path = Path(__file__).resolve().parents[1] / '.env'
if env_path.exists():
    load_dotenv(env_path)


class Config:
    _secret_key = os.getenv("SECRET_KEY", "change-me-dev-only")
    if os.getenv("FLASK_ENV", "production") == "production" and _secret_key in ("change-me-dev-only", "change-me", ""):
        raise ValueError("CRITICAL: SECRET_KEY is not set. Configure the SECRET_KEY environment variable.")
    SECRET_KEY = _secret_key

    # Cookie security — httpOnly auth cookies
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = os.getenv('FLASK_ENV', 'production') != 'development'
    SESSION_COOKIE_SAMESITE = 'Strict'

    _database_url = os.getenv("DATABASE_URL")
    if not _database_url:
        raise ValueError("CRITICAL: DATABASE_URL is not set. Configure the DATABASE_URL environment variable (Postgres only — SQLite is not supported).")
    SQLALCHEMY_DATABASE_URI = _database_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Session configuration - use SQLAlchemy in production
    SESSION_TYPE = os.getenv("SESSION_TYPE", "filesystem")
    SESSION_SQLALCHEMY_TABLE = os.getenv("SESSION_SQLALCHEMY_TABLE", "sessions")
    SESSION_PERMANENT = False
    SESSION_USE_SIGNER = True
    
    SWAGGER = {"uiversion": 3}
    JSON_SORT_KEYS = False
    
    # APIFairy configuration for Swagger/OpenAPI documentation
    APIFAIRY_TITLE = 'Insurance Client Management API'
    APIFAIRY_VERSION = '1.0'
    APIFAIRY_UI = 'swagger_ui'  # or 'rapidoc', 'redoc', 'elements'
    # Match frontend docs expectation (frontend-new/INSURANCE_README.md)
    APIFAIRY_UI_PATH = '/apidocs'
    # Keep explicit for clarity (APIFairy default is '/apispec.json')
    APIFAIRY_APISPEC_PATH = '/apispec.json'    
    # File upload configuration — matches DocumentService.MAX_FILE_SIZE (10 MB).
    # Flask rejects uploads larger than this before they reach any handler.
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10MB max file upload
    UPLOAD_FOLDER = os.getenv('UPLOAD_FOLDER', 'instance/uploads')
    TEMPLATE_FOLDER = os.getenv('TEMPLATE_FOLDER', 'instance/document_templates')
    # Email template broker information
    BROKER_NAME = os.getenv('BROKER_NAME', 'Your Insurance Broker')
    BROKER_EMAIL = os.getenv('BROKER_EMAIL', 'broker@example.com')
    BROKER_PHONE = os.getenv('BROKER_PHONE', '(555) 123-4567')

    # Google Maps — server-side Places API proxy key
    GOOGLE_MAPS_KEY = os.getenv('GOOGLE_MAPS_KEY', '')

    # Logging — structured logs written to stdout + instance/logs/app.log
    # Set LOG_LEVEL=DEBUG in .env or docker-compose env to get verbose output.
    # Set LOG_FORMAT=json|console to override environment-based formatting.
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    LOG_FORMAT = os.getenv('LOG_FORMAT', '')

    # Google Calendar OAuth2
    GOOGLE_CLIENT_ID     = os.getenv('GOOGLE_CLIENT_ID', '')
    GOOGLE_CLIENT_SECRET = os.getenv('GOOGLE_CLIENT_SECRET', '')
    GOOGLE_REDIRECT_URI  = os.getenv('GOOGLE_REDIRECT_URI', 'http://localhost:5000/auth/google/callback')

    # GitHub Copilot account connection
    GITHUB_COPILOT_CLIENT_ID = os.getenv('GITHUB_COPILOT_CLIENT_ID', '')
    GITHUB_COPILOT_CLIENT_SECRET = os.getenv('GITHUB_COPILOT_CLIENT_SECRET', '')
    GITHUB_COPILOT_REDIRECT_URI = os.getenv(
        'GITHUB_COPILOT_REDIRECT_URI',
        'http://localhost:5000/api/copilot/github/callback',
    )
    COPILOT_TOKEN_ENCRYPTION_KEY = os.getenv('COPILOT_TOKEN_ENCRYPTION_KEY', '')

    FRONTEND_URL = os.getenv('FRONTEND_URL', 'http://localhost:5173').rstrip('/')


def get_config(key: str, default=None):
    """Read a runtime config value from Flask's current_app when active, else Config/env.

    Keeps domain services decoupled from ``flask.current_app`` so they work identically
    under Flask, FastAPI, and standalone scripts/tests.
    """
    try:
        from flask import current_app, has_app_context
        if has_app_context():
            return current_app.config.get(key, default)
    except ImportError:
        pass
    if hasattr(Config, key):
        return getattr(Config, key)
    return os.getenv(key, default)


def get_instance_path() -> Path:
    """Return the runtime instance directory (Flask instance_path if active, else repo instance/)."""
    try:
        from flask import current_app, has_app_context
        if has_app_context():
            return Path(current_app.instance_path)
    except ImportError:
        pass
    return Path(__file__).resolve().parents[1] / 'instance'
