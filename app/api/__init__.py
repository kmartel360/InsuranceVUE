from flask import Blueprint
from .utils import register_error_handlers

api_bp = Blueprint('api', __name__, url_prefix='/api')

# Ensure all core api_bp routes return JSON errors (not Flask's default HTML pages)
register_error_handlers(api_bp)

# Import all API modules to register routes
# Note: user, user_management, users_extended, insurance_company, line_of_business,
# short_rate, system_settings, search, additional_interests, referral, activities,
# prospects, account, test_account_reset, policy_rewrite, and policy_rewrite_home
# are now served natively by FastAPI (app/routers/*)
from . import policy, policy_event, auto_coverage, dashboard, analytics, data_integrity
# document is now served natively by FastAPI (app/routers/documents.py)
# budget, debt, tax, tax_profile, vehicle_expense, and home_office_expense are now served natively by FastAPI (app/routers/finance.py)
# policy_rewrite, policy_rewrite_home, policy_rewrite_template, policy_rewrite_documents,
# policy_rewrite_analytics, policy_rewrite_work_queue, policy_rewrite_changes,
# policy_rewrite_cancellations, policy_rewrite_corrections, policy_rewrite_renewals,
# and coverage_builder_rewrite are now served natively by FastAPI (app/routers/*)

# Import and register legacy commission/statement blueprints (locked & deprecated)
# organizations_bp is now served natively by FastAPI (app/routers/organizations.py)
# commission_agreements_bp & adj_bp are now served natively by FastAPI (app/routers/commissions.py)
from .commissions import commissions_bp
# users_extended_bp is now served natively by FastAPI (app/routers/iam.py)
from .statements import statements_bp
from .migration import migration_bp
# short_rate_bp is now served natively by FastAPI (app/routers/catalog.py)

api_bp.register_blueprint(commissions_bp)
api_bp.register_blueprint(statements_bp)
api_bp.register_blueprint(migration_bp)

# Google Calendar integration (google_calendar_api_bp) is now served natively by FastAPI (app/routers/google_calendar.py)

# Google Contacts integration (google_contacts_bp) is now served natively by FastAPI (app/routers/google_contacts.py)

# Google Places proxy (places_bp) is deprecated and unregistered (unused).

# Account Members (personal insureds + commercial contacts) are now served natively by FastAPI (app/routers/members.py)

# Social content library and post drafts (social_content_bp) are now served natively by FastAPI (app/routers/social_content.py)

# copilot_integration_bp is now served natively by FastAPI (app/routers/oauth.py)

# Renewals pipeline
from .renewals import renewals_bp
api_bp.register_blueprint(renewals_bp)

# Referral tracking is now served natively by FastAPI (app/routers/crm.py)

# Email templates (email_template_bp) are now served natively by FastAPI (app/routers/email_templates.py)

# user_management_bp is now served natively by FastAPI (app/routers/iam.py)

# Commercial app sign-off library (commapp_signoffs_bp) is deprecated and unregistered (retiring with legacy commercial app).

# Standalone auto policy module
from .auto_policy import auto_policy_bp
api_bp.register_blueprint(auto_policy_bp)

from .home_policy import home_policy_bp
api_bp.register_blueprint(home_policy_bp)

# Standalone commercial coverage v2 module
from .commercial_coverage_v2 import commercial_coverage_v2_bp
api_bp.register_blueprint(commercial_coverage_v2_bp)
