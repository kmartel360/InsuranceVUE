import os


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me-dev-only")
    SECURITY_PASSWORD_SALT = os.getenv("SECURITY_PASSWORD_SALT", "change-me-too-dev-only")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///data.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Flask-Security configuration - only use for password hashing, not authentication
    SECURITY_PASSWORD_HASH = 'argon2'
    SECURITY_REGISTERABLE = False
    SECURITY_SEND_REGISTER_EMAIL = False
    SECURITY_CHANGEABLE = False
    SECURITY_RECOVERABLE = False
    SECURITY_TRACKABLE = False
    SECURITY_LOGIN_WITHOUT_CONFIRMATION = True
    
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
