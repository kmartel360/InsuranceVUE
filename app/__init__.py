from flask import Flask
from .config import Config
from .extensions import db, migrate, ma, cors, admin, sess, apifairy
import click


def create_app(config_object=Config):
    app = Flask(__name__)
    app.config.from_object(config_object)
    
    # Log configuration
    print(f"[CONFIG] MAX_CONTENT_LENGTH: {app.config.get('MAX_CONTENT_LENGTH')}")
    print(f"[CONFIG] TEMPLATE_FOLDER: {app.config.get('TEMPLATE_FOLDER')}")

    # initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    ma.init_app(app)
    cors.init_app(app)
    
    # Pass existing db instance to Flask-Session
    app.config['SESSION_SQLALCHEMY'] = db
    sess.init_app(app)
    
    apifairy.init_app(app)

    # Import models and admin helpers lazily to ensure db metadata is available
    from flask_admin.contrib.sqla import ModelView
    # application models (project root)
    import models as app_models

    # Initialize Flask-Admin via dedicated admin module (custom views)
    from .admin_views import init_admin
    try:
        init_admin(app, admin, db)
    except Exception as e:
        # If the DB/tables aren't present yet or an optional dependency is missing,
        # log the error but continue so CLI commands (init-db) still work during setup.
        import traceback
        print(f"Warning: Admin initialization failed: {e}")
        traceback.print_exc()

    # Register application blueprints
    from .views import main_bp
    from .auth import auth_bp, load_user_from_token
    from .api import api_bp
    from .api.user_management import bp as user_management_bp
    # from .documents import documents_bp  # ARCHIVED: Old certificate system
    from .api.renewals import renewals_bp
    from .api.referral import referral_bp
    from .api.email_template import bp as email_template_bp
    from .api.template import template_bp
    from .api.outlook import outlook_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(user_management_bp)
    # app.register_blueprint(documents_bp)  # ARCHIVED: Old certificate system
    app.register_blueprint(renewals_bp)
    app.register_blueprint(referral_bp)
    app.register_blueprint(email_template_bp)
    app.register_blueprint(template_bp)
    app.register_blueprint(outlook_bp)
    
    # Register auth middleware to load user from JWT token on every request
    app.before_request(load_user_from_token)

    # Add security headers (excluding CSP which is handled by web server/CDN)
    @app.after_request
    def add_security_headers(response):
        """Add security headers to all responses."""
        # Other security headers
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        
        return response

    # CLI helper: create DB tables
    @app.cli.command('init-db')
    @click.option('--seed', is_flag=True, help='Seed reference data after creating tables')
    def init_db(seed):
        """Create all database tables."""
        with app.app_context():
            db.create_all()
            print('Database tables created.')
            
            if seed:
                print('Seeding reference data...')
                app_models.seed_tax_categories()
                print('  - Tax categories seeded')
                app_models.seed_insurance_companies()
                print('  - Insurance companies seeded')
                app_models.seed_contacts()
                print('  - Contacts seeded')
                app_models.seed_policy_types()
                print('  - Policy types seeded')
                print('Reference data seeding complete.')

    # CLI helper: seed reference data
    @app.cli.command('seed-data')
    def seed_data():
        """Seed reference data (tax categories, insurance companies, contacts, policy types)."""
        with app.app_context():
            print('Seeding reference data...')
            app_models.seed_tax_categories()
            print('  - Tax categories seeded')
            app_models.seed_insurance_companies()
            print('  - Insurance companies seeded')
            app_models.seed_contacts()
            print('  - Contacts seeded')
            app_models.seed_policy_types()
            print('  - Policy types seeded')
            print('Reference data seeding complete.')

    # CLI helper: create an admin user
    @app.cli.command('create-admin')
    @click.option('--email', prompt=True)
    @click.option('--password', prompt=True, hide_input=True, confirmation_prompt=True)
    def create_admin(email, password):
        """Create an admin user with the provided email and password."""
        from flask_security.utils import hash_password
        with app.app_context():
            # Ensure admin role exists
            admin_role = app_models.Role.query.filter_by(name='admin').first()
            if not admin_role:
                admin_role = app_models.Role(name='admin', description='Administrator')
                db.session.add(admin_role)
                db.session.commit()

            user = app_models.User.query.filter_by(email=email).first()
            if user:
                print('User already exists; updating password and ensuring admin role.')
                user.password = hash_password(password)
            else:
                user = app_models.User(email=email, password=hash_password(password), active=True)
                db.session.add(user)

            if admin_role not in user.roles:
                user.roles.append(admin_role)

            db.session.commit()
            print(f'Admin user {email} created/updated.')

    # CLI helper: update expired policies
    @app.cli.command('update-expired-policies')
    def update_expired_policies_cmd():
        """Mark all expired policies as inactive."""
        from datetime import date
        with app.app_context():
            today = date.today()
            print(f"Checking for expired policies as of {today}...")
            
            # Find all active policies with expiry_date in the past
            expired_policies = app_models.Policy.query.filter(
                app_models.Policy.is_active == True,
                app_models.Policy.expiry_date < today
            ).all()
            
            if not expired_policies:
                print("No expired policies found.")
                return
            
            print(f"Found {len(expired_policies)} expired policies to mark as inactive:")
            
            for policy in expired_policies:
                print(f"  Policy {policy.policy_number} (Client {policy.client_customer_code}): "
                      f"Expired on {policy.expiry_date}")
                policy.is_active = False
            
            try:
                db.session.commit()
                print(f"\n✓ Successfully marked {len(expired_policies)} policies as inactive.")
            except Exception as e:
                db.session.rollback()
                print(f"\n✗ Error updating policies: {e}")

    return app
