from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_marshmallow import Marshmallow
from flask_cors import CORS
from flask_admin import Admin
from flask_session import Session
from flask_security import Security
from apifairy import APIFairy


db = SQLAlchemy()
migrate = Migrate()
ma = Marshmallow()
cors = CORS(resources={r"/api/*": {"origins": ["http://localhost:3000"], "supports_credentials": True}})
admin = Admin(name="Admin")
sess = Session()
security = Security()
apifairy = APIFairy()
