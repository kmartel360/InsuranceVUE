"""add email template table

Revision ID: f5df03c72667
Revises: ddffcde98e95
Create Date: 2026-01-13 11:55:39.091585

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import text


# revision identifiers, used by Alembic.
revision = 'f5df03c72667'
down_revision = 'ddffcde98e95'
branch_labels = None
depends_on = None


def upgrade():
    # Create email_template table
    op.create_table(
        'email_template',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('key', sa.String(length=64), nullable=False),
        sa.Column('name', sa.String(length=128), nullable=False),
        sa.Column('subject', sa.String(length=256), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('is_system', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_email_template_key'), 'email_template', ['key'], unique=True)
    
    # Determine the timestamp function based on database dialect
    bind = op.get_bind()
    if bind.dialect.name == 'sqlite':
        timestamp_func = "datetime('now')"
    else:  # PostgreSQL, MySQL, etc.
        timestamp_func = "CURRENT_TIMESTAMP"
    
    # Insert default system templates
    op.execute(text(f"""
        INSERT INTO email_template (key, name, subject, body, is_system, created_at, updated_at)
        VALUES 
        ('renewal', 'Renewal Reminder', 'Your Policy Renewal - Action Required', 
         'Dear {{client_name}},

I hope this message finds you well. I wanted to reach out to you regarding your upcoming policy renewal.

Your policy is scheduled to expire soon, and I want to ensure you have continuous coverage without any gaps. I''ve been reviewing your account and would like to discuss:

• Your current coverage and any changes in your needs
• Potential discounts or savings opportunities
• Updates to your policy details if needed

Could we schedule a brief call this week to go over your renewal? I''m available at your convenience and want to make sure you have the best coverage at the best rate.

Please reply to this email or give me a call at your earliest convenience.

Thank you for your continued trust in our services.

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]', 
         1, {timestamp_func}, {timestamp_func}),
         
        ('crossSellAuto', 'Cross-Sell Auto Insurance', 'Save More by Bundling Your Auto Insurance',
         'Dear {{client_name}},

I hope you''re enjoying your current home insurance coverage with us. I wanted to reach out with an opportunity that could save you money.

Did you know that by bundling your auto insurance with your existing home policy, you could save up to 20% on your premiums?

Benefits of bundling with us:
• Multi-policy discount (typically 15-20% savings)
• Single renewal date for easier management
• One point of contact for all your insurance needs
• Streamlined claims process

I''d love to provide you with a no-obligation quote to show you exactly how much you could save. It only takes a few minutes, and there''s no pressure to switch.

Would you be interested in a quick quote comparison? Just reply to this email or give me a call.

Thank you for being a valued client!

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]',
         1, {timestamp_func}, {timestamp_func}),
         
        ('crossSellHome', 'Cross-Sell Home Insurance', 'Protect Your Home - Special Bundle Discount Available',
         'Dear {{client_name}},

Thank you for trusting us with your auto insurance. I wanted to reach out about an important coverage opportunity for your home.

As one of our valued auto insurance clients, you''re eligible for a special bundle discount on home insurance:

• Save up to 20% when you add home insurance
• Comprehensive coverage for your most valuable asset
• One convenient payment and renewal date
• Priority service for bundled clients

Home insurance protects you from:
✓ Fire, theft, and natural disasters
✓ Liability claims from injuries on your property
✓ Additional living expenses if your home becomes uninhabitable
✓ Personal property coverage

I''d be happy to prepare a personalized quote based on your specific needs. There''s no obligation, and it typically takes just 10 minutes.

Would you like me to put together some options for you?

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]',
         1, {timestamp_func}, {timestamp_func}),
         
        ('commercial', 'Commercial Insurance Review', 'Time for Your Annual Commercial Insurance Review',
         'Dear {{client_name}},

I hope your business at {{company_name}} is thriving. As we approach your policy renewal period, I''d like to schedule a comprehensive review of your commercial insurance coverage.

Business needs change, and it''s important to ensure your coverage keeps pace:

What we''ll review:
• Current coverage adequacy for your business operations
• Any new assets or equipment that need protection
• Changes in your business activities or locations
• Risk management strategies
• Potential cost-saving opportunities

I''ve reserved some time this week for policy reviews. A brief 15-20 minute conversation can help ensure your business is properly protected and you''re getting the best value.

Would Tuesday or Thursday work better for a quick call?

Thank you for trusting us with your business insurance needs.

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]',
         1, {timestamp_func}, {timestamp_func}),
         
        ('referralRequest', 'Referral Request', 'Could You Help Someone You Know?',
         'Dear {{client_name}},

I hope you''re happy with the service and coverage we''ve provided for your insurance needs. Your satisfaction means everything to us.

If you know someone who might benefit from the same level of service and competitive rates you receive, I would truly appreciate the opportunity to help them as well.

Many of my best client relationships started with referrals from satisfied clients like you. Whether it''s:
• A friend or family member
• A colleague or business associate
• Someone who mentioned needing better insurance coverage

I promise to provide them with the same attention and care that you receive.

If someone comes to mind, you can:
• Reply to this email with their contact information
• Have them mention your name when they reach out
• Forward this email to them directly

As a thank you, I''d like to offer you [gift card/discount/other incentive] for each referral that results in a policy.

Thank you for your continued trust and support!

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]',
         1, {timestamp_func}, {timestamp_func})
    """))


def downgrade():
    op.drop_index(op.f('ix_email_template_key'), table_name='email_template')
    op.drop_table('email_template')
