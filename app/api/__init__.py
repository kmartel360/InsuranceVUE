from flask import Blueprint

api_bp = Blueprint('api', __name__, url_prefix='/api')

# Import all API modules to register routes
from . import client, policy, policy_event, insurance_company, policy_type, contact, todo, user, budget, commercial_coverage, auto_coverage, renewals, dashboard, tax, analytics, tax_profile, vehicle_expense, home_office_expense, vehicle_expense, home_office_expense, referral, data_integrity, document, system_settings, user_management, commercial_application, commercial_application, activities
