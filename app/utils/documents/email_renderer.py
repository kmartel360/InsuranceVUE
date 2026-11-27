"""
Email template rendering utilities.
Provides functions to render email templates with variable substitution from Client, Policy, and InsuranceCompany models.
"""
from datetime import date, datetime
import re


def format_date(value):
    """Format a date value to a readable string."""
    if value is None:
        return ''
    if isinstance(value, (date, datetime)):
        return value.strftime('%B %d, %Y')
    return str(value)


def format_currency(value):
    """Format a numeric value as currency."""
    if value is None:
        return ''
    try:
        return f'${float(value):,.2f}'
    except (ValueError, TypeError):
        return str(value)


def render_email_template(template_text, client=None, policy=None, insurance_company=None):
    """
    Render an email template by substituting variables with actual data.
    
    Args:
        template_text (str): The template text containing variables in {variable_name} format
        client (Client): Client model instance (optional)
        policy (Policy): Policy model instance (optional)
        insurance_company (InsuranceCompany): InsuranceCompany model instance (optional)
    
    Returns:
        str: Rendered template with variables replaced
    """
    if not template_text:
        return ''
    
    rendered = template_text
    
    # Build context dictionary from provided models
    context = {}
    
    # Client fields
    if client:
        context.update({
            'customer_code': client.customer_code or '',
            'customer_type': client.customer_type or '',
            'name': client.name or '',
            'client_name': client.name or '',  # Alias for backwards compatibility
            'contact': client.contact or '',
            'phone': client.primary_phone or '',
            'email': client.primary_email or '',
            'address': client.address1 or '',
            'address1': client.address1 or '',
            'address2': client.address2 or '',
            'city': client.city or '',
            'province': client.province or '',
            'postal_code': client.postal_code or '',
            'active': 'Yes' if client.active else 'No',
            'created_at': format_date(client.created_at),
            'updated_at': format_date(client.updated_at),
        })
    
    # Policy fields (PolicyRewriteQuote or preview stub)
    if policy:
        is_renewal = bool(
            getattr(policy, 'renewal_of_id', None) is not None
            or getattr(policy, 'is_renewal', False)
        )
        premium = getattr(policy, 'premium', None)
        latest_premium = getattr(policy, 'latest_premium', None)
        if latest_premium is None:
            latest_premium = premium
        status = getattr(policy, 'status', None)
        is_active = (status == 'issued') if status is not None else bool(getattr(policy, 'is_active', False))
        commission_rate = getattr(policy, 'commission_rate', None)
        statement_month = getattr(policy, 'statement_month', None) or format_date(
            getattr(policy, 'last_statement_date', None)
        )
        context.update({
            'policy_number': getattr(policy, 'policy_number', None) or '',
            'start_date': format_date(getattr(policy, 'start_date', None)),
            'expiry_date': format_date(getattr(policy, 'expiry_date', None)),
            'is_renewal': 'Yes' if is_renewal else 'No',
            'premium': format_currency(premium),
            'latest_premium': format_currency(latest_premium),
            'is_active': 'Yes' if is_active else 'No',
            'commission_rate': f'{float(commission_rate or 0) * 100:.2f}%' if commission_rate else '',
            'statement_month': statement_month,
            'actual_commission': format_currency(getattr(policy, 'actual_commission', None)),
        })

        # Add line of business name if available
        lob = getattr(policy, 'line_of_business_rel', None) or getattr(policy, 'line_of_business', None)
        if lob is not None:
            context['line_of_business'] = getattr(lob, 'name', '') or ''
    
    # Insurance Company fields (prefixed to avoid conflicts)
    if insurance_company:
        context.update({
            'insurance_company_name': insurance_company.name or '',
            'insurance_company_phone': insurance_company.phone or '',
            'insurance_company_address1': insurance_company.address1 or '',
            'insurance_company_address2': insurance_company.address2 or '',
            'insurance_company_city': insurance_company.city or '',
            'insurance_company_province': insurance_company.province or '',
            'insurance_company_postal_code': insurance_company.postal_code or '',
        })
    
    # Replace all variables in the template
    # Use regex to find all {variable_name} patterns
    def replace_variable(match):
        var_name = match.group(1)
        return context.get(var_name, match.group(0))  # Return original if not found
    
    rendered = re.sub(r'\{([a-zA-Z0-9_]+)\}', replace_variable, rendered)
    
    return rendered


def get_preview_context():
    """
    Get sample data for previewing email templates.
    
    Returns:
        dict: Dictionary with sample client, policy, and insurance_company keys
    """
    from types import SimpleNamespace
    
    # Create mock objects with sample data
    sample_client = SimpleNamespace(
        customer_code='123456',
        customer_type='personal',
        name='John Smith',
        contact='John Smith',
        phone='(555) 123-4567',
        email='john.smith@example.com',
        address='123 Main Street, Anytown, ST 12345',
        address1='123 Main Street',
        address2='Apt 4B',
        city='Anytown',
        province='ST',
        postal_code='12345',
        active=True,
        created_at=date(2020, 1, 1),
        updated_at=date(2024, 1, 1)
    )
    
    sample_policy_type = SimpleNamespace(
        name='Auto Insurance'
    )
    
    sample_policy = SimpleNamespace(
        policy_number='POL-2024-001',
        start_date=date(2024, 1, 1),
        expiry_date=date(2025, 1, 1),
        is_renewal=False,
        premium=1500.00,
        latest_premium=1500.00,
        is_active=True,
        commission_rate=0.15,
        statement_month=date(2024, 1, 1),
        actual_commission=225.00,
        line_of_business_rel=sample_policy_type
    )
    
    sample_insurance_company = SimpleNamespace(
        name='Best Insurance Co.',
        phone='(800) 555-0100',
        address1='456 Insurance Blvd',
        address2='Suite 200',
        city='Capital City',
        province='ST',
        postal_code='54321'
    )
    
    return {
        'client': sample_client,
        'policy': sample_policy,
        'insurance_company': sample_insurance_company
    }
