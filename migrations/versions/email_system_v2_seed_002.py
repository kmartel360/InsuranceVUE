"""Seed practical brokerage email templates and upgrade legacy signature placeholders.

Revision ID: email_system_v2_seed_002
Revises: email_system_v2_001
Create Date: 2026-11-28
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "email_system_v2_seed_002"
down_revision = "email_system_v2_001"
branch_labels = None
depends_on = None

_NEW_TEMPLATES: tuple[dict[str, str], ...] = (
    {
        "key": "quote_proposal_auto",
        "name": "Auto Quote Proposal Cover",
        "category": "quote_proposal",
        "subject": "Your Auto Insurance Quote Proposal — {insurer_name}",
        "body": (
            "Hi {first_name},\n\n"
            "Thank you for the opportunity to quote your auto insurance. I have attached your "
            "quote proposal with {insurer_name} for your review.\n\n"
            "Key details to review in the attached proposal:\n"
            "• Vehicles, drivers, and usage details\n"
            "• Liability, collision, and comprehensive deductibles\n"
            "• Estimated term premium and payment options\n\n"
            "Please let me know if you have any questions or would like to adjust deductibles "
            "or coverage options. Note that coverage is not bound until we confirm all "
            "underwriting details and complete the signed application.\n\n"
            "Best regards,\n"
            "{broker_signature}"
        ),
    },
    {
        "key": "quote_proposal_home",
        "name": "Home Quote Proposal Cover",
        "category": "quote_proposal",
        "subject": "Your Property Insurance Quote Proposal — {insurer_name}",
        "body": (
            "Hi {first_name},\n\n"
            "Thank you for the opportunity to quote your property insurance. Please find your "
            "attached quote proposal with {insurer_name}.\n\n"
            "When reviewing the attached summary, please confirm:\n"
            "• Property details, updates (roof, heating, plumbing, electrical), and occupancy\n"
            "• Dwelling, contents, and liability limits\n"
            "• Optional water coverages and deductibles\n\n"
            "Reply to this email or call me whenever you would like to walk through the options. "
            "Coverage is not bound until confirmed in writing.\n\n"
            "Best regards,\n"
            "{broker_signature}"
        ),
    },
    {
        "key": "policy_documents",
        "name": "Policy Documents Attached",
        "category": "policy_servicing",
        "subject": "Your {line_of_business} Policy Documents — #{policy_number}",
        "body": (
            "Hi {first_name},\n\n"
            "Please find your updated {line_of_business} policy documents attached for Policy "
            "#{policy_number} with {insurer_name} (effective {start_date} to {expiry_date}).\n\n"
            "Please review the attached documents carefully to confirm all names, addresses, "
            "coverage limits, and deductibles are accurate, and keep a copy for your records.\n\n"
            "If anything needs to be updated or if you have any questions, just reply to this "
            "email or give me a call.\n\n"
            "Best regards,\n"
            "{broker_signature}"
        ),
    },
    {
        "key": "pink_slip_delivery",
        "name": "Auto Liability Card (Pink Slip)",
        "category": "policy_servicing",
        "subject": "Your Auto Insurance Pink Slip — Policy #{policy_number}",
        "body": (
            "Hi {first_name},\n\n"
            "Attached is your Motor Vehicle Liability Card (pink slip) for Policy "
            "#{policy_number} with {insurer_name}, valid from {start_date} to {expiry_date}.\n\n"
            "Please print a copy for your glovebox or save the digital copy to your phone so "
            "you always have proof of insurance on hand.\n\n"
            "Let me know if you need anything else!\n\n"
            "Best regards,\n"
            "{broker_signature}"
        ),
    },
    {
        "key": "billing_payment_followup",
        "name": "Billing / Payment Follow-Up",
        "category": "policy_servicing",
        "subject": "Action Needed: Billing Update for Policy #{policy_number}",
        "body": (
            "Hi {first_name},\n\n"
            "I am reaching out regarding a billing/payment notice on your {line_of_business} "
            "policy (#{policy_number}) with {insurer_name}.\n\n"
            "To avoid any interruption in your coverage or late fees, please give me a call or "
            "reply to this email at your earliest convenience so we can get your payment details "
            "updated right away.\n\n"
            "Thank you for taking care of this promptly.\n\n"
            "Best regards,\n"
            "{broker_signature}"
        ),
    },
    {
        "key": "documents_needed",
        "name": "Documents / Information Needed",
        "category": "general",
        "subject": "Quick Follow-Up: Documents Needed for Your {line_of_business} Policy",
        "body": (
            "Hi {first_name},\n\n"
            "To finalize your {line_of_business} file with {insurer_name}, could you please send "
            "over the following item(s) when you have a moment?\n\n"
            "• [List required document, signed form, or photo here]\n\n"
            "You can simply reply directly to this email with the files attached, or call me if "
            "you have any questions.\n\n"
            "Thank you!\n\n"
            "Best regards,\n"
            "{broker_signature}"
        ),
    },
)


def upgrade() -> None:
    conn = op.get_bind()

    for tpl in _NEW_TEMPLATES:
        conn.execute(
            sa.text(
                """
                INSERT INTO email_template (key, name, category, subject, body, is_system)
                VALUES (:key, :name, :category, :subject, :body, TRUE)
                ON CONFLICT (key) DO NOTHING
                """
            ),
            tpl,
        )

    # Replace legacy bracket placeholders in untouched system templates with {broker_signature}.
    conn.execute(
        sa.text(
            """
            UPDATE email_template
            SET body = REPLACE(
                body,
                E'[Your Name]\\n[Your Company]\\n[Your Phone Number]',
                '{broker_signature}'
            )
            WHERE is_system = TRUE
              AND body LIKE '%[Your Name]%'
            """
        )
    )


def downgrade() -> None:
    conn = op.get_bind()
    keys = [tpl["key"] for tpl in _NEW_TEMPLATES]
    conn.execute(
        sa.text("DELETE FROM email_template WHERE is_system = TRUE AND key = ANY(:keys)"),
        {"keys": keys},
    )
