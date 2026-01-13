"""
Email template API endpoints.
"""
from flask import Blueprint, request, jsonify
from app.extensions import db
from models import EmailTemplate

bp = Blueprint("email_template", __name__, url_prefix="/api/email-templates")


@bp.route("", methods=["GET"])
def get_templates():
    """Get all email templates."""
    templates = EmailTemplate.query.order_by(EmailTemplate.is_system.desc(), EmailTemplate.name).all()
    return jsonify({
        "data": [template.to_dict() for template in templates]
    })


@bp.route("/<string:key>", methods=["GET"])
def get_template(key):
    """Get a specific email template by key."""
    template = EmailTemplate.query.filter_by(key=key).first()
    if not template:
        return jsonify({"error": "Template not found"}), 404
    
    return jsonify(template.to_dict())


@bp.route("", methods=["POST"])
def create_template():
    """Create a new email template."""
    data = request.get_json()
    
    # Validate required fields
    if not data.get("key") or not data.get("name"):
        return jsonify({"error": "key and name are required"}), 400
    
    # Check if key already exists
    existing = EmailTemplate.query.filter_by(key=data["key"]).first()
    if existing:
        return jsonify({"error": "A template with this key already exists"}), 400
    
    # Create new template
    template = EmailTemplate(
        key=data["key"],
        name=data["name"],
        subject=data.get("subject", ""),
        body=data.get("body", ""),
        is_system=False  # User-created templates are never system templates
    )
    
    db.session.add(template)
    db.session.commit()
    
    return jsonify(template.to_dict()), 201


@bp.route("/<string:key>", methods=["PUT"])
def update_template(key):
    """Update an existing email template."""
    template = EmailTemplate.query.filter_by(key=key).first()
    if not template:
        return jsonify({"error": "Template not found"}), 404
    
    data = request.get_json()
    
    # Update fields
    if "name" in data:
        template.name = data["name"]
    if "subject" in data:
        template.subject = data["subject"]
    if "body" in data:
        template.body = data["body"]
    
    # Can't change key or is_system flag
    
    db.session.commit()
    
    return jsonify(template.to_dict())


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
    
    return jsonify(template.to_dict())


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
