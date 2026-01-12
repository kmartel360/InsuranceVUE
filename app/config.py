import os


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me")
    SECURITY_PASSWORD_SALT = os.getenv("SECURITY_PASSWORD_SALT", "change-me-too")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///data.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_TYPE = os.getenv("SESSION_TYPE", "filesystem")
    SWAGGER = {"uiversion": 3}
    JSON_SORT_KEYS = False
    
    # APIFairy configuration for Swagger/OpenAPI documentation
    APIFAIRY_TITLE = 'Insurance Client Management API'
    APIFAIRY_VERSION = '1.0'
    APIFAIRY_UI = 'swagger_ui'  # or 'rapidoc', 'redoc', 'elements'
