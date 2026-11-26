"""DEPRECATED(modernization): Legacy Flask email template endpoints.

Replaced by FastAPI ``app/routers/email_templates.py`` + ``app/schemas/email_templates.py``
(Track C, Slice C1). Unregistered from ``app/api/__init__.py``; scheduled for removal in Phase 4 cleanup.
"""
from flask import Blueprint, request, jsonify
from app.extensions import db
from models import EmailTemplate, Client, PolicyTerm, InsuranceCompany
from sqlalchemy import inspect
from app.utils.email_renderer import render_email_template, get_preview_context
from marshmallow import ValidationError
from .schemas import EmailTemplateSchema
import smtplib
import os
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

logger = logging.getLogger(__name__)

bp = Blueprint("email_template", __name__, url_prefix="/email-templates")

_template_schema = EmailTemplateSchema()
_templates_schema = EmailTemplateSchema(many=True)


def _send_client_email(to_email: str, subject: str, body: str) -> None:
    """Send a plain-text email via Gmail SMTP.  Raises RuntimeError if unconfigured."""
    gmail_user = os.environ.get('GMAIL_USER', '').strip()
    gmail_password = os.environ.get('GMAIL_APP_PASSWORD', '').strip()

    if not gmail_user or not gmail_password:
        raise RuntimeError('Gmail is not configured. Set GMAIL_USER and GMAIL_APP_PASSWORD environment variables.')

    msg = MIMEMultipart('alternative')
    msg['Subject'] = subject
    msg['From'] = f'InsureManager <{gmail_user}>'
    msg['To'] = to_email

    msg.attach(MIMEText(body, 'plain'))
    html_body = (
        '<html><body style="font-family:sans-serif;color:#333;max-width:600px;line-height:1.6">'
        + body.replace('\n', '<br>')
        + '</body></html>'
    )
    msg.attach(MIMEText(html_body, 'html'))

    with smtplib.SMTP('smtp.gmail.com', 587, timeout=15) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(gmail_user, gmail_password)
        server.sendmail(gmail_user, [to_email], msg.as_string())


@bp.route("", methods=["GET"])
def get_templates():
    """Get all email templates with pagination."""
    page = request.args.get("page", 1, type=int)
    per_page = min(request.args.get("per_page", 25, type=int), 500)
    
    query = EmailTemplate.query.order_by(EmailTemplate.is_system.desc(), EmailTemplate.name)
    
    total = query.count()
    templates = query.limit(per_page).offset((page - 1) * per_page).all()
    
    return jsonify({
        "data": _templates_schema.dump(templates),
        "total": total,
        "page": page,
        "per_page": per_page
    })


@bp.route("/<string:key>", methods=["GET"])
def get_template(key):
    """Get a specific email template by key."""
    template = EmailTemplate.query.filter_by(key=key).first()
    if not template:
        return jsonify({"error": "Template not found"}), 404
    
    return jsonify(_template_schema.dump(template))


@bp.route("", methods=["POST"])
def create_template():
    """Create a new email template."""
    data = request.get_json()
    
    # Check if key already exists
    if data and data.get("key"):
        existing = EmailTemplate.query.filter_by(key=data["key"]).first()
        if existing:
            return jsonify({"error": "A template with this key already exists"}), 400
    
    try:
        template = _template_schema.load(data or {})
    except ValidationError as err:
        return jsonify({"error": "Validation failed", "details": err.messages}), 422
    
    template.is_system = False  # User-created templates are never system templates
    db.session.add(template)
    db.session.commit()
    
    return jsonify(_template_schema.dump(template)), 201


@bp.route("/<string:key>", methods=["PUT"])
def update_template(key):
    """Update an existing email template."""
    template = EmailTemplate.query.filter_by(key=key).first()
    if not template:
        return jsonify({"error": "Template not found"}), 404
    
    data = request.get_json() or {}
    # Can't change key or is_system flag
    data.pop("key", None)
    
    try:
        _template_schema.load(data, instance=template, partial=True)
    except ValidationError as err:
        return jsonify({"error": "Validation failed", "details": err.messages}), 422
    
    db.session.commit()
    
    return jsonify(_template_schema.dump(template))


@bp.route("/<string:key>", methods=["DELETE"])
def delete_template(key):
    """Delete an email template (only non-system templates)."""
    template = EmailTemplate.query.filter_by(key=key).first()
    if not template:
        return jsonify({"error": "Template not found"}), 404
    
    if template.is_system:
        return jsonify({"error": "Cannot delete system templates"}), 403
    
    db.session.delete(template)
    db.session.commit()
    
    return jsonify({"message": "Template deleted successfully"})


@bp.route("/<string:key>/reset", methods=["POST"])
def reset_template(key):
    """Reset a system template to its default values."""
    template = EmailTemplate.query.filter_by(key=key).first()
    if not template:
        return jsonify({"error": "Template not found"}), 404
    
    if not template.is_system:
        return jsonify({"error": "Only system templates can be reset"}), 400
    
    # Get default templates
    defaults = get_default_templates()
    if key not in defaults:
        return jsonify({"error": "No default template found"}), 404
    
    default = defaults[key]
    template.name = default["name"]
    template.subject = default["subject"]
    template.body = default["body"]
    
    db.session.commit()
    
    return jsonify(_template_schema.dump(template))


@bp.route("/available-variables", methods=["GET"])
def get_available_variables():
    """Get all available variables for email templates from Client, Policy, and InsuranceCompany models."""
    
    def get_model_fields(model, model_name):
        """Extract field information from a SQLAlchemy model."""
        inspector = inspect(model)
        fields = []
        
        # Define human-readable labels and descriptions for fields
        field_descriptions = {
            # Client fields
            'customer_code': 'Client customer code (6 digits)',
            'customer_type': 'Client type (personal or commercial)',
            'name': 'Full name',
            'first_name': 'First name',
            'last_name': 'Last name',
            'first_name_2': 'Second person first name (spouse)',
            'last_name_2': 'Second person last name (spouse)',
            'company_name': 'Company name (for commercial clients)',
            'contact': 'Contact person',
            'phone': 'Phone number',
            'email': 'Email address',
            'address': 'Full address',
            'address1': 'Address line 1',
            'address2': 'Address line 2',
            'city': 'City',
            'province': 'Province/State',
            'postal_code': 'Postal/ZIP code',
            'active': 'Active status',
            'created_at': 'Date created',
            'updated_at': 'Date updated',
            
            # Policy fields
            'policy_number': 'Policy number',
            'line_of_business_id': 'Line of business ID',
            'start_date': 'Policy start date',
            'expiry_date': 'Policy expiry date',
            'is_renewal': 'Is renewal policy',
            'premium': 'Original premium amount',
            'latest_premium': 'Current premium amount',
            'is_active': 'Policy active status',
            'commission_rate': 'Commission rate',
            'statement_month': 'Statement month',
            'actual_commission': 'Actual commission amount',
            
            # Insurance Company fields
            'insurance_company_name': 'Insurance company name',
            'insurance_company_phone': 'Insurance company phone',
            'insurance_company_address1': 'Insurance company address line 1',
            'insurance_company_address2': 'Insurance company address line 2',
            'insurance_company_city': 'Insurance company city',
            'insurance_company_province': 'Insurance company province',
            'insurance_company_postal_code': 'Insurance company postal code',
        }
        
        # Get column names, excluding internal fields
        excluded_fields = ['id', '_version', 'version', 'events_json', 'emails', 'client_customer_code', 'insurance_company_id']
        
        for column in inspector.columns:
            if column.name not in excluded_fields:
                field_name = column.name
                # For insurance company, prefix field names
                if model_name == 'InsuranceCompany':
                    field_name = f'insurance_company_{column.name}'
                
                variable = f'{{{field_name}}}'
                description = field_descriptions.get(field_name, f'{field_name.replace("_", " ").title()}')
                
                fields.append({
                    'variable': variable,
                    'field_name': field_name,
                    'description': description,
                    'type': str(column.type)
                })
        
        return fields
    
    # Get fields from all three models
    client_fields = get_model_fields(Client, 'Client')
    policy_fields = get_model_fields(PolicyTerm, 'Policy')
    insurance_company_fields = get_model_fields(InsuranceCompany, 'InsuranceCompany')
    
    return jsonify({
        'data': {
            'Client': client_fields,
            'Policy': policy_fields,
            'InsuranceCompany': insurance_company_fields
        }
    })


@bp.route("/<string:key>/preview", methods=["POST"])
def preview_template(key):
    """
    Preview an email template with actual or sample data.
    
    Request body (optional):
    {
        "customer_code": "123456",  // Optional: use specific client
        "policy_id": 1,              // Optional: use specific policy
        "use_sample_data": true      // Optional: use sample data (default if no IDs provided)
    }
    """
    template = EmailTemplate.query.filter_by(key=key).first()
    if not template:
        return jsonify({"error": "Template not found"}), 404
    
    data = request.get_json() or {}
    
    # Determine data source
    customer_code = data.get('customer_code')
    policy_id = data.get('policy_id')
    use_sample = data.get('use_sample_data', True)
    
    client = None
    policy = None
    insurance_company = None
    
    # Try to load actual data if IDs provided
    if customer_code:
        client = Client.query.filter_by(customer_code=customer_code).first()
    
    if policy_id:
        policy = PolicyTerm.query.get(policy_id)
        if policy and policy.insurance_company_rel:
            insurance_company = policy.insurance_company_rel
    
    # Fall back to sample data if needed
    if use_sample and not (client or policy or insurance_company):
        preview_context = get_preview_context()
        client = preview_context['client']
        policy = preview_context['policy']
        insurance_company = preview_context['insurance_company']
    
    # Render template
    rendered_subject = render_email_template(template.subject, client, policy, insurance_company)
    rendered_body = render_email_template(template.body, client, policy, insurance_company)
    
    return jsonify({
        'subject': rendered_subject,
        'body': rendered_body,
        'using_sample_data': use_sample and not (customer_code or policy_id)
    })


def get_default_templates():
    """Get the default system templates."""
    return {
        "renewal": {
            "name": "Renewal Reminder",
            "subject": "Your Policy Renewal - Action Required",
            "body": """Dear {client_name},

I hope this message finds you well. I wanted to reach out to you regarding your upcoming policy renewal.

Your policy is scheduled to expire soon, and I want to ensure you have continuous coverage without any gaps. I've been reviewing your account and would like to discuss:

• Your current coverage and any changes in your needs
• Potential discounts or savings opportunities
• Updates to your policy details if needed

Could we schedule a brief call this week to go over your renewal? I'm available at your convenience and want to make sure you have the best coverage at the best rate.

Please reply to this email or give me a call at your earliest convenience.

Thank you for your continued trust in our services.

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]"""
        },
        "crossSellAuto": {
            "name": "Cross-Sell Auto Insurance",
            "subject": "Save More by Bundling Your Auto Insurance",
            "body": """Dear {client_name},

I hope you're enjoying your current home insurance coverage with us. I wanted to reach out with an opportunity that could save you money.

Did you know that by bundling your auto insurance with your existing home policy, you could save up to 20% on your premiums?

Benefits of bundling with us:
• Multi-policy discount (typically 15-20% savings)
• Single renewal date for easier management
• One point of contact for all your insurance needs
• Streamlined claims process

I'd love to provide you with a no-obligation quote to show you exactly how much you could save. It only takes a few minutes, and there's no pressure to switch.

Would you be interested in a quick quote comparison? Just reply to this email or give me a call.

Thank you for being a valued client!

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]"""
        },
        "crossSellHome": {
            "name": "Cross-Sell Home Insurance",
            "subject": "Protect Your Home - Special Bundle Discount Available",
            "body": """Dear {client_name},

Thank you for trusting us with your auto insurance. I wanted to reach out about an important coverage opportunity for your home.

As one of our valued auto insurance clients, you're eligible for a special bundle discount on home insurance:

• Save up to 20% when you add home insurance
• Comprehensive coverage for your most valuable asset
• One convenient payment and renewal date
• Priority service for bundled clients

Home insurance protects you from:
✓ Fire, theft, and natural disasters
✓ Liability claims from injuries on your property
✓ Additional living expenses if your home becomes uninhabitable
✓ Personal property coverage

I'd be happy to prepare a personalized quote based on your specific needs. There's no obligation, and it typically takes just 10 minutes.

Would you like me to put together some options for you?

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]"""
        },
        "commercial": {
            "name": "Commercial Insurance Review",
            "subject": "Time for Your Annual Commercial Insurance Review",
            "body": """Dear {client_name},

I hope your business at {company_name} is thriving. As we approach your policy renewal period, I'd like to schedule a comprehensive review of your commercial insurance coverage.

Business needs change, and it's important to ensure your coverage keeps pace:

What we'll review:
• Current coverage adequacy for your business operations
• Any new assets or equipment that need protection
• Changes in your business activities or locations
• Risk management strategies
• Potential cost-saving opportunities

I've reserved some time this week for policy reviews. A brief 15-20 minute conversation can help ensure your business is properly protected and you're getting the best value.

Would Tuesday or Thursday work better for a quick call?

Thank you for trusting us with your business insurance needs.

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]"""
        },
        "referralRequest": {
            "name": "Referral Request",
            "subject": "Could You Help Someone You Know?",
            "body": """Dear {client_name},

I hope you're happy with the service and coverage we've provided for your insurance needs. Your satisfaction means everything to us.

If you know someone who might benefit from the same level of service and competitive rates you receive, I would truly appreciate the opportunity to help them as well.

Many of my best client relationships started with referrals from satisfied clients like you. Whether it's:
• A friend or family member
• A colleague or business associate
• Someone who mentioned needing better insurance coverage

I promise to provide them with the same attention and care that you receive.

If someone comes to mind, you can:
• Reply to this email with their contact information
• Have them mention your name when they reach out
• Forward this email to them directly

As a thank you, I'd like to offer you [gift card/discount/other incentive] for each referral that results in a policy.

Thank you for your continued trust and support!

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]"""
        }
    }


@bp.route("/send", methods=["POST"])
def send_email():
    """Send an email to a client.

    Request body:
      to_email   (str, required)
      subject    (str, required)
      body       (str, required)
      customer_code (str, optional) – used only for audit/logging purposes
    """
    data = request.get_json() or {}
    to_email = (data.get('to_email') or '').strip()
    subject  = (data.get('subject') or '').strip()
    body     = (data.get('body') or '').strip()

    if not to_email:
        return jsonify({'error': 'to_email is required'}), 422
    if not subject:
        return jsonify({'error': 'subject is required'}), 422
    if not body:
        return jsonify({'error': 'body is required'}), 422

    try:
        _send_client_email(to_email, subject, body)
        logger.info('Email sent to %s (subject: %s)', to_email, subject)
        return jsonify({'message': f'Email sent to {to_email}'})
    except RuntimeError as exc:
        return jsonify({'error': str(exc)}), 503
    except smtplib.SMTPException as exc:
        logger.error('SMTP error sending to %s: %s', to_email, exc)
        return jsonify({'error': 'Failed to send email', 'detail': str(exc)}), 502
    except Exception as exc:
        logger.exception('Unexpected error sending email to %s', to_email)
        return jsonify({'error': 'Unexpected error', 'detail': str(exc)}), 500
