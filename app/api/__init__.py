from flask import Blueprint

api_bp = Blueprint('api', __name__, url_prefix='/api')

# Import all API modules to register routes
from . import client, policy, policy_event, insurance_company, line_of_business, contact, user, budget, debt, commercial_coverage, auto_coverage, renewals, dashboard, tax, analytics, tax_profile, vehicle_expense, home_office_expense, referral, data_integrity, document, system_settings, user_management, commercial_application, activities, prospects, search, coverage_schemas

# Import and register commission system blueprints
from .organizations import organizations_bp
from .commissions import commissions_bp
from .users_extended import users_extended_bp
from .statements import statements_bp
from .migration import migration_bp
from .short_rate import short_rate_bp
from .earnings_adjustments import adj_bp

api_bp.register_blueprint(organizations_bp)
api_bp.register_blueprint(commissions_bp)
api_bp.register_blueprint(users_extended_bp)
api_bp.register_blueprint(statements_bp)
api_bp.register_blueprint(migration_bp)
api_bp.register_blueprint(short_rate_bp)
api_bp.register_blueprint(adj_bp)

# Google Calendar integration
from .google_calendar import google_calendar_api_bp
api_bp.register_blueprint(google_calendar_api_bp)

# Google Contacts integration
from .google_contacts import google_contacts_bp
api_bp.register_blueprint(google_contacts_bp)

# Google Places proxy (address autocomplete)
from .places import places_bp
api_bp.register_blueprint(places_bp)

# Account Members (personal insureds + commercial contacts)
from .account_members import member_bp
api_bp.register_blueprint(member_bp)

# Marketing module
from .marketing import marketing_bp
api_bp.register_blueprint(marketing_bp)
