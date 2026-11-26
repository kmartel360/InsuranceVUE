from flask import Blueprint
from .utils import register_error_handlers

api_bp = Blueprint('api', __name__, url_prefix='/api')

# Ensure all core api_bp routes return JSON errors (not Flask's default HTML pages)
register_error_handlers(api_bp)

# Import all API modules to register routes
# Note: user, user_management, users_extended, insurance_company, line_of_business,
# short_rate, and system_settings are now served natively by FastAPI
# (app/routers/iam.py, app/routers/catalog.py, app/routers/system_settings.py)
from . import account, policy, policy_rewrite, policy_event, additional_interests, budget, debt, auto_coverage, dashboard, tax, analytics, tax_profile, vehicle_expense, home_office_expense, data_integrity, document, activities, prospects, search
from . import test_account_reset
from .policy_rewrite_changes import bp as policy_rewrite_changes_bp
api_bp.register_blueprint(policy_rewrite_changes_bp)
from .policy_rewrite_home import bp as policy_rewrite_home_bp
api_bp.register_blueprint(policy_rewrite_home_bp)
from .policy_rewrite_template import bp as policy_rewrite_template_bp
api_bp.register_blueprint(policy_rewrite_template_bp)
from .policy_rewrite_documents import bp as policy_rewrite_documents_bp
api_bp.register_blueprint(policy_rewrite_documents_bp)
from .policy_rewrite_cancellations import bp as policy_rewrite_cancellations_bp
api_bp.register_blueprint(policy_rewrite_cancellations_bp)
from .policy_rewrite_corrections import bp as policy_rewrite_corrections_bp
api_bp.register_blueprint(policy_rewrite_corrections_bp)
from .policy_rewrite_renewals import bp as policy_rewrite_renewals_bp
api_bp.register_blueprint(policy_rewrite_renewals_bp)
# policy_rewrite_analytics is now served natively by FastAPI (app/routers/policy_rewrite_analytics.py)
from .policy_rewrite_work_queue import bp as policy_rewrite_work_queue_bp
api_bp.register_blueprint(policy_rewrite_work_queue_bp)
from .coverage_builder_rewrite import bp as coverage_builder_rewrite_bp
from .coverage_builder_rewrite import pages_bp as coverage_builder_rewrite_pages_bp
from .coverage_builder_rewrite import forms_bp as coverage_builder_rewrite_forms_bp
from .coverage_builder_rewrite import source_bp as coverage_builder_rewrite_source_bp
api_bp.register_blueprint(coverage_builder_rewrite_bp)
api_bp.register_blueprint(coverage_builder_rewrite_pages_bp)
api_bp.register_blueprint(coverage_builder_rewrite_forms_bp)
api_bp.register_blueprint(coverage_builder_rewrite_source_bp)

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

# Social content library and post drafts
from .social_content import social_content_bp
api_bp.register_blueprint(social_content_bp)

# copilot_integration_bp is now served natively by FastAPI (app/routers/oauth.py)

# Renewals pipeline
from .renewals import renewals_bp
api_bp.register_blueprint(renewals_bp)

# Referral tracking
from .referral import referral_bp
api_bp.register_blueprint(referral_bp)

# Email templates
from .email_template import bp as email_template_bp
api_bp.register_blueprint(email_template_bp)

# user_management_bp is now served natively by FastAPI (app/routers/iam.py)

# Commercial app sign-off library
from .commapp_signoffs import commapp_signoffs_bp
api_bp.register_blueprint(commapp_signoffs_bp)

# Standalone auto policy module
from .auto_policy import auto_policy_bp
api_bp.register_blueprint(auto_policy_bp)

from .home_policy import home_policy_bp
api_bp.register_blueprint(home_policy_bp)

# Standalone commercial coverage v2 module
from .commercial_coverage_v2 import commercial_coverage_v2_bp
api_bp.register_blueprint(commercial_coverage_v2_bp)
