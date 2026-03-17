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
# Configure allowed origins from environment or use defaults
allowed_origins = os.getenv(
    "CORS_ORIGINS", 
    "https://insure.kmartel.com,https://insurance.kmartel.com,https://api.kmartel.com,http://localhost:5173,http://localhost:3000,http://localhost:3001,http://0.0.0.0:3000,http://192.168.0.19:3000,http://localhost:8080,http://192.168.0.19:8080"
).split(",")

cors = CORS(
    resources={
        r"/api/*": {
            "origins": allowed_origins,
            "supports_credentials": True,
            "methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization", "x-operator", "X-Operator"],
            "expose_headers": ["Content-Type", "Authorization"]
        },
        r"/auth/*": {
            "origins": allowed_origins,
            "supports_credentials": True,
            "methods": ["GET", "POST", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization", "x-operator", "X-Operator"],
            "expose_headers": ["Content-Type", "Authorization"]
        }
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
