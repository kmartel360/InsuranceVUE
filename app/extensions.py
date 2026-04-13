from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_marshmallow import Marshmallow
from flask_cors import CORS
from flask_admin import Admin
from flask_session import Session
from apifairy import APIFairy
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
import os


db = SQLAlchemy()
migrate = Migrate()
ma = Marshmallow()

# CORS is configured inside create_app() so the app factory pattern
# reliably applies resources. See app/__init__.py.
cors = CORS()

# SecureIndexView is wired in admin_views.init_admin at startup.
admin = Admin(name='Insurance Admin')
sess = Session()
apifairy = APIFairy()

# Rate limiter — storage URI can be overridden via RATELIMIT_STORAGE_URI env var
# (e.g. redis://localhost:6379 for multi-worker deployments).
# Falls back to in-memory, which is sufficient for single-container setups.
limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=os.getenv('RATELIMIT_STORAGE_URI', 'memory://'),
    default_limits=[],  # No global default; limits are applied per-route
    headers_enabled=True,  # Return X-RateLimit-* headers for transparency
)
