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

# CORS configuration - allow both /api and /auth routes
# In production, only HTTPS origins should be listed.
# Dev origins (localhost) are added automatically when FLASK_ENV=development.
import os as _os

_production_origins = "https://insure.kmartel.com,https://insurance.kmartel.com,https://api.kmartel.com"
_dev_origins = "http://localhost:5173,http://localhost:3000,http://localhost:3001,http://localhost:8080"

if _os.getenv("FLASK_ENV", "production") == "development":
    _default_origins = f"{_production_origins},{_dev_origins}"
else:
    _default_origins = _production_origins

allowed_origins = _os.getenv("CORS_ORIGINS", _default_origins).split(",")
allowed_origins = [o.strip() for o in allowed_origins if o.strip()]

cors = CORS(
    resources={
        r"/api/*": {
            "origins": allowed_origins,
            "supports_credentials": True,
            "methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization", "x-operator", "X-Operator", "X-CSRF-Token"],
            "expose_headers": ["Content-Type", "Authorization", "X-CSRF-Token"]
        },
    }
)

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
